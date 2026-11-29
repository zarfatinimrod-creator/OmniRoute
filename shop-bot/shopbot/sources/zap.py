"""Reads Zap, Israel's price-comparison site, through its public MCP server: how many listings and
stores Zap shows for a query. Read-only, no sign-in.

One count is one search (`zap_search_products`) of the first page of results:
- offers: the listings Zap has for the query, over all pages (`total_results`);
- stores: the stores behind the listings of the first page (`store_count` summed, so a store that
  sells two of them counts twice);
- matched: the name of the first listing; None when Zap has none.

A reply that cannot be read as that (a transport error, a tool error, a changed shape) raises
Unreadable; it never reads as a count of zero. Zero offers is read only from the status
`zero_results`, and zero stores only from listings that each carry a `store_count`.
"""
import http.client
import json
import re
import urllib.request
from dataclasses import dataclass

from shopbot.config import load_config
from shopbot.sources.aliexpress import Product, Unreadable

URL = "https://mcp.zap.co.il/claude/mcp"
PROTOCOL = "2025-03-26"  # the MCP revision this client speaks (Streamable HTTP)
SEARCH_TOOL = "zap_search_products"
_EMPTY = "zero_results"  # the one status under which Zap has nothing for the query
_STATUSES = ("ok", "too_broad", _EMPTY)  # too_broad: many categories matched; read only when it lists results
_WORD = re.compile(r"[^\W_]+(?:[-'][^\W_]+)*")  # letters and digits, with a hyphen or apostrophe inside


@dataclass
class ZapCount:
    offers: int
    stores: int
    matched: str | None


class _NoRedirects(urllib.request.HTTPRedirectHandler):
    """A redirect is never followed: the request goes to the one address or fails."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_urlopen = urllib.request.build_opener(_NoRedirects).open  # replaced in tests, so none reaches the network


def _message(content_type: str, body: str) -> dict | None:
    """The JSON-RPC message of a reply: the body itself, or the data of its event stream. None for
    an empty body (the answer to a notification). Raises Unreadable for anything else."""
    if not body.strip():
        return None
    if content_type.startswith("text/event-stream"):
        body = "\n".join(line[5:] for line in body.splitlines() if line.startswith("data:"))
    elif not content_type.startswith("application/json"):
        raise Unreadable(f"Zap answered with {content_type or 'no content type'}, not a message")
    try:
        message = json.loads(body)
    except ValueError:
        raise Unreadable("Zap's answer is not JSON") from None
    if not isinstance(message, dict):
        raise Unreadable("Zap's answer is not a message")
    return message


def post_json(payload: dict, session: str | None = None) -> tuple[dict | None, str | None]:
    """Sends one JSON-RPC message to the Zap MCP server. Returns the server's message (None when it
    sends none) and the session id it gave, if any. Raises Unreadable when it does not answer."""
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        "MCP-Protocol-Version": PROTOCOL,
        "User-Agent": "shop-bot",
    }
    if session:
        headers["Mcp-Session-Id"] = session
    request = urllib.request.Request(URL, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
    try:
        with _urlopen(request, timeout=load_config()["fetch_timeout_seconds"]) as response:
            content_type = response.headers.get("Content-Type") or ""
            given = response.headers.get("Mcp-Session-Id")
            body = response.read().decode("utf-8", errors="replace")
    except (OSError, http.client.HTTPException) as error:  # URLError, HTTPError, timeouts; a cut-off answer
        raise Unreadable(f"Zap did not answer: {type(error).__name__}") from None
    return _message(content_type, body), given


def _result(message: dict | None, what: str) -> dict:
    """The result of a JSON-RPC reply; Unreadable when the server refused or sent none."""
    result = message.get("result") if isinstance(message, dict) else None
    if not isinstance(result, dict):
        raise Unreadable(f"Zap gave no result for {what}")
    return result


def zap_count(query: str, post=post_json) -> ZapCount:
    """The listings and stores Zap shows for the query. Raises Unreadable when Zap cannot be read;
    ValueError, before anything is sent, when the query is empty."""
    query = " ".join(query.split())
    if not query:
        raise ValueError("refused: the query is empty")
    opening = {"protocolVersion": PROTOCOL, "capabilities": {}, "clientInfo": {"name": "shop-bot", "version": "1"}}
    message, session = post({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": opening})
    _result(message, "initialize")
    post({"jsonrpc": "2.0", "method": "notifications/initialized"}, session)
    message, _ = post({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, session)
    tools = _result(message, "tools/list").get("tools")
    if not isinstance(tools, list) or not any(isinstance(t, dict) and t.get("name") == SEARCH_TOOL for t in tools):
        raise Unreadable(f"Zap no longer offers {SEARCH_TOOL}")
    arguments = {"query": query, "page_size": load_config()["zap"]["page_size"]}
    call = {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": SEARCH_TOOL, "arguments": arguments}}
    message, _ = post(call, session)
    result = _result(message, "the search")
    found = result.get("structuredContent")
    if result.get("isError") or not isinstance(found, dict):
        raise Unreadable("Zap's search failed")
    total, listings = found.get("total_results"), found.get("products")
    if found.get("status") not in _STATUSES or type(total) is not int or total < 0 or not isinstance(listings, list):
        raise Unreadable("Zap's search result has an unknown shape")
    if bool(total) != bool(listings) or not all(isinstance(listing, dict) for listing in listings):
        raise Unreadable("Zap's search result has an unknown shape")
    if (total == 0) != (found["status"] == _EMPTY):  # no results under another status is not a count of zero
        raise Unreadable("Zap's search result has an unknown shape")
    stores = [listing.get("store_count") for listing in listings]  # a listing without one fails the check below
    names = [listing.get("name") for listing in listings[:1]]
    if not all(type(count) is int and count >= 0 for count in stores) or not all(isinstance(n, str) for n in names):
        raise Unreadable("Zap's search result has an unknown shape")
    return ZapCount(offers=total, stores=sum(stores), matched=names[0] if names else None)


def queries_for(product: Product) -> dict:
    """The two Zap queries of a product, both from its title:
    - same_item: the first words of the title (config `zap.same_item_words`);
    - same_type: the configured search query (config `queries`) whose words are all in the title,
      the longest one; when none is, the first words of the title (config `zap.same_type_words`)."""
    # ponytail: the type comes from the search queries of the config, not from a product taxonomy;
    # a title that names its type in other words gets its first words. A category lookup
    # (zap_list_categories) if the pilot shows the readings need it.
    cfg = load_config()
    words = _WORD.findall(product.title)
    lowered = {word.lower() for word in words}
    types = [q for q in cfg["queries"] if q.split() and all(word.lower() in lowered for word in q.split())]
    longest = max(types, key=lambda q: len(q.split()), default=None)
    return {
        "same_item": " ".join(words[: cfg["zap"]["same_item_words"]]),
        "same_type": longest or " ".join(words[: cfg["zap"]["same_type_words"]]),
    }
