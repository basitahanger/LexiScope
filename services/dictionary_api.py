"""Talks to the Open Dictionary API and turns its JSON into a clean dict.

app.py never sees raw API data. It calls get_word_entry() and receives either
a predictable dictionary or one of the DictionaryError exceptions below.
"""

import re
from typing import Any
from urllib.parse import quote

import requests

from config import Config


# ---------------------------------------------------------------------------
# Errors. Each one carries a friendly message that is safe to show visitors.
# ---------------------------------------------------------------------------
class DictionaryError(Exception):
    """Base class for every problem we expect while looking up a word."""

    status_code = 500
    title = "Something went wrong"
    user_message = "An unexpected problem stopped the lookup."
    hint = "Please try again in a moment."


class InvalidWordError(DictionaryError):
    status_code = 400
    title = "Enter a word to search"
    user_message = "The search box was empty or the term was not usable."
    hint = "Type a word or a short phrase, such as \"serendipity\"."


class WordNotFoundError(DictionaryError):
    status_code = 404
    title = "No entry found"
    user_message = "The dictionary has no entry for \u201c{word}\u201d."
    hint = "Check the spelling, or try the base form of the word."


class DictionaryServiceError(DictionaryError):
    status_code = 502
    title = "Dictionary service problem"
    user_message = "The dictionary service sent back something we could not use."
    hint = "This is usually temporary. Please try again shortly."


class DictionaryTimeoutError(DictionaryError):
    status_code = 504
    title = "The lookup timed out"
    user_message = "The dictionary service took too long to respond."
    hint = "Please try again in a moment."


class DictionaryConnectionError(DictionaryError):
    status_code = 503
    title = "Can't reach the dictionary"
    user_message = "We could not connect to the dictionary service."
    hint = "Check your internet connection and try again."


# ---------------------------------------------------------------------------
# Input handling
# ---------------------------------------------------------------------------
def clean_word(raw_word: str | None) -> str:
    """Trim whitespace, normalise apostrophes and validate the search term."""
    word = (raw_word or "").replace("\u2019", "'")  # the API needs a straight '
    word = re.sub(r"\s+", " ", word).strip()

    if not word:
        raise InvalidWordError()
    if len(word) > Config.MAX_WORD_LENGTH or not word.isprintable():
        raise InvalidWordError()
    return word


def build_url(word: str, version: str = "v2") -> str:
    """Build the endpoint URL. quote() makes spaces and symbols URL-safe."""
    return f"{Config.API_BASE_URL}/{version}/entries/en/{quote(word, safe='')}"


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------
def _request_json(url: str) -> Any:
    """GET a URL and return decoded JSON, or raise a DictionaryError."""
    try:
        response = requests.get(
            url,
            timeout=Config.REQUEST_TIMEOUT,
            headers={"User-Agent": Config.USER_AGENT, "Accept": "application/json"},
        )
    except requests.Timeout:  # must come before ConnectionError (ConnectTimeout is both)
        raise DictionaryTimeoutError() from None
    except requests.ConnectionError:
        raise DictionaryConnectionError() from None
    except requests.RequestException:
        raise DictionaryServiceError() from None

    # The API's 404 body is HTML, so check the status before reading the body.
    if response.status_code == 404:
        raise WordNotFoundError()
    if response.status_code != 200:
        raise DictionaryServiceError()

    try:
        return response.json()
    except ValueError:
        raise DictionaryServiceError() from None


# ---------------------------------------------------------------------------
# Parsing helpers: every one of them tolerates missing or odd data.
# ---------------------------------------------------------------------------
def _text(value: Any) -> str:
    """Return a stripped string, or '' if the value is not a string."""
    return value.strip() if isinstance(value, str) else ""


def _unique_strings(values: Any, limit: int = 15) -> list[str]:
    """Clean a list of strings, drop blanks and duplicates, keep the order."""
    if not isinstance(values, list):
        return []
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        text = _text(value)
        if text and text.lower() not in seen:
            seen.add(text.lower())
            result.append(text)
    return result[:limit]


def _safe_url(value: Any) -> str:
    """Only allow http(s) links, so odd values never become unsafe hrefs."""
    url = _text(value)
    return url if url.startswith(("http://", "https://")) else ""


def _shorten(text: str, max_length: int = 280) -> str:
    """Trim very long quotations at a word boundary."""
    if len(text) <= max_length:
        return text
    return text[:max_length].rsplit(" ", 1)[0].rstrip(",;:") + "\u2026"


def _split_examples(value: Any, max_examples: int = 2) -> list[str]:
    """The API packs examples into one string separated by newlines."""
    text = _text(value)
    lines = [_shorten(line.strip()) for line in text.splitlines() if line.strip()]
    return lines[:max_examples]


_ACCENT_LABELS = {"uk": "UK", "us": "US", "au": "Australian", "ca": "Canadian"}


