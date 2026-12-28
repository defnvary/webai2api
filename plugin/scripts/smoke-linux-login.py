"""Exercise WebKitGTK sign-in against a synthetic page on an ephemeral loopback port."""
import json
import os
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from webai2api import login_webview
from webai2api.store import Store


class FixturePage(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(b"<!doctype html><title>Offline sign-in test</title>")

    def log_message(self, *args):
        pass


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="wapi-gtk-") as work:
        os.environ.update(HOME=work, XDG_CACHE_HOME=work, XDG_CONFIG_HOME=work, WAPI_DATA_DIR=work)
        with ThreadingHTTPServer(("127.0.0.1", 0), FixturePage) as server:
            Thread(target=server.serve_forever, daemon=True).start()
            login_webview.KIMI_URL = f"http://127.0.0.1:{server.server_port}/"
            payload = json.dumps({"auth_token": "synthetic-local-value", "p": "本地测试"}, ensure_ascii=False)
            login_webview.KIMI_EXTRACT_JS = f"JSON.stringify({payload})"
            store = Store(Path(work) / "webai2api.db")
            try:
                account_id = store.add_account("kimi", "Offline fixture", {}, "")["id"]
                login_webview.run_webview_login(account_id, gui="gtk")
                assert login_webview.read_state(account_id)["status"] == "success"
                assert not list((Path(work) / "browser_profiles" / "_session").iterdir())
            finally:
                store.close()
                server.shutdown()
    print("WebKitGTK login fixture passed (loopback only)")


if __name__ == "__main__":
    main()
