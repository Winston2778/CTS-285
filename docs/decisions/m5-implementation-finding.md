# M5 implementation finding: the second try is a state problem in HTTP, not only a rule

**Slice:** US-01 and US-02 (FR-01, FR-06, evidence E-02), moved from the M4 text
prototype into Flask (`m5-flask/`).

## What Flask confirmed
- **The layer split held.** `dataman/logic.py` and `dataman/store.py` were copied
  from M4 byte-for-byte (`diff -r` clean) and all 6 M4 logic tests passed in the
  new folder before any Flask code existed (commit `07ebee9`). Routes in
  `app.py` contain no right/wrong or tries rule.
- **The reveal rule survived the interface change.** The Flask test
  `test_us02_wrong_first_offers_second_try_without_revealing` shows the page
  after the first wrong answer contains neither "correct result" nor `42`.
- **M4 assumption confirmed in HTTP:** a non-number answer returns 400 and leaves
  `attempts == []` (`test_invalid_answer_does_not_use_a_try`).

## What Flask exposed
**Defect (coding / weak implementation choice).** My first Flask version rendered
the result directly in the `POST` response (commit `c90bb3f`). All 5 criterion
tests passed, yet a browser reload re-sends that POST. The test added in commit
`12ac135` re-sent the request and failed:

```
AssertionError: reload consumed the second try
assert 2 == 1   where 2 = len([40, 40])
```

The student's single reload recorded a second attempt of `40`, so US-02's "one
more try" was lost without the student answering again. Every M4 test and the
first five Flask tests missed this, because the text prototype and the test
client both call the logic once per action. A browser request is not that.

**Fix (commit `b7c0444`).** Post/Redirect/Get: `POST .../answer` records the
attempt and redirects (303) to `GET /problem/<id>`; a reload repeats the GET,
which changes nothing. That GET needed a way to re-display the current state, and
the M4 `submit_answer` return value was only available during the POST. I added
`logic.problem_status`, a read-only function with the same reveal rule. This is
the one change to the M4 logic: it is additive, existing functions are untouched,
and `test_problem_status_is_read_only_and_keeps_the_reveal_rule` covers it.

## What it forced me to reconsider
1. **M4 README item 1 is now evidenced.** It predicted that US-02 "needs new
   *state*". The backlog still says US-02 "needs no new screens or data"
   (`docs/product-backlog.md`, US-02 Relative Effort). The reload failure is
   concrete evidence that this note is wrong: the page-to-page memory must live
   server-side and the interface must be able to re-read it. **Not yet updated;
   the next action below.**
2. **The data/state boundary is adequate for this stage, not for later.** Checked
   by hand: after restarting the Flask server, `GET /problem/1` returned 404
   ("No problem with id 1."), because `InMemoryStore` lives in the process. Any
   multi-process server would also split it. Also, any visitor can open
   `/problem/<n>` by guessing an id, since records have no owner. Both trace to
   the unresolved Q-04 (how a student is recognized) and are not defects in this
   slice.

## Classification (per the assignment's categories)
| Observation | Type |
|---|---|
| Reload burned the second try | Weak implementation choice (render on POST), found by test; fixed |
| US-02 backlog effort note | Design assumption that no longer holds |
| Records lost on restart; guessable ids | State/data problem, deferred; tied to Q-04 |
| Remainder division, digit limits, negatives (M4 items 4, 5) | Unresolved source questions; not touched |

## Next action
Update the US-02 effort/dependency note in `docs/product-backlog.md` to say it
needs per-problem server-side state and a redisplay path, and link this finding.
Open question for the next module: replace `InMemoryStore` with a database-backed
class with the same four methods, and decide whether an id in the URL is enough
or Q-04 must be settled first.
