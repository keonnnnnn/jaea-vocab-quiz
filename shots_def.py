#!/usr/bin/env python3
"""Settled screenshots of the definition buttons (cards / spelling / definition quiz / dark)."""
import functools
import http.server
import os
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.abspath(__file__))


def serve():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)

    class Quiet(handler.func):
        allow_reuse_address = True

        def log_message(self, *a):
            pass

    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Quiet)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, "http://127.0.0.1:%d/index.html" % httpd.server_address[1]


httpd, url = serve()
with sync_playwright() as p:
    b = p.chromium.launch()
    ctx = b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                        is_mobile=True, has_touch=True, locale="ko-KR")
    page = ctx.new_page()
    page.goto(url, wait_until="load")
    page.wait_for_selector(".modes")

    page.click('button.mode[data-mode="cards"]')
    page.wait_for_selector(".wcard")
    page.wait_for_timeout(1200)
    page.screenshot(path=os.path.join(ROOT, "def-cards.png"))
    page.locator(".wcard").nth(0).screenshot(path=os.path.join(ROOT, "def-card-one.png"))
    page.locator(".wcard button.defplay").first.click()
    page.wait_for_timeout(350)
    page.locator(".wcard").nth(0).screenshot(path=os.path.join(ROOT, "def-card-playing.png"))

    page.click('button[data-act="home"]')
    page.click('button.mode[data-mode="spelling"]')
    page.wait_for_selector("#spell")
    page.wait_for_timeout(900)
    page.screenshot(path=os.path.join(ROOT, "def-spelling.png"))
    page.locator(".qcard").screenshot(path=os.path.join(ROOT, "def-spelling-card.png"))

    page.click('button[data-act="quit"]')
    page.click('button.mode[data-mode="definition"]')
    page.wait_for_selector(".qcard")
    page.wait_for_timeout(900)
    page.screenshot(path=os.path.join(ROOT, "def-quiz.png"))
    page.locator(".qcard").screenshot(path=os.path.join(ROOT, "def-quiz-card.png"))

    page.emulate_media(color_scheme="dark")
    page.wait_for_timeout(250)
    page.screenshot(path=os.path.join(ROOT, "def-quiz-dark.png"))
    b.close()
httpd.shutdown()
print("ok")
