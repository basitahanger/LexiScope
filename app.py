"""LexiScope: a small Flask dictionary site built on the Open Dictionary API."""

from flask import Flask, redirect, render_template, request, url_for
from werkzeug.exceptions import HTTPException

from config import Config
from services.dictionary_api import (
    DictionaryError,
    InvalidWordError,
    clean_word,
    get_word_entry,
)

app = Flask(__name__)
app.config.from_object(Config)


def render_home(status: int = 200, searched_word: str = "", error: DictionaryError | None = None):
    """Render the homepage, optionally with a friendly error message."""
    context = {
        "example_words": Config.EXAMPLE_WORDS,
        "searched_word": searched_word,
        "error_title": error.title if error else "",
        "error_message": error.user_message.format(word=searched_word) if error else "",
        "error_hint": error.hint if error else "",
    }
    return render_template("index.html", **context), status


@app.route("/")
def index():
    return render_home()


@app.route("/search")
def search():
    """Handle the search form: validate, then redirect to the word's own URL."""
    raw_word = request.args.get("q", "")
    try:
        word = clean_word(raw_word)
    except InvalidWordError as error:
        return render_home(status=error.status_code, error=error)
    return redirect(url_for("word_page", word=word))


@app.route("/word/<path:word>")
def word_page(word: str):
    """Look a word up and show the result page."""
    try:
        entry = get_word_entry(word)
    except DictionaryError as error:
        return render_home(status=error.status_code, searched_word=word, error=error)
    except Exception:  # last line of defence: log it, show a calm message
        app.logger.exception("Unexpected error while looking up %r", word)
        return render_home(status=500, searched_word=word, error=DictionaryError())
    return render_template("result.html", entry=entry)


@app.errorhandler(HTTPException)
def handle_http_error(error: HTTPException):
    """Friendly pages for things like unknown URLs (404) or bad methods (405)."""
    friendly = DictionaryError()
    friendly.title = "Page not found" if error.code == 404 else "Request not allowed"
    friendly.user_message = (
        "That page does not exist." if error.code == 404 else "That request is not supported."
    )
    friendly.hint = "Head back and search for a word."
    return render_home(status=error.code or 500, error=friendly)


@app.errorhandler(Exception)
def handle_unexpected_error(error: Exception):
    app.logger.exception("Unhandled application error")
    return render_home(status=500, error=DictionaryError())


if __name__ == "__main__":
    app.run(host=Config.HOST, port=Config.PORT, debug=Config.DEBUG)
