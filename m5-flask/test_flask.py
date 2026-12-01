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
