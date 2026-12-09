"""Exercise the real Weekly print button logic with a synthetic twelve-team issue."""
from pathlib import Path
from shutil import which
from subprocess import run
from tempfile import TemporaryDirectory
import re

root = Path(__file__).resolve().parents[2]
js = (root / "src/fsffl/product/static/weekly_report.js").read_text()
fixture = Path(__file__).with_name("weekly_print_fixture.js").read_text()
chrome = which("google-chrome") or which("chromium")
assert chrome, "Chromium is required"

with TemporaryDirectory(prefix="weekly-print-") as work:
    work = Path(work)
    for height in (720, 700):
        html = work / f"print-{height}.html"
        pdf = work / f"print-{height}.pdf"
        html.write_text(
            "<!doctype html><html><head><meta charset='utf-8'>"
            "<title>Print regression fixture</title>"
            "<style>table { min-width: 1100px; }</style></head><body>"
            f"<script>{js}</script>"
            f"<style>@page weekly-edition {{ size:480pt {height}pt; }}</style>"
            f"<script>{fixture}</script></body></html>"
        )
        cmd = [chrome, "--headless", "--no-sandbox", "--disable-gpu",
               f"--user-data-dir={work / 'chrome'}", "--virtual-time-budget=2500",
               "--no-pdf-header-footer", f"--print-to-pdf={pdf}", html.as_uri()]
        printer = run(cmd, capture_output=True, text=True, timeout=35)
        assert printer.returncode == 0 and pdf.exists(), printer.stderr
        pages = run(["pdftotext", "-layout", str(pdf), "-"], check=True, text=True,
                    capture_output=True).stdout.split("\f")[:-1]
        assert len(pages) == 11, f"{height}pt layout printed {len(pages)} pages, expected 11"
        for i, page in enumerate(pages, 1):
            assert re.search(rf"/\s*{i:02d}\b", page), f"Page {i} lost its running footer"
            assert len(page.split()) > 30, f"Page {i} has only a footer or sparse content"
        assert "How The Upper Deckers 0 could miss" in " ".join(pages[-1].split())
        print(f"{height}pt print: 11 pages, matching footers, final story present")
