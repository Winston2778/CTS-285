"""Flask interface layer for the DataMan slice (US-01, US-02, US-04).

Routes only translate HTTP <-> dataman.logic. No right/wrong or tries rule lives
here, and no arithmetic. The store is created once and handed to the logic.

Run:   flask --app app run          (Codespaces: add --debug if you want reload)
"""
from flask import Flask, redirect, render_template, request, url_for

from dataman import logic
from dataman.store import InMemoryStore


def create_app(store=None, set_store=None):
    app = Flask(__name__)
    app.config["STORE"] = store if store is not None else InMemoryStore()
    # Sets are a different kind of record, so they get their own store instance
    # (same class, same four methods) and their own id space.
    app.config["SET_STORE"] = set_store if set_store is not None else InMemoryStore()

    @app.get("/")
    def home():
        return render_template("start.html", error=None, text="")

    @app.post("/problem")
    def start():
        text = request.form.get("problem", "")
        try:
            started = logic.start_problem(app.config["STORE"], text)
        except logic.RuleError as err:
            return render_template("start.html", error=str(err), text=text), 400
        return redirect(url_for("show", problem_id=started["problem_id"]), 303)

    @app.get("/problem/<int:problem_id>")
    def show(problem_id):
        return render_problem(problem_id)

    @app.post("/problem/<int:problem_id>/answer")
    def answer(problem_id):
        try:
            logic.submit_answer(
                app.config["STORE"], problem_id, request.form.get("answer", ""))
        except logic.RuleError as err:
            return render_problem(problem_id, error=str(err)), 400
        # Post/Redirect/Get: a reload re-requests this GET, not the answer.
        return redirect(url_for("show", problem_id=problem_id), 303)

    # ---- US-04: a set of 10 problems and its score -----------------------
    @app.post("/set")
    def start_set():
        started = logic.start_set(app.config["SET_STORE"])
        return redirect(url_for("show_set", set_id=started["set_id"]), 303)

    @app.get("/set/<int:set_id>")
    def show_set(set_id):
        return render_set(set_id)

    @app.post("/set/<int:set_id>/problem")
    def add_set_problem(set_id):
        text = request.form.get("problem", "")
        try:
            started = logic.start_set_problem(
                app.config["STORE"], app.config["SET_STORE"], set_id, text)
        except logic.RuleError as err:
            return render_set(set_id, error=str(err), text=text), 400
        return redirect(url_for("show", problem_id=started["problem_id"]), 303)

    def render_set(set_id, error=None, text=""):
        try:
            progress = logic.set_progress(
                app.config["STORE"], app.config["SET_STORE"], set_id)
        except logic.RuleError as err:
            return render_template("start.html", error=str(err), text=""), 404
        return render_template("set.html", progress=progress, error=error, text=text)

    def render_problem(problem_id, error=None):
        try:
            status = logic.problem_status(app.config["STORE"], problem_id)
        except logic.RuleError as err:
            return render_template("start.html", error=str(err), text=""), 404
        return render_template("problem.html", status=status, error=error)

    return app


app = create_app()
