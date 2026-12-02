"""Acceptance-criterion tests run against the Flask app through the test client.
Each test names the backlog criterion it verifies (docs/product-backlog.md)."""
import re

import pytest

from app import create_app
from dataman.store import InMemoryStore


@pytest.fixture
def store():
    return InMemoryStore()


@pytest.fixture
def client(store):
    return create_app(store).test_client()


def start(client, problem="6 x 7"):
    r = client.post("/problem", data={"problem": problem}, follow_redirects=True)
    pid = int(re.search(r"/problem/(\d+)/answer", r.get_data(as_text=True)).group(1))
    return pid


def answer(client, pid, value, follow=True):
    return client.post(f"/problem/{pid}/answer", data={"answer": value},
                       follow_redirects=follow)


def test_us01_right_and_wrong_look_different(client):
    pid = start(client)
    wrong = answer(client, pid, "40").get_data(as_text=True)
    pid2 = start(client)
    right = answer(client, pid2, "42").get_data(as_text=True)
    assert "WRONG" in wrong and "RIGHT" not in wrong
    assert "RIGHT" in right and "WRONG" not in right


def test_us02_wrong_first_offers_second_try_without_revealing(client):
    pid = start(client)
    page = answer(client, pid, "40").get_data(as_text=True)
    assert "WRONG" in page and "Try again on the same problem" in page
    assert "1 try left" in page
    assert "correct result" not in page and "42" not in page


def test_us02_right_on_second_try(client):
    pid = start(client)
    answer(client, pid, "40")
    page = answer(client, pid, "42").get_data(as_text=True)
    assert "RIGHT" in page and "Try another problem" in page


def test_us02_two_wrong_reveals_result_and_closes(client):
    pid = start(client)
    answer(client, pid, "40")
    page = answer(client, pid, "41").get_data(as_text=True)
    assert "The correct result is 42" in page
    third = answer(client, pid, "42")
    assert third.status_code == 400 and "finished" in third.get_data(as_text=True)


def test_invalid_answer_does_not_use_a_try(client, store):
    pid = start(client)
    bad = answer(client, pid, "abc")
    assert bad.status_code == 400 and "whole number" in bad.get_data(as_text=True)
    assert store.get(pid)["attempts"] == []


def browser_refresh(client, response, post_url, post_data):
    """Re-send what the browser would send on reload: the redirect target if the
    POST redirected (Post/Redirect/Get), otherwise the same POST again."""
    if response.status_code in (301, 302, 303):
        return client.get(response.headers["Location"])
    return client.post(post_url, data=post_data)


def test_us02_reloading_the_result_page_does_not_use_up_the_second_try(client, store):
    """US-02: a wrong answer earns ONE more try. A page reload is not the student
    making that attempt."""
    pid = start(client)
    url = f"/problem/{pid}/answer"
    first = client.post(url, data={"answer": "40"})
    reloaded = browser_refresh(client, first, url, {"answer": "40"})
    assert len(store.get(pid)["attempts"]) == 1, "reload consumed the second try"
    assert store.get(pid)["outcome"] is None
    page = reloaded.get_data(as_text=True)
    assert "WRONG" in page and "1 try left" in page and "correct result" not in page


# ===========================================================================
# US-04 / FR-03 (extension): score after a set of 10 problems
# Backlog criteria:
#   AC1 set ends -> number of right answers shown
#   AC2 set ends -> number of problems tried shown
#   AC3 score's right count == answers the system marked right during the set
# ===========================================================================
SET_PLAN = [
    ("1 + 1", ["2"]), ("2 + 2", ["5", "4"]), ("3 + 3", ["1", "2"]),
    ("4 x 4", ["16"]), ("9 - 4", ["0", "1"]), ("8 / 2", ["4"]),
    ("5 x 5", ["24", "25"]), ("7 - 7", ["1", "2"]), ("6 + 1", ["7"]),
    ("2 x 9", ["18"]),
]  # 7 are marked RIGHT (incl. 3 on the second try); 3 are revealed (WRONG)


def start_set(client):
    r = client.post("/set")
    assert r.status_code == 303
    return r.headers["Location"]


