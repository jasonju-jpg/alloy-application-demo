from dotenv import load_dotenv
from flask import Flask, render_template, request

load_dotenv()

app = Flask(__name__)


@app.route("/", methods=["GET"])
def application_form():
    return render_template("index.html")


@app.route("/evaluate", methods=["POST"])
def evaluate_application():
    applicant = {
        "first_name": request.form.get("first_name", "").strip(),
        "last_name": request.form.get("last_name", "").strip(),
        "city": request.form.get("city", "").strip(),
    }

    return render_template(
        "result.html",
        applicant=applicant,
    )


@app.route("/health", methods=["GET"])
def health_check():
    return {"status": "healthy"}, 200


if __name__ == "__main__":
    app.run(debug=True)