"""Hard boundaries: the shop bot's folder is only read, the output never lands in the
repository, and nothing but the Telegram module can reach the network."""
import ast
import hashlib
import os
import socket
import unittest
from pathlib import Path
from unittest import mock

from deals import store
from tests.helpers import DAY, FAKE_CHAT, FAKE_TOKEN, Case, row
from tests.test_send import FakeTelegram

ENV = {"DEALS_TELEGRAM_BOT_TOKEN": FAKE_TOKEN, "DEALS_TELEGRAM_CHAT": FAKE_CHAT}
PACKAGE = Path(store.__file__).resolve().parent
NETWORK_MODULES = {"urllib.request", "urllib.error", "http", "http.client", "socket", "ssl", "ftplib", "smtplib",
                   "telnetlib", "xmlrpc", "asyncio", "requests", "httpx", "aiohttp", "urllib3", "subprocess",
                   "webbrowser", "ctypes", "multiprocessing"}


def snapshot(folder: Path) -> dict:
    """Every file and folder under `folder` with its size, modification time and content hash."""
    seen = {}
    for path in sorted(folder.rglob("*")):
        stat = path.stat()
        digest = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else "dir"
        seen[str(path.relative_to(folder))] = (stat.st_size if path.is_file() else 0, stat.st_mtime_ns, digest)
    return seen


def imports(path: Path) -> set[str]:
    found = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            found.add(node.module or "")
            found |= {f"{node.module}.{alias.name}" for alias in node.names}
        elif isinstance(node, ast.Call) and getattr(node.func, "id", "") in ("__import__", "eval", "exec"):
            found.add(f"<{node.func.id}>")
    return found


class ReadOnlyShopBot(Case):
    def test_every_command_leaves_the_shop_bot_folder_untouched(self):
        self.write_pool([row("51", rating=5.0), row("52", query="laptop stand"), row("53", query="desk organizer")])
        (self.pool_dir / "2026-11-29.repeats.jsonl").write_text("", encoding="utf-8")
        links_file = self.write_links(["51", "52"])
        for path in [self.shop, *self.shop.rglob("*")]:
            os.chmod(path, 0o555 if path.is_dir() else 0o444)
        self.addCleanup(lambda: [os.chmod(p, 0o755) for p in [self.shop, *self.shop.rglob("*")]])
        before = snapshot(self.shop)

        steps = [
            ("plan", "--week", "2026-11-29", "--date", DAY),
            ("links", "--date", DAY, "--file", str(links_file)),
            ("send", "--date", DAY, "--dry-run"),
            ("page", "--preview"),
            ("send", "--date", DAY),
            ("page",),
            ("overlap",),
        ]
        for step in steps:
            with mock.patch("urllib.request.urlopen", FakeTelegram()), mock.patch("time.sleep"):
                code, _, said = self.run_cli(*step, env=ENV)
            self.assertEqual(code, 0, (step, said))
            self.assertEqual(snapshot(self.shop), before, step)
        self.assertTrue((self.out / "site" / "index.html").is_file())
        self.assertTrue((self.out / "posted.jsonl").is_file())

    def test_an_output_folder_inside_the_shop_bot_folder_is_refused(self):
        self.write_pool([row("61")])
        before = snapshot(self.shop)
        for inside in (self.shop, self.shop / "deals-out", self.shop / "state", self.pool_dir / "x" / "y",
                       self.shop / "state" / ".." / "reports"):
            for step in (("plan", "--week", "2026-11-29", "--date", DAY), ("send", "--date", DAY, "--dry-run"),
                         ("page",), ("page", "--preview"), ("overlap",)):
                code, _, said = self.run_cli(*step, "--out", str(inside))
                self.assertEqual(code, 2, (step, inside))
                self.assertIn("תיקיית הפלט", said)
        self.assertEqual(snapshot(self.shop), before)

    def test_an_output_folder_reached_through_a_link_into_the_shop_bot_folder_is_refused(self):
        self.write_pool([row("62")])
        link = self.tmp / "looks-outside"
        link.symlink_to(self.shop / "state", target_is_directory=True)
        before = snapshot(self.shop)
        self.assertEqual(self.run_cli("plan", "--week", "2026-11-29", "--date", DAY, "--out", str(link / "deals"))[0], 2)
        self.assertEqual(snapshot(self.shop), before)

    def test_an_output_folder_inside_the_repository_is_refused(self):
        self.write_pool([row("63")])
        for inside in (store.REPO, store.PROJECT / "out", store.REPO / "shop-bot" / "state" / "deals"):
            for step in (("plan", "--week", "2026-11-29", "--date", DAY), ("links", "--file", str(self.tmp / "l.csv")),
                         ("send", "--date", DAY, "--dry-run"), ("page",), ("overlap",)):
                self.assertEqual(self.run_cli(*step, "--out", str(inside))[0], 2, (step, inside))
        self.assertFalse((store.PROJECT / "out").exists())

    def test_the_default_shop_bot_paths_are_relative_to_the_repository(self):
        self.assertEqual(store.SHOP_STATE, store.REPO / "shop-bot" / "state")
        self.assertEqual(store.PROJECT.name, "deals")


