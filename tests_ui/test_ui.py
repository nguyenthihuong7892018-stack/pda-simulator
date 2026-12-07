"""Test giao diện bằng Playwright (TV5). Tự skip nếu chưa cài playwright hoặc server chưa chạy.

    pip install playwright pytest && playwright install chromium
    python ui/server.py          # terminal 1
    pytest tests_ui -q           # terminal 2
"""
import os
import socket
from urllib.parse import urlparse

import pytest

pytest.importorskip("playwright")
from playwright.sync_api import sync_playwright, expect  # noqa: E402

URL = os.environ.get("PDA_UI_URL", "http://localhost:8000/")


def _server_up(url):
    u = urlparse(url)
    try:
        socket.create_connection((u.hostname, u.port or 80), timeout=1).close()
        return True
    except OSError:
        return False


pytestmark = pytest.mark.skipif(not _server_up(URL), reason=f"UI server chưa chạy ở {URL}")


@pytest.fixture()
def page():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 1280, "height": 900})
        # chặn request ra ngoài: UI phải chạy offline
        ctx.route("**/*", lambda r: r.abort() if "localhost" not in r.request.url else r.continue_())
        pg = ctx.new_page()
        pg.errors = []
        pg.on("pageerror", lambda e: pg.errors.append(str(e)))
        pg.goto(URL)
        pg.wait_for_selector("#diagram svg")
        yield pg
        assert pg.errors == [], f"Lỗi JavaScript: {pg.errors}"
        browser.close()


def run(pg, example, s):
    pg.select_option("#exampleSelect", example)
    pg.fill("#inputStr", s)


def test_offline_diagram_rendered(page):
    expect(page.locator("#diagram svg")).to_be_visible()
    assert page.evaluate("document.fonts.check('16px \"Space Grotesk\"')")


def test_step_and_back(page):
    run(page, "anbn", "aabb")
    for _ in range(3):
        page.click("#btnStep")
    expect(page.locator("#statStep")).to_have_text("2/5")
    expect(page.locator("#stack .item:not(.popped)")).to_have_count(3)  # A A Z
    page.click("#btnBack")
    expect(page.locator("#statStep")).to_have_text("1/5")


def test_keyboard_shortcuts(page):
    run(page, "anbn", "aabb")
    page.locator("body").click(position={"x": 5, "y": 5})
    page.keyboard.press("ArrowRight")
    page.keyboard.press("ArrowRight")
    expect(page.locator("#statStep")).to_have_text("1/5")


def test_accept_npda(page):
    run(page, "wwr", "abba")
    for _ in range(7):
        page.click("#btnStep")
    expect(page.locator("#status")).to_have_class("status accept")
    expect(page.locator("#tree g.node.win")).to_have_count(7)


def test_reject_with_reason(page):
    run(page, "anbn", "aab")
    for _ in range(4):
        page.click("#btnStep")
    expect(page.locator("#status")).to_have_class("status reject")
    expect(page.locator("#status")).to_contain_text("REJECT")


def test_mobile_no_horizontal_scroll(page):
    page.set_viewport_size({"width": 390, "height": 844})
    page.wait_for_timeout(300)
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
