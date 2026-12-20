# Essential meal scheduling correction

Verified locally on 20 December 2026 after the Phase 6 acceptance baseline.

The reported request was seven days in Dubai, two adults, an AED 10,000 total party
budget, beaches, affordable accommodation and relaxed pace. Its stored draft reported
missing dinner on days 3/5 and missing lunch on day 4.

The scheduler applied its default meal cutoffs to meal completion: lunch had to
finish by 15:00 and dinner by 21:00. Thus a 14:55–15:25 lunch and 20:40–21:10 dinner
were rejected despite fitting inside the available day. These default cutoffs now
limit the meal's start. Full durations, venue hours, supported travel times and the
user's arrival/departure/day window remain enforced. Each meal retains its cost line
and party quantity; missing meals are still blocking when they genuinely cannot fit.

The same request now completes with **21 priced meals** and a conservative total of
**AED 9,279.60**, within the original AED 10,000 budget. The previous incomplete draft
was AED 8,333.60; the corrected total includes the previously missing food costs and
contingency. No sources, route durations or user requirements were changed.

Verification passed:

- 198 Python tests, including cutoff-start/full-duration boundaries, protected
  departure windows and the reported request in both balanced and relaxed pace.
- 19 Chrome browser tests, including the seven-day, two-person beach request through
  the UI, signed proxy and fixture worker.
- An independent request through the actual localhost frontend and persistent backend
  returned `completed`, seven days, 21 meals, AED 9,279.60 and zero blocking issues.
- Python lint/format/mypy, frontend types/lint and API-contract drift checks.

Local result and HTTP summary are under `data/runtime/meal-window-fix`. This is
fixture evidence, not a live-price or hosted claim. The backend on port 8000 was
restarted to load the correction; the frontend remains on port 3000.

Existing saved results are immutable and retain their original outcome. Submit a
new plan to use the correction. Hosted verification remains pending.
