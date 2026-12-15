"""Chromium smoke checks for heading visibility, theme and viewport overflow."""

import os, json
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from qa.release_browser import service, ROUTES, recorded_click


def main():
    out = Path("qa-output/layout")
    out.mkdir(parents=True, exist_ok=True)
    checks = []
    errors = []
    with service("responsive", None, out) as origin, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("QA_CHROMIUM"))
        page = browser.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(origin + "/datasets")
        page.evaluate("localStorage.setItem('costleak-theme', 'light')")
        page.reload()
        expect(page.locator("html")).to_have_attribute("data-theme", "dark")
        expect(page.get_by_role("button", name="Switch to light mode")).to_have_count(0)
        recorded_click(
            page, page.get_by_role("button", name="Run demo analysis"), "/analysis/demo"
        )
        expect(page.get_by_role("heading", name="Executive overview")).to_be_visible()
        for width in (1440, 820, 390):
            page.set_viewport_size({"width": width, "height": 900})
            for theme in ("dark",):
                expect(page.locator("html")).to_have_attribute("data-theme", theme)
                for route, name in ROUTES.items():
                    if route == "/qa-missing-page":
                        continue
                    if width < 768:
                        page.get_by_label("Navigate to workspace").select_option(route)
                    else:
                        page.get_by_role("navigation", name="Main navigation").locator(
                            f'a[href="{route}"]'
                        ).click()
                    expect(
                        page.locator("main").get_by_role(
                            "heading", name=name, exact=True
                        )
                    ).to_be_visible()
                    page.wait_for_timeout(200)
                    overflow = page.evaluate(
                        "document.documentElement.scrollWidth-window.innerWidth"
                    )
                    checks.append(
                        dict(width=width, theme=theme, path=route, overflow=overflow)
                    )
                    if overflow or route == "/":
                        page.screenshot(
                            path=out / f"{width}-{theme}-{route[1:] or 'home'}.png"
                        )
        browser.close()
    (out / "matrix.json").write_text(
        json.dumps(dict(errors=errors, checks=checks), indent=2)
    )
    issues = [c for c in checks if c["overflow"] > 0]
    print(len(checks), issues, errors)
    assert not issues and not errors


if __name__ == "__main__":
    main()