def _audio_label(url: str) -> str:
    """Guess the accent from a Wikimedia file name like En-uk-word.ogg.mp3."""
    match = re.search(r"/En-([a-z]+)-", url, re.IGNORECASE)
    if match:
        return _ACCENT_LABELS.get(match.group(1).lower(), "Pronunciation")
    return "Pronunciation"


def _parse_phonetics(entries: list[dict]) -> tuple[str, list[dict[str, str]]]:
    """Return (phonetic text, list of playable audio files)."""
    phonetic = ""
    audio_files: list[dict[str, str]] = []
    seen_urls: set[str] = set()

    for entry in entries:
        phonetic = phonetic or _text(entry.get("phonetic"))
        phonetics = entry.get("phonetics")
        for item in phonetics if isinstance(phonetics, list) else []:
            if not isinstance(item, dict):
                continue
            phonetic = phonetic or _text(item.get("text"))
            url = _safe_url(item.get("audio"))  # audio is often "" in the API
            if url and url not in seen_urls:
                seen_urls.add(url)
                audio_files.append({"url": url, "label": _audio_label(url)})

    return phonetic, audio_files[:3]


def _parse_meanings(entries: list[dict]) -> list[dict[str, Any]]:
    """Group definitions by part of speech across all entries."""
    grouped: dict[str, dict[str, Any]] = {}

    for entry in entries:
        meanings = entry.get("meanings")
        for meaning in meanings if isinstance(meanings, list) else []:
            if not isinstance(meaning, dict):
                continue

            part_of_speech = _text(meaning.get("partOfSpeech")).lower() or "other"
            group = grouped.setdefault(
                part_of_speech,
                {
                    "part_of_speech": part_of_speech,
                    "definitions": [],
                    "synonyms": [],
                    "antonyms": [],
                },
            )

            synonyms = _unique_strings(meaning.get("synonyms"))
            antonyms = _unique_strings(meaning.get("antonyms"))

            definitions = meaning.get("definitions")
            for item in definitions if isinstance(definitions, list) else []:
                if not isinstance(item, dict):
                    continue
                definition_text = _text(item.get("definition"))
                if not definition_text:
                    continue
                group["definitions"].append(
                    {
                        "text": definition_text,
                        "examples": _split_examples(item.get("example")),
                    }
                )
                # Synonyms can be attached to a single definition too.
                synonyms += _unique_strings(item.get("synonyms"))
                antonyms += _unique_strings(item.get("antonyms"))

            group["synonyms"] = _unique_strings(group["synonyms"] + synonyms)
            group["antonyms"] = _unique_strings(group["antonyms"] + antonyms)

    # Drop any part of speech that ended up with no definitions.
    return [group for group in grouped.values() if group["definitions"]]


def parse_entries(data: Any, requested_word: str) -> dict[str, Any]:
    """Turn the v2 JSON list into the dictionary our templates use."""
    if not isinstance(data, list):
        raise DictionaryServiceError()
    entries = [entry for entry in data if isinstance(entry, dict)]
    if not entries:
        raise DictionaryServiceError()

    meanings = _parse_meanings(entries)
    if not meanings:
        # An entry with no usable definitions is as good as not found.
        raise WordNotFoundError()

    phonetic, audio_files = _parse_phonetics(entries)
    license_info = entries[0].get("license")
    license_info = license_info if isinstance(license_info, dict) else {}
    source_urls = entries[0].get("sourceUrls")

    return {
        "word": _text(entries[0].get("word")) or requested_word,
        "phonetic": phonetic,
        "audio": audio_files,
        "meanings": meanings,
        "etymology": [],
        "license_name": _text(license_info.get("name")),
        "license_url": _safe_url(license_info.get("url")),
        "source_urls": [
            url
            for url in (_safe_url(u) for u in (source_urls if isinstance(source_urls, list) else []))
            if url
        ],
    }


def fetch_etymology(word: str) -> list[str]:
    """Best-effort word origin from the v3 endpoint. Never raises."""
    if not Config.FETCH_ETYMOLOGY:
        return []
    try:
        data = _request_json(build_url(word, version="v3"))
    except DictionaryError:
        return []

    entries = data.get("entries") if isinstance(data, dict) else None
    if not isinstance(entries, list):
        return []
    texts = [e.get("etymology") for e in entries if isinstance(e, dict)]
    return _unique_strings(texts, limit=3)


# ---------------------------------------------------------------------------
# Public function used by app.py
# ---------------------------------------------------------------------------
def get_word_entry(raw_word: str | None) -> dict[str, Any]:
    """Look a word up and return clean data, or raise a DictionaryError."""
    word = clean_word(raw_word)
    data = _request_json(build_url(word))
    entry = parse_entries(data, word)
    entry["etymology"] = fetch_etymology(word)
    return entry
