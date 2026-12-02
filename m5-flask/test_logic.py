"""Tests the business rules with NO text interface. Run: python test_logic.py
(also works with pytest)."""
from dataman import logic
from dataman.store import InMemoryStore


def raises(fn, *args):
    try:
        fn(*args)
    except logic.RuleError:
        return True
    return False


def new(problem):
    s = InMemoryStore()
    return s, logic.start_problem(s, problem)["problem_id"]


def test_us01_right_and_wrong_for_all_four_operations():
    for text, good, bad in [("12 + 5", "17", "18"), ("9 - 4", "5", "6"),
                            ("6 x 7", "42", "41"), ("20 / 4", "5", "4")]:
        s, pid = new(text)
        assert logic.submit_answer(s, pid, good)["verdict"] == "right"
        s, pid = new(text)
        assert logic.submit_answer(s, pid, bad)["verdict"] == "wrong"


def test_us02_wrong_first_offers_second_try_without_revealing():
    s, pid = new("6 x 7")
    r = logic.submit_answer(s, pid, "40")
    assert r["verdict"] == "wrong" and r["tries_left"] == 1
    assert not r["finished"] and r["correct_result"] is None


def test_us02_right_on_second_try():
    s, pid = new("6 x 7")
    logic.submit_answer(s, pid, "40")
    r = logic.submit_answer(s, pid, "42")
    assert r["verdict"] == "right" and r["finished"]


def test_us02_two_wrong_reveals_and_closes():
    s, pid = new("6 x 7")
    logic.submit_answer(s, pid, "40")
    r = logic.submit_answer(s, pid, "41")
    assert r["verdict"] == "wrong" and r["finished"] and r["correct_result"] == 42
    assert raises(logic.submit_answer, s, pid, "42")  # no third try


def test_invalid_input_does_not_use_a_try():
    s, pid = new("6 x 7")
    assert raises(logic.submit_answer, s, pid, "abc")
    assert logic.submit_answer(s, pid, "40")["tries_left"] == 1


def test_unsupported_problems_rejected():
    s = InMemoryStore()
    assert raises(logic.start_problem, s, "7 / 2")   # remainder: US-03 unresolved
    assert raises(logic.start_problem, s, "7 / 0")
    assert raises(logic.start_problem, s, "seven plus two")


def test_problem_status_is_read_only_and_keeps_the_reveal_rule():
    """Added in M5 (needed after a Flask redirect). Does not use a try."""
    s, pid = new("6 x 7")
    assert logic.problem_status(s, pid)["verdict"] is None
    logic.submit_answer(s, pid, "40")
    for _ in range(3):  # repeated reads change nothing
        st = logic.problem_status(s, pid)
        assert st["verdict"] == "wrong" and st["tries_left"] == 1
        assert st["correct_result"] is None and not st["finished"]
    logic.submit_answer(s, pid, "41")
    st = logic.problem_status(s, pid)
    assert st["finished"] and st["correct_result"] == 42
    assert raises(logic.problem_status, s, 999)


# ---- US-04 / FR-03: score after a set of 10 (M5 extension) ----------------

# (problem, answers typed, marked right?)  7 right of 10:
# right first try, right on 2nd try (still right), and revealed (not right).
SET_PLAN = [
    ("1 + 1", ["2"], True), ("2 + 2", ["5", "4"], True), ("3 + 3", ["1", "2"], False),
    ("4 x 4", ["16"], True), ("9 - 4", ["0", "1"], False), ("8 / 2", ["4"], True),
    ("5 x 5", ["24", "25"], True), ("7 - 7", ["1", "2"], False),
    ("6 + 1", ["7"], True), ("2 x 9", ["18"], True),
]


def new_set():
    problems, sets = InMemoryStore(), InMemoryStore()
    return problems, sets, logic.start_set(sets)["set_id"]


def play(problems, sets, set_id, text, answers):
    pid = logic.start_set_problem(problems, sets, set_id, text)["problem_id"]
    for a in answers:
        logic.submit_answer(problems, pid, a)
    return pid


def test_us04_score_counts_right_incl_second_try_and_not_revealed():
    problems, sets, sid = new_set()
    for text, answers, _ in SET_PLAN:
        play(problems, sets, sid, text, answers)
    p = logic.set_progress(problems, sets, sid)
    assert p["complete"] and p["right"] == 7 and p["tried"] == 10
    # criterion 3: score equals the number of problems the system marked right
    marked_right = sum(1 for r in problems.list_all() if r["outcome"] == "right")
    assert p["right"] == marked_right == sum(1 for *_, ok in SET_PLAN if ok)


def test_us04_no_score_before_the_set_ends():
    problems, sets, sid = new_set()
    for text, answers, _ in SET_PLAN[:9]:
        play(problems, sets, sid, text, answers)
    p = logic.set_progress(problems, sets, sid)
    assert not p["complete"] and p["right"] is None and p["tried"] is None
    assert p["started"] == 9 and p["finished"] == 9


def test_us04_next_problem_waits_for_the_current_one_to_finish():
    problems, sets, sid = new_set()
    pid = logic.start_set_problem(problems, sets, sid, "6 x 7")["problem_id"]
    logic.submit_answer(problems, pid, "40")            # one try left: still open
    assert raises(logic.start_set_problem, problems, sets, sid, "1 + 1")
    assert logic.set_progress(problems, sets, sid)["current_problem_id"] == pid


def test_us04_no_eleventh_problem():
    problems, sets, sid = new_set()
    for text, answers, _ in SET_PLAN:
        play(problems, sets, sid, text, answers)
    assert raises(logic.start_set_problem, problems, sets, sid, "1 + 1")


def test_us04_rejected_problem_does_not_join_the_set():
    problems, sets, sid = new_set()
    assert raises(logic.start_set_problem, problems, sets, sid, "7 / 2")
    assert logic.set_progress(problems, sets, sid)["started"] == 0


def test_us04_unknown_set_is_a_rule_error():
    problems, sets, _ = new_set()
    assert raises(logic.set_progress, problems, sets, 999)


def test_change_impact_standalone_problem_is_unchanged_by_sets():
    s, pid = new("6 x 7")
    assert logic.problem_status(s, pid)["set_id"] is None
    assert logic.submit_answer(s, pid, "40")["tries_left"] == 1


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
