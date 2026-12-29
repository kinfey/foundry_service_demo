"""Playwright smoke tests of the static UI (no agent calls). Run: pytest evals/e2e -q"""
import os

from playwright.sync_api import sync_playwright

BASE = os.getenv("BASE_URL", "http://127.0.0.1:8000")


def test_ui_tabs_and_mcdonalds_theme():
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page()
        page.goto(BASE)
        assert page.evaluate("getComputedStyle(document.querySelector('.topbar')).backgroundColor") == "rgb(218, 41, 28)"
        for tab, panel in (("compare", "#panel-compare"), ("eval", "#panel-eval"), ("diff", "#panel-diff")):
            page.click(f'[data-testid="tab-{tab}"]')
            assert page.is_visible(panel)
        assert "Hosted Agent" in page.inner_text('[data-testid="diff-table"]')
        page.click('[data-testid="tab-arch"]')
        assert page.is_visible("#panel-arch")
        for lang, word in (("en", "Architecture"), ("zh-Hans", "系统架构"), ("zh-Hant", "系統架構")):
            page.click(f'[data-testid="lang-{lang}"]')
            assert word in page.inner_text('[data-testid="tab-arch"]')
            page.wait_for_function(f"document.querySelector('[data-testid=arch-frame]').src.includes('lang={lang}')")
            assert page.locator("#flow-steps li").count() == 7
        b.close()
