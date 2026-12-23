"""Drive the running app in a real browser and screenshot every section.

Development tool, not part of the app: it exists so the sections can be checked
the way a user meets them (upload, click, look). Requires playwright and a
server already running:

    streamlit run app.py --server.headless true &
    python scripts/ui_check.py data/sample-retail-orders.csv --prefix sample

Any section that renders a Streamlit exception is reported and the script
exits non-zero.
"""

from __future__ import annotations

import argparse
import pathlib
import sys

from playwright.sync_api import sync_playwright

SECTIONS = [
    "Dashboard",
    "Data Explorer",
    "Data Cleaning",
    "Exploratory Data Analysis",
    "Visualization",
    "Data Preprocessing",
    "Export & Download",
]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset")
    parser.add_argument("--url", default="http://127.0.0.1:8501")
    parser.add_argument("--prefix", default="run")
    parser.add_argument("--out", default="screenshots")
    parser.add_argument("--sheet", default=None)
    parser.add_argument("--wait", type=int, default=6000)
    args = parser.parse_args()

    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    problems: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1500, "height": 1000})
        page.goto(args.url, wait_until="load")
        page.wait_for_selector("text=Upload a dataset", timeout=60_000)

        page.set_input_files('input[type="file"]', str(pathlib.Path(args.dataset).resolve()))
        page.wait_for_timeout(args.wait)

        if args.sheet:
            selector = page.locator('[data-testid="stSidebar"] [data-testid="stSelectbox"]').first
            selector.click()
            page.get_by_role("option", name=args.sheet).click()
            page.wait_for_timeout(args.wait)

        for index, section in enumerate(SECTIONS, start=1):
            label = page.locator('[data-testid="stSidebar"] [data-testid="stRadio"] label').filter(
                has_text=section
            ).first
            label.click()
            page.wait_for_timeout(args.wait)
            shot = out / f"{args.prefix}-{index}-{section.lower().replace(' ', '-')}.png"
            page.screenshot(path=str(shot), full_page=True)
            exceptions = page.locator('[data-testid="stException"]').count()
            errors = page.locator('[data-testid="stAlert"]').count()
            if exceptions:
                problems.append(f"{section}: {exceptions} exception block(s)")
            print(f"{section:28s} exceptions={exceptions} alerts={errors} -> {shot.name}")

        browser.close()

    if problems:
        print("\nPROBLEMS:")
        for problem in problems:
            print(" -", problem)
        return 1
    print("\nAll sections rendered without an exception.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
