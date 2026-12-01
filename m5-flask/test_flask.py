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
