"""Render web/arch/diagram.html to web/assets/architecture-<lang>.png (Playwright). Run: python scripts/render_architecture.py"""
import http.server
import socketserver
import threading
from functools import partial
from pathlib import Path

from playwright.sync_api import sync_playwright

WEB = Path(__file__).resolve().parent.parent / "web"
LANGS = ("zh-Hant", "zh-Hans", "en")

handler = partial(http.server.SimpleHTTPRequestHandler, directory=str(WEB))
handler.log_message = lambda *a, **k: None
with socketserver.TCPServer(("127.0.0.1", 0), handler) as srv:
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_address[1]
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={"width": 1600, "height": 1040}, device_scale_factor=2)
        for lang in LANGS:
            page.goto(f"http://127.0.0.1:{port}/arch/diagram.html?lang={lang}")
            page.wait_for_selector("body[data-ready='1']")
            out = WEB / "assets" / f"architecture-{lang}.png"
            page.screenshot(path=str(out))
            print("wrote", out)
        b.close()
    srv.shutdown()
