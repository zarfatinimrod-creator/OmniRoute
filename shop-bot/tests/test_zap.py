"""The Zap reader: offers and stores from the public MCP server, and the two queries of a product."""
import io
import json
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

from shopbot.config import load_config
from shopbot.sources import zap
from shopbot.sources.aliexpress import Product, Unreadable
from shopbot.sources.zap import ZapCount, post_json, queries_for, zap_count

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "zap"
CFG = load_config()
SSE = "text/event-stream"
FIRST_NAME = "מעמד לטלפון Adhesive Phone Stand מופט - MOFT MOFT צהוב"  # the first product of the fixture


def FIX(name: str) -> dict:
    """A captured reply of the server, read the way post_json reads it off the wire."""
    return zap._message(SSE, (FIXTURES / name).read_text(encoding="utf-8"))


def call_reply(**content) -> dict:
    """A tools/call reply whose structured content is these fields."""
    return {"jsonrpc": "2.0", "id": 3, "result": {"structuredContent": content, "isError": False}}


class FakeServer:
    """Stands in for post_json: answers each MCP method, and keeps what was sent."""

    def __init__(self, call=None, tools=None, session=None):
        self.call = FIX("tools_call.sse") if call is None else call
        self.tools = FIX("tools_list.sse") if tools is None else tools
        self.session = session
        self.sent = []

    def __call__(self, payload, session=None):
        self.sent.append((payload, session))
        method = payload["method"]
        if method == "initialize":
            return {"jsonrpc": "2.0", "id": payload["id"], "result": {"protocolVersion": "2025-03-26"}}, self.session
        if method == "notifications/initialized":
            return None, None
        return {"tools/list": self.tools, "tools/call": self.call}[method], None


def product(title: str) -> Product:
    return Product("1005000000000001", title, 2.5, "sale", 0.0, 1000, 4.5, "/item/1005000000000001.html")


class Response(io.BytesIO):
    """What the opener returns: a body with headers."""

    def __init__(self, body: str, headers: dict):
        super().__init__(body.encode("utf-8"))
        self.headers = headers


class ZapCountTest(unittest.TestCase):
    def test_zap_counts_offers_and_stores(self):
        server = FakeServer()
        self.assertEqual(zap_count("phone stand", post=server), ZapCount(offers=13, stores=10, matched=FIRST_NAME))
        self.assertEqual(
            [payload["method"] for payload, _ in server.sent],
            ["initialize", "notifications/initialized", "tools/list", "tools/call"],
        )
        self.assertEqual(
            server.sent[-1][0]["params"],
            {"name": "zap_search_products", "arguments": {"query": "phone stand", "page_size": CFG["zap"]["page_size"]}},
        )

    def test_stores_are_summed_over_the_listings(self):
        listings = [{"name": "a", "store_count": 4}, {"name": "b", "store_count": 2}, {"name": "c", "store_count": 0}]
        server = FakeServer(call=call_reply(status="ok", total_results=40, products=listings))
        self.assertEqual(zap_count("desk organizer", post=server), ZapCount(offers=40, stores=6, matched="a"))

    def test_a_too_broad_search_that_lists_results_is_read(self):
        listings = [{"name": "a", "store_count": 3}]
        server = FakeServer(call=call_reply(status="too_broad", total_results=900, products=listings))
        self.assertEqual(zap_count("stand", post=server), ZapCount(offers=900, stores=3, matched="a"))

    def test_zero_results_is_a_reading_of_zero(self):
        server = FakeServer(call=call_reply(status="zero_results", total_results=0, products=[]))
        self.assertEqual(zap_count("no such thing", post=server), ZapCount(offers=0, stores=0, matched=None))

    def test_the_session_id_of_the_server_is_sent_back(self):
        server = FakeServer(session="abc")
        zap_count("phone stand", post=server)
        self.assertEqual([session for _, session in server.sent], [None, "abc", "abc", "abc"])

    def test_zap_transport_error_is_unreadable(self):
        with mock.patch.object(zap, "_urlopen", side_effect=urllib.error.URLError("no route")):
            with self.assertRaises(Unreadable):
                zap_count("phone stand")

    def test_a_tool_error_is_unreadable(self):
        failed = {"jsonrpc": "2.0", "id": 3, "result": {"structuredContent": {"error": {"code": "X"}}, "isError": True}}
        refused = {"jsonrpc": "2.0", "id": 3, "error": {"code": -32602, "message": "bad"}}
        for call in (failed, refused, None, {"jsonrpc": "2.0", "id": 3, "result": {}}):
            with self.subTest(call=call), self.assertRaises(Unreadable):
                zap_count("phone stand", post=FakeServer(call=call or {}))

    def test_a_changed_result_is_unreadable_not_zero(self):
        for content in (
            {"status": "ok", "products": []},  # no total
            {"status": "ok", "total_results": "13", "products": []},
            {"status": "ok", "total_results": 13},  # no listings
            {"status": "ok", "total_results": 13, "products": [{"name": "a", "store_count": "2"}]},
            {"status": "ok", "total_results": 13, "products": []},  # results, and none listed
            {"status": "moved", "total_results": 0, "products": []},
            {"status": "too_broad", "total_results": 0, "products": []},  # too broad to list is not "none on Zap"
            {"status": "too_broad", "total_results": 0, "products": [], "categories": [{"code": "e-cellphone"}]},
            {"status": "ok", "total_results": 0, "products": []},  # nothing, and not said to be nothing
            {"status": "zero_results", "total_results": 2, "products": [{"name": "a", "store_count": 1}]},
            {"status": "ok", "total_results": 13, "products": [{"name": "a"}, {"name": "b"}]},  # store_count gone
            {"status": "ok", "total_results": 13, "products": [{"name": "a", "store_count": 2}, {"name": "b"}]},
        ):
            with self.subTest(content=content), self.assertRaises(Unreadable):
                zap_count("phone stand", post=FakeServer(call=call_reply(**content)))

    def test_a_server_without_the_search_tool_is_unreadable(self):
        for tools in ([{"name": "zap_get_store"}], None):
            server = FakeServer(tools={"jsonrpc": "2.0", "id": 2, "result": {"tools": tools}})
            with self.subTest(tools=tools), self.assertRaises(Unreadable):
                zap_count("phone stand", post=server)
            self.assertNotIn("tools/call", [payload["method"] for payload, _ in server.sent])

    def test_an_empty_query_is_refused_before_anything_is_sent(self):
        server = FakeServer()
        with self.assertRaises(ValueError):
            zap_count("  ", post=server)
        self.assertEqual(server.sent, [])


