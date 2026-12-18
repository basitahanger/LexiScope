"""Automated tests. The real dictionary API is never contacted."""

import pytest
import requests

import app as app_module
from services import dictionary_api
from services.dictionary_api import (
    DictionaryConnectionError,
    DictionaryServiceError,
    DictionaryTimeoutError,
    WordNotFoundError,
)

# A trimmed copy of the real v2 response shape (see README, "API information").
SAMPLE_V2 = [
    {
        "word": "serendipity",
        "phonetic": "/\u02ccs\u025b\u0279.\u0259n\u02c8d\u026ap.\u026a.ti/",
        "phonetics": [
            {"text": "/x/", "audio": "https://upload.wikimedia.org/wikipedia/commons/transcoded/5/5f/En-uk-serendipity.ogg/En-uk-serendipity.ogg.mp3"},
            {"text": "[y]", "audio": ""},
        ],
        "meanings": [
            {
                "partOfSpeech": "noun",
                "definitions": [
                    {"definition": "A fortunate discovery by accident.", "synonyms": ["luck"], "antonyms": [], "example": "A happy serendipity.\nSecond line."},
                    {"definition": "Events developing by chance.", "synonyms": [], "antonyms": []},
                ],
                "synonyms": [],
                "antonyms": [],
            }
        ],
        "license": {"name": "CC BY-SA 4.0", "url": "https://creativecommons.org/licenses/by-sa/4.0"},
        "sourceUrls": ["https://en.wiktionary.org/wiki/serendipity"],
    }
]

FULL_ENTRY = {
    "word": "serendipity",
    "phonetic": "/ser/",
    "audio": [{"url": "https://example.com/a.mp3", "label": "UK"}],
    "meanings": [
        {
            "part_of_speech": "noun",
            "definitions": [{"text": "A fortunate accident.", "examples": ["What serendipity!"]}],
            "synonyms": ["luck"],
            "antonyms": [],
        }
    ],
    "etymology": ["Coined by Horace Walpole in 1754."],
    "license_name": "CC BY-SA 4.0",
    "license_url": "https://creativecommons.org/licenses/by-sa/4.0",
    "source_urls": ["https://en.wiktionary.org/wiki/serendipity"],
}

MINIMAL_ENTRY = {
    "word": "plain",
    "phonetic": "",
    "audio": [],
    "meanings": [
        {
            "part_of_speech": "adjective",
            "definitions": [{"text": "Simple.", "examples": []}],
            "synonyms": [],
            "antonyms": [],
        }
    ],
    "etymology": [],
    "license_name": "",
    "license_url": "",
    "source_urls": [],
}


@pytest.fixture
def client():
    app_module.app.config["TESTING"] = True
    return app_module.app.test_client()


class FakeResponse:
    """Stands in for requests.Response."""

    def __init__(self, status_code=200, json_data=None):
        self.status_code = status_code
        self._json_data = json_data

    def json(self):
        if self._json_data is None:
            raise ValueError("not JSON")
        return self._json_data


def patch_lookup(monkeypatch, result=None, error=None):
    def fake_get_word_entry(word):
        if error:
            raise error
        return result

    monkeypatch.setattr(app_module, "get_word_entry", fake_get_word_entry)


# ---------------------------------------------------------------- routes
def test_homepage_loads(client):
    response = client.get("/")
    assert response.status_code == 200
    assert b"LexiScope" in response.data
    assert b'name="q"' in response.data
    assert b"Recent searches" in response.data


def test_search_redirects_to_word_page(client):
    response = client.get("/search?q=hello")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/word/hello")


def test_search_trims_whitespace(client):
    response = client.get("/search?q=%20%20hello%20%20")
    assert response.headers["Location"].endswith("/word/hello")


@pytest.mark.parametrize("query", ["/search", "/search?q=", "/search?q=%20%20%20"])
def test_empty_search_shows_message(client, query):
    response = client.get(query)
    assert response.status_code == 400
    assert b"Enter a word to search" in response.data


def test_valid_word_shows_all_sections(client, monkeypatch):
    patch_lookup(monkeypatch, result=FULL_ENTRY)
    html = client.get("/word/serendipity").get_data(as_text=True)
    assert "A fortunate accident." in html
    assert "What serendipity!" in html
    assert "/ser/" in html
    assert "<audio" in html
    assert "Synonyms" in html
    assert "Word origin" in html
    assert "Horace Walpole" in html


def test_empty_sections_are_not_rendered(client, monkeypatch):
    patch_lookup(monkeypatch, result=MINIMAL_ENTRY)
    html = client.get("/word/plain").get_data(as_text=True)
    assert "Simple." in html
    for hidden_section in ("Synonyms", "Antonyms", "Word origin", "<audio"):
        assert hidden_section not in html


def test_missing_word_returns_404_message(client, monkeypatch):
    patch_lookup(monkeypatch, error=WordNotFoundError())
    response = client.get("/word/zzzzqx")
    assert response.status_code == 404
    html = response.get_data(as_text=True)
    assert "No entry found" in html
    assert "zzzzqx" in html


