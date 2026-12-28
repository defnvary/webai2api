"""Linux Magpie entry point; never starts a desktop instance."""
from __future__ import annotations

import argparse
import os
import sys


def main() -> None:
    parser = argparse.ArgumentParser(description="webai2api Magpie sidecar")
    parser.add_argument("--headless", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--port", type=int, default=18321)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--login", metavar="ACCOUNT_ID", help=argparse.SUPPRESS)
    mode.add_argument("--check-browser", action="store_true", help="check GTK without opening a website")
    args = parser.parse_args()
    if args.check_browser:
        try:
            from webview.platforms.gtk import gtk
            if not gtk.init_check()[0]:
                parser.exit(1, "WebKitGTK requires a graphical Linux session\n")
        except (ImportError, ValueError, OSError):
            parser.exit(1, "WebKitGTK unavailable: install GTK 3 and WebKit2GTK 4.1\n")
        return
    if not os.environ.get("WAPI_DATA_DIR", "").strip():
        parser.error("WAPI_DATA_DIR must point to the Magpie plugin data directory")
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")

    if args.login is not None:
        from webai2api.login import write_state
        from webai2api.profile_lock import valid_account_id
        if not valid_account_id(args.login):
            parser.error("invalid account ID")
        try:
            from webai2api.login_webview import run_webview_login
            run_webview_login(args.login, gui="gtk")
        except Exception:
            write_state(args.login, "error", "WebKitGTK login could not start")
        return

    import uvicorn

    from webai2api.app import create_default_app, shutdown_app
    from webai2api.bootstrap import ensure_ready, shutdown_ready
    from webai2api.internal_token import resolve

    app = None
    try:
        store = ensure_ready()
        app = create_default_app(headless=True, internal_token=resolve(), store=store)
        app.state.login_mgr.linux_magpie = True
        # A successful interactive sign-in must not trigger a live discovery probe.
        app.state.login_mgr.auto_discover = False
        app.state.catalog_remote_only = True
        server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=args.port))
        app.state.shutdown_callback = lambda: setattr(server, "should_exit", True)
        server.run()
        if not server.started:
            raise SystemExit(1)
    finally:
        try:
            if app is not None:
                shutdown_app(app)
        finally:
            shutdown_ready()


if __name__ == "__main__":
    sys.exit(main())
