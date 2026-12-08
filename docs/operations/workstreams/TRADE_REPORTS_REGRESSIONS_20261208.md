# Trade Read, Reports history and Atlas Capital regressions

**Scope:** presentation and regression checks only; no change to models, ranks, APIs, persistence, or Start / Sit. Baseline main: `1f885c21921068a785c5bdadcf0c960b40c1581d`.

- Trade Read reserves directional prose for at least 5 season starter points, 0.5 title probability percentage points, and 1 Intrinsic point where relevant. These are narrative cutoffs, not analytical gates; charts, source values and Decision stay intact.
- A historical exhibit has a visible Back to Record Book control. Selecting History also returns to the book even when History is already active. Keyboard focus returns to the book heading.
- PR #662's Capital warning was a fixture mismatch, not a proven runtime defect. The baseline already recognizes the two disclosure selectors. The regression now also exercises each disclosure's open state independently after rendering.
- Focused validation: 16 passed, 1 skipped before hosted stable-head CI. Await reviewed stable-head suite before any promotion. No deployment is included in this change.

Review follow-up: compare both annual lineup rows before writing a future claim. When the material years disagree, say the impact is mixed. Otherwise name the supported year(s), and name the relevant Intrinsic horizon rather than generalizing one value period. Mixed-direction, reversed-order, sparse-year and mixed-Intrinsic cases are covered by the Trade Read regression.