@pytest.mark.parametrize(
    "error, status, text",
    [
        (DictionaryTimeoutError(), 504, "timed out"),
        (DictionaryConnectionError(), 503, "internet connection"),
        (DictionaryServiceError(), 502, "temporary"),
    ],
)
def test_api_failures_show_friendly_pages(client, monkeypatch, error, status, text):
    patch_lookup(monkeypatch, error=error)
    response = client.get("/word/hello")
    assert response.status_code == status
    assert text in response.get_data(as_text=True)


def test_unexpected_error_hides_internal_details(client, monkeypatch):
    patch_lookup(monkeypatch, error=RuntimeError("secret internal detail"))
    response = client.get("/word/hello")
    html = response.get_data(as_text=True)
    assert response.status_code == 500
    assert "secret internal detail" not in html
    assert "Traceback" not in html
    assert "Something went wrong" in html


def test_unknown_url_gets_friendly_404(client):
    response = client.get("/no-such-page")
    assert response.status_code == 404
    assert "Page not found" in response.get_data(as_text=True)


# ------------------------------------------------------ service (mock HTTP)
def test_service_parses_sample_response(monkeypatch):
    def fake_get(url, **kwargs):
        if "/v2/" in url:
            return FakeResponse(200, SAMPLE_V2)
        return FakeResponse(404)  # no etymology available

    monkeypatch.setattr(dictionary_api.requests, "get", fake_get)
    entry = dictionary_api.get_word_entry("  Serendipity ")

    assert entry["word"] == "serendipity"
    assert len(entry["audio"]) == 1            # the empty "" audio was dropped
    assert entry["audio"][0]["label"] == "UK"
    noun = entry["meanings"][0]
    assert len(noun["definitions"]) == 2
    assert noun["definitions"][0]["examples"] == ["A happy serendipity.", "Second line."]
    assert noun["synonyms"] == ["luck"]        # taken from the definition level
    assert entry["etymology"] == []


def test_service_reads_etymology_from_v3(monkeypatch):
    def fake_get(url, **kwargs):
        if "/v2/" in url:
            return FakeResponse(200, SAMPLE_V2)
        return FakeResponse(200, {"entries": [{"etymology": "From Serendip."}, {}]})

    monkeypatch.setattr(dictionary_api.requests, "get", fake_get)
    assert dictionary_api.get_word_entry("serendipity")["etymology"] == ["From Serendip."]


def test_service_encodes_special_characters(monkeypatch):
    seen_urls = []

    def fake_get(url, **kwargs):
        seen_urls.append(url)
        return FakeResponse(200, SAMPLE_V2) if "/v2/" in url else FakeResponse(404)

    monkeypatch.setattr(dictionary_api.requests, "get", fake_get)
    dictionary_api.get_word_entry("ice cream\u2019s/x")
    assert seen_urls[0].endswith("/v2/entries/en/ice%20cream%27s%2Fx")


@pytest.mark.parametrize(
    "raised, expected",
    [
        (requests.Timeout(), DictionaryTimeoutError),
        (requests.ConnectTimeout(), DictionaryTimeoutError),
        (requests.ConnectionError(), DictionaryConnectionError),
        (requests.RequestException(), DictionaryServiceError),
    ],
)
def test_service_maps_request_exceptions(monkeypatch, raised, expected):
    def fake_get(url, **kwargs):
        raise raised

    monkeypatch.setattr(dictionary_api.requests, "get", fake_get)
    with pytest.raises(expected):
        dictionary_api.get_word_entry("hello")


@pytest.mark.parametrize(
    "response, expected",
    [
        (FakeResponse(404), WordNotFoundError),
        (FakeResponse(500), DictionaryServiceError),
        (FakeResponse(200, None), DictionaryServiceError),      # invalid JSON
        (FakeResponse(200, {"unexpected": "shape"}), DictionaryServiceError),
        (FakeResponse(200, []), DictionaryServiceError),
        (FakeResponse(200, [{"word": "x", "meanings": []}]), WordNotFoundError),
    ],
)
def test_service_handles_bad_responses(monkeypatch, response, expected):
    monkeypatch.setattr(dictionary_api.requests, "get", lambda url, **kwargs: response)
    with pytest.raises(expected):
        dictionary_api.get_word_entry("hello")


def test_service_tolerates_missing_optional_fields(monkeypatch):
    sparse = [{"word": "bare", "meanings": [{"definitions": [{"definition": "Naked."}]}]}]
    monkeypatch.setattr(
        dictionary_api.requests,
        "get",
        lambda url, **kwargs: FakeResponse(200, sparse) if "/v2/" in url else FakeResponse(404),
    )
    entry = dictionary_api.get_word_entry("bare")
    assert entry["phonetic"] == ""
    assert entry["audio"] == []
    assert entry["meanings"][0]["part_of_speech"] == "other"
    assert entry["meanings"][0]["definitions"][0]["examples"] == []
    assert entry["source_urls"] == []
