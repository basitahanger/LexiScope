"""Application settings, kept in one place so nothing is hard-coded elsewhere."""

import os


class Config:
    # Open Dictionary API (no API key needed). Docs: https://opendictionary.dev/docs/
    API_BASE_URL = os.environ.get(
        "DICTIONARY_API_BASE_URL", "https://api.opendictionary.dev/api"
    )

    # Seconds to wait for the API before giving up.
    REQUEST_TIMEOUT = float(os.environ.get("REQUEST_TIMEOUT", "8"))

    # The API asks clients to identify themselves with a descriptive User-Agent.
    USER_AGENT = "LexiScope/1.0 (educational Flask project)"

    # Longest search term we accept (words and short phrases only).
    MAX_WORD_LENGTH = 60

    # The v2 endpoint has no etymology, so we make one optional extra request
    # to the v3 endpoint. If it fails, the page simply has no origin section.
    FETCH_ETYMOLOGY = os.environ.get("FETCH_ETYMOLOGY", "1") == "1"

    # Words shown as "try one of these" on the homepage.
    EXAMPLE_WORDS = ["serendipity", "ephemeral", "petrichor", "sonder", "ubiquitous"]

    # Keep Flask's debugger OFF by default: it shows tracebacks in the browser.
    # Turn it on locally with:  $env:FLASK_DEBUG = "1"
    DEBUG = os.environ.get("FLASK_DEBUG", "0") == "1"

    HOST = os.environ.get("HOST", "127.0.0.1")
    PORT = int(os.environ.get("PORT", "5000"))