class NoNetwork(Case):
    def test_only_send_can_open_a_connection(self):
        """Every other command runs to the end with the network cut."""
        self.write_pool([row("71", rating=5.0), row("72", query="laptop stand")])
        refuse = mock.Mock(side_effect=AssertionError("a connection was opened"))
        with mock.patch("urllib.request.urlopen", refuse), mock.patch("socket.create_connection", refuse), \
                mock.patch.object(socket.socket, "connect", refuse), mock.patch("socket.getaddrinfo", refuse):
            self.assertEqual(self.plan()[0], 0)
            self.assertEqual(self.run_cli("links", "--file", str(self.write_links(["71", "72"])))[0], 0)
            self.assertEqual(self.run_cli("send", "--date", DAY, "--dry-run", env=ENV)[0], 0)
            self.assertEqual(self.run_cli("page", "--preview", env=ENV)[0], 0)
            self.assertEqual(self.run_cli("page", env=ENV)[0], 0)
            self.assertEqual(self.run_cli("overlap", env=ENV)[0], 0)
        refuse.assert_not_called()

    def test_only_the_telegram_module_imports_network_code(self):
        modules = sorted(PACKAGE.glob("*.py"))
        self.assertGreater(len(modules), 8)
        for path in modules:
            found = imports(path) & NETWORK_MODULES | {name for name in imports(path) if name.startswith("<")}
            if path.name == "telegram.py":
                self.assertEqual(found, {"urllib.request", "urllib.error"})
            else:
                self.assertEqual(found, set(), path.name)

    def test_the_telegram_module_names_one_host_only(self):
        source = (PACKAGE / "telegram.py").read_text(encoding="utf-8")
        hosts = {node.value for node in ast.walk(ast.parse(source))
                 if isinstance(node, ast.Constant) and isinstance(node.value, str) and "://" in node.value}
        self.assertEqual(hosts, {"https://api.telegram.org"})
        self.assertNotIn("aliexpress", source.lower().replace("api.telegram.org", ""))

    def test_no_module_opens_an_aliexpress_address(self):
        """An AliExpress address is only ever text: built, checked and written, never opened."""
        for path in sorted(PACKAGE.glob("*.py")):
            source = path.read_text(encoding="utf-8")
            if "aliexpress" in source.lower() and path.name not in ("telegram.py",):
                self.assertEqual(imports(path) & NETWORK_MODULES, set(), path.name)
            self.assertNotIn("urlopen", source.replace("urllib.request.urlopen", "") if path.name == "telegram.py" else source)


class Secrets(Case):
    def test_no_secret_or_personal_value_in_the_tracked_files(self):
        """Tokens and ids come from the environment; the tracked files hold names of variables only."""
        import re
        token = re.compile(r"[0-9]{8,}:[A-Za-z0-9_-]{30,}")
        email = re.compile(r"(?<!://)(?<![A-Za-z0-9_.+-])[A-Za-z0-9_.+-]+@[A-Za-z0-9-]+[.][a-z]{2,}")
        places = ["/" + name + "/" for name in ("tmp", "home", "root", "Users")] + ["scratch" + "pad"]
        checked = 0
        for path in sorted(store.PROJECT.rglob("*")):
            if not path.is_file() or "__pycache__" in path.parts:
                continue
            body = path.read_text(encoding="utf-8")
            checked += 1
            self.assertIsNone(token.search(body), path.name)
            self.assertIsNone(email.search(body), path.name)
            for place in places:
                self.assertNotIn(place, body, path.name)
        self.assertGreater(checked, 15)


if __name__ == "__main__":
    unittest.main()
