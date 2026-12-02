# DataMan Flask slice (Module 5)

Same slice as the Module 4 text prototype (`docs/decisions/prototype/`):
**US-01** immediate right/wrong feedback (FR-01) and **US-02** second try after a
wrong answer (FR-06). Evidence E-02. No new features.

## Run (Codespaces or local)
```
cd m5-flask
pip install -r requirements.txt
flask --app app run          # Codespaces forwards the port; open it in the browser
python -m pytest -q          # 30 tests
```
Try: `/` -> `6 x 7` -> answer `40` (WRONG, 1 try left) -> reload the page (nothing
changes) -> answer `42` (RIGHT).

## Where things are
| Responsibility | File | Notes |
|---|---|---|
| Flask entry point and routes | `app.py` | `create_app(store)`; routes only translate HTTP to logic calls |
| Pages | `templates/` | Display what logic returns; no rules |
| Business logic | `dataman/logic.py` | Copied from M4. One addition: `problem_status` (read-only) |
| Data/state boundary | `dataman/store.py` | M4 in-memory store, unchanged, injected into `create_app` |
| Acceptance tests (Flask) | `test_flask.py` | Via Flask test client |
| Logic tests | `test_logic.py` | M4 tests plus one for `problem_status` |

Routes: `GET /` form, `POST /problem` (start, 303 to the problem page),
`GET /problem/<id>` (show state), `POST /problem/<id>/answer` (submit, 303 back).

## Traceability: backlog criterion -> Flask test
| Criterion (docs/product-backlog.md) | Test in `test_flask.py` |
|---|---|
| US-01: right/wrong shown, clearly different | `test_us01_right_and_wrong_look_different` |
| US-02: wrong answer offers a second try on the same problem | `test_us02_wrong_first_offers_second_try_without_revealing` |
| US-02: right on second try shows right | `test_us02_right_on_second_try` |
| US-02: wrong twice shows correct result; no further tries | `test_us02_two_wrong_reveals_result_and_closes` |
| M4 assumption: non-number does not use a try | `test_invalid_answer_does_not_use_a_try` |
| US-02 under a browser reload (new in M5) | `test_us02_reloading_the_result_page_does_not_use_up_the_second_try` |

## Extension: US-04 score after a set of 10 (FR-03)
Routes added: `POST /set`, `GET /set/<id>`, `POST /set/<id>/problem`. Logic added:
`start_set`, `set_progress`, `start_set_problem`. `store.py` unchanged; sets use a
second store instance. Try: `/` -> "Practice a set of 10 problems".

| US-04 criterion | Test in `test_flask.py` |
|---|---|
| Set ends -> right answers shown; problems tried shown | `test_us04_ac1_ac2_score_and_problems_tried_shown_when_the_set_ends` |
| Score equals answers marked right during the set | `test_us04_ac3_score_equals_answers_marked_right_during_the_set` |
| No score before the set ends; no 11th problem | `test_us04_no_score_is_shown_before_the_set_ends`, `test_us04_no_eleventh_problem` |
| Change impact: stand-alone path, reload, reveal rule | `test_change_impact_*` (4 tests) |

Findings: `docs/decisions/m5-implementation-finding.md` (first slice) and
`docs/decisions/m5-extension-us04-score.md` (this extension).