def play_problem(client, set_url, text, answers):
    """Start the next problem in the set, answer it, return the final page."""
    r = client.post(f"{set_url}/problem", data={"problem": text})
    assert r.status_code == 303, r.get_data(as_text=True)
    problem_url = r.headers["Location"]
    for a in answers:
        assert client.post(f"{problem_url}/answer", data={"answer": a}).status_code == 303
    return client.get(problem_url).get_data(as_text=True)


def score_on(page):
    right = re.search(r'id="score-right">(\d+)<', page)
    tried = re.search(r'id="score-tried">(\d+)<', page)
    return (int(right.group(1)), int(tried.group(1))) if right and tried else None


def play_full_set(client):
    set_url = start_set(client)
    seen_right = 0
    for text, answers in SET_PLAN:
        page = play_problem(client, set_url, text, answers)
        seen_right += "RIGHT" in page          # what the student was shown
    return set_url, seen_right


def test_us04_ac1_ac2_score_and_problems_tried_shown_when_the_set_ends(client):
    set_url, _ = play_full_set(client)
    page = client.get(set_url).get_data(as_text=True)
    assert "Set finished" in page
    assert score_on(page) == (7, 10)


def test_us04_ac3_score_equals_answers_marked_right_during_the_set(client):
    set_url, seen_right = play_full_set(client)
    right, _ = score_on(client.get(set_url).get_data(as_text=True))
    assert seen_right == 7 and right == seen_right


def test_us04_no_score_is_shown_before_the_set_ends(client):
    set_url = start_set(client)
    for text, answers in SET_PLAN[:9]:
        play_problem(client, set_url, text, answers)
    page = client.get(set_url).get_data(as_text=True)
    assert score_on(page) is None and "Right answers" not in page
    assert "9 of 10 problems finished" in page


def test_us04_cannot_start_the_next_problem_until_the_current_one_is_finished(client):
    set_url = start_set(client)
    first = client.post(f"{set_url}/problem", data={"problem": "6 x 7"}).headers["Location"]
    client.post(f"{first}/answer", data={"answer": "40"})
    blocked = client.post(f"{set_url}/problem", data={"problem": "1 + 1"})
    assert blocked.status_code == 400
    assert "Finish the current problem" in blocked.get_data(as_text=True)


def test_us04_no_eleventh_problem(client):
    set_url, _ = play_full_set(client)
    extra = client.post(f"{set_url}/problem", data={"problem": "1 + 1"})
    assert extra.status_code == 400 and "finished" in extra.get_data(as_text=True)


def test_us04_unknown_set_returns_404(client):
    assert client.get("/set/999").status_code == 404


# ---- change impact: did the extension weaken what already worked? ----------

def test_change_impact_standalone_problem_path_still_works_without_a_set(client, store):
    pid = start(client)
    page = answer(client, pid, "40").get_data(as_text=True)
    assert "WRONG" in page and "1 try left" in page and "42" not in page
    done = answer(client, pid, "42").get_data(as_text=True)
    assert "RIGHT" in done and "Try another problem" in done
    assert store.get(pid)["set_id"] is None


def test_change_impact_reload_does_not_burn_the_second_try_inside_a_set(client, store):
    set_url = start_set(client)
    problem_url = client.post(f"{set_url}/problem", data={"problem": "6 x 7"}).headers["Location"]
    first = client.post(f"{problem_url}/answer", data={"answer": "40"})
    reloaded = client.get(first.headers["Location"])          # what F5 repeats
    pid = int(problem_url.rsplit("/", 1)[1])
    assert len(store.get(pid)["attempts"]) == 1
    assert "1 try left" in reloaded.get_data(as_text=True)


def test_change_impact_reveal_rule_still_holds_inside_a_set(client):
    set_url = start_set(client)
    problem_url = client.post(f"{set_url}/problem", data={"problem": "6 x 7"}).headers["Location"]
    client.post(f"{problem_url}/answer", data={"answer": "40"})
    page = client.get(problem_url).get_data(as_text=True)
    assert "correct result" not in page and "42" not in page


def test_change_impact_set_and_problem_ids_do_not_collide(client):
    """Problem ids and set ids are separate id spaces (two store instances)."""
    set_url = start_set(client)                 # /set/1
    pid = start(client)                         # problem 1
    assert set_url == "/set/1" and pid == 1
    assert client.get("/problem/1").status_code == 200
    assert client.get("/set/1").status_code == 200
