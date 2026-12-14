# Year in Review · browser export evidence

[Open the sample PDF](FSFFL%20NEXT%20-%20Year%20in%20Review%202025.pdf) · [Page manifest](manifest.json) · [Stress manifest](stress-manifest.json)

All teams and scores are synthetic. The sample uses a 12-team round robin. The stress case adds a tie, an unverified championship, missing optional stories and charts, very long names and a story spanning three pages. No private league material is included.

## Pages rendered from the PDFs

| Cover | Board | Sundays |
| --- | --- | --- |
| ![Cover](cover.png) | ![Scoring board](board.png) | ![Sundays](sundays.png) |

| Profile | Continuation in the stress file | Final sample page |
| --- | --- | --- |
| ![Profile](profile.png) | ![Continuation](continuation.png) | ![Last page](last.png) |

## Chromium verification

| Fixture | Pages | Bytes | Save to Open PDF |
| --- | ---: | ---: | ---: |
| Sample | 15 | 3,031,992 | 2.357 s |
| Stress | 36 | 7,443,293 | 4.281 s |
| Stress at the other viewport width | 36 | 7,443,293 | 4.056 s |

The vendored renderer was already loaded. These are elapsed times on the Cloud computer. The repeated export completed with no leftover layout iframe. The run did not measure peak device memory. PyMuPDF checked every page for 480 × 720 pt bounds and one image. Poppler independently counted the pages and images. Each JPEG is 1280 × 1920 pixels.

Run `node tests/browser/check_review_pdf.mjs` with the same Playwright installation and environment as the Weekly fixed PDF workflow. It reads the actual capture DOM, compares page contents and order to the displayed edition, checks the weekly values and bar heights, and parses the resulting files. The workflow also runs the existing Weekly and Trade Annual regressions. See [draft PR #688](https://github.com/jderhagopian-stack/fsffl-next/pull/688) for run results.

Chromium opened a PDF in a separate viewer while another edition exported. The download action suggested **FSFFL NEXT - Year in Review 2025.pdf**. The native print handler was checked with a print spy. A physical iPhone was unavailable. Safari Share → Save to Files, the filename shown in Files, reopening, swiping, zoom and device memory remain unverified.

## iPhone-sized WebKit

[Two-engine browser run](https://github.com/jderhagopian-stack/fsffl-next/actions/runs/49332538218) passed on the planner and browser fixtures before the final shared control guards. WebKit produced 15 pages in 2.103 s (3,288,148 bytes) and 36 pages twice in 4.061 s and 4.479 s (8,046,502 bytes each). The page assignments matched Chromium. The PR links the rerun on the complete candidate.
