# M5 extension decision: US-04 score after a set of 10 problems

**Extension question:** What changes when the working Flask slice (US-01, US-02) must support another real product behavior without losing traceability or clear boundaries?

## Before coding: the evidence that defines the feature
| Item | Evidence |
|---|---|
| Story / requirement | US-04 (`docs/product-backlog.md`), FR-03, source E-02 (manual pp. 3, 20) |
| Why it connects | Depends on US-01. Counts what US-02 marks right. The M4 README noted that stored `outcome` makes a score derivable. |
| Acceptance criteria | AC1: when the set ends, the number of right answers is shown. AC2: the number of problems tried is shown. AC3: the right count equals the number of answers the system marked right during the set. |
| Reusable logic | `submit_answer`, `RIGHT`/`REVEALED` outcomes, `problem_status`, `InMemoryStore` |
| Route / interface change | New set start page, set progress page, and a way to add problems to a set |
| State the feature needs | Which problems belong to a set, and when a set is over |
| Uncertainty to test | What "problems tried" means, and whether a second-try right or a revealed problem counts as right |

## What changed, by responsibility
| Layer | Change |
|---|---|
| Flask (`app.py`, `templates/set.html`) | `POST /set`, `GET /set/<id>`, `POST /set/<id>/problem`. Routes call logic and redirect (same Post/Redirect/Get as before). No score arithmetic in a route or template. The problem page links back to the set when the problem belongs to one. |
| Logic (`dataman/logic.py`) | New: `start_set`, `set_progress`, `start_set_problem`, `SET_SIZE`. Changed: `start_problem` takes an optional `set_id` (default `None`) and `problem_status` returns it. `submit_answer` and every rule from M4 are untouched. |
| State/data (`dataman/store.py`) | **File unchanged.** A set is a second record kind held in a second `InMemoryStore` instance. Membership is stored on the problem (`set_id`). The score is derived from problem outcomes and never stored. |

## Test evidence
**Feature** (`test_flask.py`, `test_logic.py`): a set of 10 with 4 right on the first try, 3 right on the second try and 3 revealed. The page shows `Right answers: 7 out of 10 problems tried` (AC1, AC2). The count of problems the student was shown as RIGHT during the set was 7, equal to the score (AC3). No score appears after 9 problems. An 11th problem is refused. A new problem is refused while the current one is open.

**Change impact:** stand-alone problem path still works with no set. Reloading after a wrong answer inside a set does not use up the second try (the M5 reload fix holds). The correct result is still hidden after the first wrong answer inside a set. All 13 earlier tests pass unchanged. Total: 30 passing.

**Are the tests able to fail?** I broke the code on purpose. Counting revealed problems as right failed 3 tests. Computing the score before the set ends failed 1 logic test. The Flask test did not fail for that second change because the template also hides an early score, so two layers protect it.

**Live run** (real server, `curl`): 10 problems gave 7 right out of 10, and the 11th returned 400.

## Findings and classification
| Finding | Type | Decision |
|---|---|---|
| A single shared store would break: with a set at id 1, `GET /problem/1` returned HTTP 500 (`KeyError: 'left'`) because problem and set records share one id counter. | Weak responsibility boundary (avoided before it shipped, verified by experiment) | **Kept** two store instances. The store class was generic enough to need no change. |
| "Problems tried" is always 10 when the score appears, because a set ends only when 10 problems are finished. | Source ambiguity | **Documented** as Q-07 in `docs/requirements.md`. Logic counts problems with an attempt, so it stays correct if skipping is later allowed. |
| The backlog said US-04 "adds one summary display ... using results that already exist". It needed a new record kind, set membership and an end-of-set rule. | Design decision that needed revision | **Revised** the US-04 effort note in `docs/product-backlog.md`. |
| A set in progress is lost when the server restarts (set pages returned 404 after restart). | State/data problem, deferred | **Deferred.** Persistence is not added here. It depends on FR-05 and Q-04. |

## Kept, revised, deferred, next question
- **Kept:** M4 rules, the store class, the Post/Redirect/Get pattern.
- **Revised:** `start_problem` (optional `set_id`), US-04 backlog note, Q-07 added.
- **Deferred:** saving a set across restarts (FR-05, Q-04); problems chosen by an adult (FR-04, US-08), so sets are student-typed for now; the US-02 backlog effort note flagged in `m5-implementation-finding.md`.
- **Next question:** can a student skip a problem (Q-07), and if not, should the score line drop "problems tried" or keep it because FR-03 says so?
