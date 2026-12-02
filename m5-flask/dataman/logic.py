"""Business logic layer: US-01 (immediate right/wrong feedback) and
US-02 (second try after a wrong answer, then show the correct result).

No print(), no input(), no knowledge of the interface. Every function takes the
store as a parameter so the rules run (and are tested) without the text
interface, and can be reused unchanged by Flask.

STATE DECISION: the second try means the system must remember something between
two submissions. That memory is the problem record: its `attempts` list and its
`outcome`. Tries left are DERIVED (MAX_TRIES - attempts used), not stored.

    outcome None        -> still open (0 or 1 attempts used)
    outcome "right"     -> student answered correctly (on try 1 or try 2)
    outcome "revealed"  -> two wrong answers; correct result was shown; closed
"""
import re

MAX_TRIES = 2
RIGHT = "right"
WRONG = "wrong"
REVEALED = "revealed"

_PROBLEM = re.compile(r"^\s*(-?\d+)\s*([+\-*/x\u00d7\u00f7])\s*(-?\d+)\s*$", re.I)
_OPS = {"+": "+", "-": "-", "*": "*", "x": "*", "\u00d7": "*", "/": "/", "\u00f7": "/"}


class RuleError(ValueError):
    """A business rule was broken. The message is safe to show a student."""


def parse_problem(text):
    match = _PROBLEM.match(text or "")
    if not match:
        raise RuleError("Enter a problem like 12 + 5, 9 - 4, 6 x 7 or 20 / 4.")
    left, op, right = int(match.group(1)), _OPS[match.group(2).lower()], int(match.group(3))
    correct_result(left, op, right)  # reject unsupported problems up front
    return left, op, right


def correct_result(left, op, right):
    if op == "+":
        return left + right
    if op == "-":
        return left - right
    if op == "*":
        return left * right
    if right == 0:
        raise RuleError("You cannot divide by zero.")
    quotient, remainder = divmod(left, right)
    if remainder:
        # FR-02 / US-03 (Refine) and Q-02 are unresolved, so this slice does
        # not judge remainder answers.
        raise RuleError("Division with a remainder is not supported yet (US-03).")
    return quotient


def parse_answer(text):
    try:
        return int((text or "").strip())
    except ValueError:
        raise RuleError("Enter your answer as a whole number.")


def _tries_left(record):
    if record["outcome"] is not None:
        return 0
    return MAX_TRIES - len(record["attempts"])


def start_problem(store, problem_text, set_id=None):
    """`set_id` (added for US-04) says which practice set the problem belongs to.
    None means a stand-alone problem, which is exactly the M4/M5 behavior."""
    left, op, right = parse_problem(problem_text)
    record = store.add(
        {"left": left, "op": op, "right": right, "attempts": [], "outcome": None,
         "set_id": set_id}
    )
    return {"problem_id": record["id"], "tries_left": _tries_left(record)}


def submit_answer(store, problem_id, answer_text):
    """Check one answer. Returns what the interface may show.

    `correct_result` is included ONLY when the problem is revealed (two wrong
    answers), so an interface cannot leak it after the first wrong answer.
    """
    record = store.get(problem_id)
    if record is None:
        raise RuleError(f"No problem with id {problem_id}.")
    if record["outcome"] is not None:
        raise RuleError("This problem is finished. No further tries are offered.")
    answer = parse_answer(answer_text)  # bad input does NOT use up a try

    record["attempts"].append(answer)
    correct = correct_result(record["left"], record["op"], record["right"])
    if answer == correct:
        record["outcome"] = RIGHT
    elif len(record["attempts"]) >= MAX_TRIES:
        record["outcome"] = REVEALED
    store.save(record)

    return {
        "problem_id": record["id"],
        "verdict": RIGHT if answer == correct else WRONG,
        "tries_left": _tries_left(record),
        "finished": record["outcome"] is not None,
        "correct_result": correct if record["outcome"] == REVEALED else None,
    }


def problem_status(store, problem_id):
    """Read-only view of a problem for an interface that must re-display it
    (e.g. after a redirect or page reload). Changes nothing.

    Added in M5: Flask requests are separate, so the page can no longer rely on
    the return value of the submit call. Same reveal rule as submit_answer:
    `correct_result` only once the problem is revealed.
    """
    record = store.get(problem_id)
    if record is None:
        raise RuleError(f"No problem with id {problem_id}.")
    correct = correct_result(record["left"], record["op"], record["right"])
    last = record["attempts"][-1] if record["attempts"] else None
    verdict = None if last is None else (RIGHT if last == correct else WRONG)
    return {
        "problem_id": record["id"],
        "problem_text": f"{record['left']} {record['op']} {record['right']}",
        "set_id": record.get("set_id"),
        "verdict": verdict,
        "tries_left": _tries_left(record),
        "finished": record["outcome"] is not None,
        "correct_result": correct if record["outcome"] == REVEALED else None,
    }


# ---------------------------------------------------------------------------
# US-04 / FR-03: score after a set of 10 problems (added in M5, extension)
#
# STATE DECISION: a set is its own small record ({"size"}) kept in a SECOND
# store instance of the same class, so set ids and problem ids cannot collide.
# Which problems belong to a set is stored on the PROBLEM (its `set_id`).
# The score is DERIVED from the problems' outcomes, never stored, so it cannot
# disagree with what the system marked right (US-04 criterion 3).
# ---------------------------------------------------------------------------
SET_SIZE = 10


def start_set(set_store):
    record = set_store.add({"size": SET_SIZE})
    return {"set_id": record["id"], "size": record["size"]}


def _members(problem_store, set_id):
    members = [r for r in problem_store.list_all() if r.get("set_id") == set_id]
    return sorted(members, key=lambda r: r["id"])


def set_progress(problem_store, set_store, set_id):
    """Where a set stands. `right` and `tried` are None until the set ends, so an
    interface cannot show a score early (same discipline as `correct_result`)."""
    record = set_store.get(set_id)
    if record is None:
        raise RuleError(f"No set with id {set_id}.")
    size = record["size"]
    members = _members(problem_store, set_id)
    finished = [r for r in members if r["outcome"] is not None]
    open_problems = [r for r in members if r["outcome"] is None]
    complete = len(members) == size and not open_problems
    return {
        "set_id": set_id,
        "size": size,
        "started": len(members),
        "finished": len(finished),
        "complete": complete,
        "current_problem_id": open_problems[0]["id"] if open_problems else None,
        # "right" = what the system marked right (on try 1 or try 2);
        # a revealed problem is not right. "tried" = problems with an attempt.
        "right": sum(1 for r in members if r["outcome"] == RIGHT) if complete else None,
        "tried": sum(1 for r in members if r["attempts"]) if complete else None,
    }


def start_set_problem(problem_store, set_store, set_id, problem_text):
    """Add the next problem to a set. One problem at a time, at most SET_SIZE."""
    progress = set_progress(problem_store, set_store, set_id)
    if progress["complete"]:
        raise RuleError("This set is finished. Start a new set to keep practicing.")
    if progress["current_problem_id"] is not None:
        raise RuleError("Finish the current problem before starting the next one.")
    return start_problem(problem_store, problem_text, set_id=set_id)