class PostJsonTest(unittest.TestCase):
    def test_reads_an_event_stream_reply_and_the_session_id(self):
        body = (FIXTURES / "tools_list.sse").read_text(encoding="utf-8")
        opened = mock.Mock(return_value=Response(body, {"Content-Type": SSE, "Mcp-Session-Id": "abc"}))
        with mock.patch.object(zap, "_urlopen", opened):
            message, session = post_json({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, "abc")
        self.assertEqual(message["result"]["tools"][0]["name"], "zap_search_products")
        self.assertEqual(session, "abc")
        request = opened.call_args.args[0]
        self.assertEqual(request.full_url, "https://mcp.zap.co.il/claude/mcp")
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(request.get_header("Mcp-session-id"), "abc")
        self.assertEqual(json.loads(request.data), {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})

    def test_reads_a_json_reply_and_an_empty_one(self):
        for content_type, body, expected in (
            ("application/json; charset=utf-8", '{"jsonrpc":"2.0","id":1,"result":{}}', {"jsonrpc": "2.0", "id": 1, "result": {}}),
            ("", "", None),  # the 202 of a notification
        ):
            with self.subTest(body=body):
                with mock.patch.object(zap, "_urlopen", return_value=Response(body, {"Content-Type": content_type})):
                    self.assertEqual(post_json({"jsonrpc": "2.0", "method": "x"}), (expected, None))

    def test_a_reply_that_is_not_a_message_is_unreadable(self):
        for content_type, body in (
            ("text/html", "<html>blocked</html>"),
            ("application/json", "[1, 2]"),
            (SSE, "event: message\ndata: {broken\n\n"),
            (SSE, ": keep-alive\n\n"),
        ):
            with self.subTest(body=body):
                with mock.patch.object(zap, "_urlopen", return_value=Response(body, {"Content-Type": content_type})):
                    with self.assertRaises(Unreadable):
                        post_json({"jsonrpc": "2.0", "id": 1, "method": "x"})

    def test_a_redirect_is_not_followed(self):
        request = mock.Mock(full_url=zap.URL)
        self.assertIsNone(zap._NoRedirects().redirect_request(request, None, 302, "Found", {}, "https://example.com/"))


class QueriesForTest(unittest.TestCase):
    def test_queries_for_gives_item_and_type(self):
        title = "Adjustable Aluminum Desk Phone Stand Holder, Foldable for iPhone Samsung"
        words = title.replace(",", "").split()
        self.assertIn("phone stand", CFG["queries"])
        self.assertEqual(
            queries_for(product(title)),
            {"same_item": " ".join(words[: CFG["zap"]["same_item_words"]]), "same_type": "phone stand"},
        )

    def test_the_type_is_the_longest_configured_query_in_the_title(self):
        with mock.patch.object(zap, "load_config", return_value={**CFG, "queries": ["phone stand", "bike phone stand"]}):
            self.assertEqual(queries_for(product("Silicone Bike Phone Holder Stand"))["same_type"], "bike phone stand")
            self.assertEqual(queries_for(product("Silicone PHONE Holder Stand"))["same_type"], "phone stand")

    def test_a_title_without_a_configured_query_gives_its_first_words(self):
        title = "Walnut Wood Base Tablet Dock 720° Rotating"
        self.assertEqual(
            queries_for(product(title))["same_type"], " ".join(title.split()[: CFG["zap"]["same_type_words"]])
        )


if __name__ == "__main__":
    unittest.main()
