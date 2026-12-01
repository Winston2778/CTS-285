"""Flask interface layer for the DataMan slice (US-01, US-02).

Routes only translate HTTP <-> dataman.logic. No right/wrong or tries rule lives
here, and no arithmetic. The store is created once and handed to the logic.

Run:   flask --app app run          (Codespaces: add --debug if you want reload)
"""
from flask import Flask, render_template, request

from dataman import logic
from dataman.store import InMemoryStore


def create_app(store=None):
    app = Flask(__name__)
    app.config["STORE"] = store if store is not None else InMemoryStore()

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
        return render_template(
            "problem.html", problem=text.strip(), problem_id=started["problem_id"],
            tries_left=started["tries_left"], result=None, error=None)

    @app.post("/problem/<int:problem_id>/answer")
    def answer(problem_id):
        try:
            result = logic.submit_answer(
                app.config["STORE"], problem_id, request.form.get("answer", ""))
        except logic.RuleError as err:
            return render_template(
                "problem.html", problem="", problem_id=problem_id,
                tries_left=None, result=None, error=str(err)), 400
        return render_template(
            "problem.html", problem="", problem_id=problem_id,
            tries_left=result["tries_left"], result=result, error=None)

    return app


app = create_app()
