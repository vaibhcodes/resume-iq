"""
Reusable Playwright screenshot & demo GIF capture script for ResumeIQ.
Captures genuine 1440x900 screenshots of the REAL running frontend using the
fictional demo data from examples/ — never generates fake mockups.

Prerequisites (run on a machine with dependencies installed):
  1. Start backend + frontend (e.g. `docker compose up --build` OR uvicorn + vite)
  2. pip install playwright pillow && playwright install chromium
  3. python scripts/capture_screenshots.py --url http://localhost:3000
"""
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHOT_DIR = ROOT / "docs" / "assets" / "screenshots"
DEMO_DIR = ROOT / "docs" / "assets" / "demo"


def capture(url: str, make_gif: bool = True) -> None:
    from playwright.sync_api import sync_playwright

    SHOT_DIR.mkdir(parents=True, exist_ok=True)
    DEMO_DIR.mkdir(parents=True, exist_ok=True)

    frames = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.goto(url, wait_until="networkidle")

        def snap(filename: str) -> None:
            out = SHOT_DIR / filename
            page.screenshot(path=str(out), full_page=False)
            frames.append(out)
            print(f"Captured {out}")

        snap("01-home.png")
        snap("02-resume-upload.png")

        # Click Load Sample Resume if present
        load_btn = page.get_by_role("button", name="Load Sample")
        if load_btn.count() > 0:
            load_btn.first.click()
            page.wait_for_timeout(400)

        # Trigger real analysis if Analyze button exists
        run_btn = page.get_by_role("button", name="Analyze")
        if run_btn.count() > 0:
            run_btn.first.click()
            page.wait_for_timeout(1500)

        snap("03-analysis-dashboard.png")
        snap("04-score-breakdown.png")

        for tab_label, fname in (
            ("Evidence Explorer", "05-skill-evidence.png"),
            ("Score & Skill Matrix", "06-job-matching.png"),
            ("Bullet Review", "07-bullet-feedback.png"),
            ("Bullet Review", "08-claim-verification.png"),
            ("Version Diff & Export", "09-version-comparison.png"),
            ("Version Diff & Export", "10-export-report.png"),
        ):
            tab = page.get_by_role("button", name=tab_label)
            if tab.count() > 0 and not tab.first.is_disabled():
                tab.first.click()
                page.wait_for_timeout(500)
                snap(fname)

        browser.close()

    if make_gif and len(frames) >= 2:
        from PIL import Image
        imgs = [Image.open(f).convert("RGB").resize((1080, 675)) for f in frames]
        gif_path = DEMO_DIR / "resumeiq_demo.gif"
        imgs[0].save(
            gif_path,
            save_all=True,
            append_images=imgs[1:],
            duration=2200,
            loop=0,
            optimize=True,
        )
        print(f"Created demo GIF: {gif_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Capture real ResumeIQ screenshots at 1440x900.")
    parser.add_argument("--url", default="http://localhost:3000")
    parser.add_argument("--no-gif", action="store_true")
    args = parser.parse_args()
    capture(args.url, make_gif=not args.no_gif)
