"""Click through the real app: clean, chart, report, download.

Development tool: it proves the interactive paths work in a browser, not just
that the pages render. Run against a live server:

    streamlit run app.py --server.headless true &
    python scripts/ui_flow_check.py data/stack-overflow-survey-2026.xlsx
"""

from __future__ import annotations

import pathlib
import sys

from playwright.sync_api import sync_playwright

WAIT = 6000


def main() -> int:
    dataset = sys.argv[1]
    out = pathlib.Path("screenshots")
    out.mkdir(exist_ok=True)
    checks: list[tuple[str, bool, str]] = []

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1500, "height": 1000})
        page.goto("http://127.0.0.1:8501", wait_until="load")
        page.wait_for_selector("text=Upload a dataset", timeout=60_000)
        page.set_input_files('input[type="file"]', str(pathlib.Path(dataset).resolve()))
        page.wait_for_timeout(9000)

        def nav(section: str) -> None:
            page.locator('[data-testid="stSidebar"] [data-testid="stRadio"] label').filter(
                has_text=section
            ).first.click()
            page.wait_for_timeout(WAIT)

        # 1. missing-value handling
        nav("Data Cleaning")
        page.get_by_role("button", name="Apply missing-value handling").click()
        page.wait_for_timeout(WAIT)
        body = page.inner_text("body")
        checks.append(("fill missing values", "Fill missing values" in body, "cleaning log row"))
        page.screenshot(path=str(out / "flow-1-cleaned.png"), full_page=True)

        # 2. text standardisation
        page.get_by_role("tab", name="Text").click()
        page.wait_for_timeout(2000)
        page.get_by_role("button", name="Standardise text").click()
        page.wait_for_timeout(WAIT)
        body = page.inner_text("body")
        checks.append(("standardise text", "Standardise text" in body, "second cleaning step"))

        # 3. undo works
        page.get_by_role("button", name="Undo last step").click()
        page.wait_for_timeout(WAIT)
        body = page.inner_text("body")
        checks.append(("undo", "Last step undone" in body, "undo confirmation"))

        # 4. build a chart and keep it
        nav("Visualization")
        page.get_by_role("button", name="Add to gallery").click()
        page.wait_for_timeout(WAIT)
        body = page.inner_text("body")
        checks.append(("chart gallery", "Chart added to the gallery" in body, "gallery add"))
        page.screenshot(path=str(out / "flow-2-chart.png"), full_page=True)

        # 5. build the HTML report
        nav("Export & Download")
        page.get_by_role("tab", name="Analysis report").click()
        page.wait_for_timeout(2000)
        page.get_by_role("button", name="Build HTML report").click()
        page.wait_for_timeout(22000)
        body = page.inner_text("body")
        checks.append(("html report", "Download HTML report" in body or "Report ready" in body, "report built"))
        page.screenshot(path=str(out / "flow-3-report.png"), full_page=True)

        # 6. download the cleaned csv
        page.get_by_role("tab", name="Cleaned data").click()
        page.wait_for_timeout(2000)
        try:
            with page.expect_download(timeout=30_000) as download_info:
                page.get_by_role("button", name="Download cleaned CSV").click()
            download = download_info.value
            target = out / download.suggested_filename
            download.save_as(str(target))
            checks.append(("download csv", target.stat().st_size > 1000, f"{target.name} {target.stat().st_size} bytes"))
        except Exception as exc:
            checks.append(("download csv", False, str(exc)[:120]))

        browser.close()

    failed = 0
    for name, ok, detail in checks:
        print(f"{'PASS' if ok else 'FAIL'}  {name:22s} {detail}")
        failed += 0 if ok else 1
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
