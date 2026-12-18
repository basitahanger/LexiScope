# LexiScope

LexiScope is an English dictionary and vocabulary explorer built with Flask. Search for a word and get its definitions, phonetic spelling, pronunciation audio, example sentences, synonyms, antonyms and (when available) its origin. It is an educational portfolio project in the spirit of Angela Yu's *100 Days of Python*: Python, HTTP requests, JSON, APIs and basic web development.

## Features

- Word search with Enter key or button, empty-input checks and whitespace trimming
- Definitions grouped by part of speech, with example sentences
- Phonetic transcription and audio players (UK/US/Australian when available)
- Synonyms and antonyms that link to their own lookups
- Word origin (etymology) when the dictionary has it
- Recent searches stored in the browser with `localStorage` (10 max, no duplicates, clear button)
- Friendly messages for unknown words, timeouts, connection problems and bad API responses; no tracebacks are shown to visitors
- Responsive layout with custom styling on top of Bootstrap 5
- Automated tests that never touch the real API

## Technology stack

| Area | Tools |
|------|-------|
| Backend | Python 3.10+, Flask, Requests, Jinja2 |
| Frontend | HTML5, CSS3, JavaScript, Bootstrap 5, Google Fonts (Newsreader, Instrument Sans) |
| Testing | pytest |
| Data | Open Dictionary API |

## Project structure

```
LexiScope/
├── app.py                    # Flask routes and error handling
├── config.py                 # API URL, timeout and other settings
├── requirements.txt
├── README.md
├── .gitignore
├── services/
│   ├── __init__.py
│   └── dictionary_api.py     # API requests, parsing, custom exceptions
├── templates/
│   ├── base.html             # shared layout (navbar, footer, assets)
│   ├── index.html            # homepage
│   └── result.html           # dictionary results
├── static/
│   ├── css/style.css
│   └── js/script.js          # recent searches, form checks, audio
└── tests/
    ├── __init__.py
    └── test_app.py
```

## API information

LexiScope uses the free [Open Dictionary API](https://opendictionary.dev/docs/). No API key is needed.

- Definitions, phonetics and audio: `GET https://api.opendictionary.dev/api/v2/entries/en/{word}`
- Word origin: `GET https://api.opendictionary.dev/api/v3/entries/en/{word}` (one optional extra request; if it fails the page just omits the origin section)

Facts the code is written around:

- An unknown word returns HTTP 404 with an **HTML** body, so the status code is checked before parsing JSON.
- Many fields are optional, and `audio` is often an empty string.
- Examples arrive as one string with newline-separated entries.
- The limit is 100 requests per 10 seconds per IP address.

## Installation (Windows PowerShell)

```powershell
cd LexiScope

# Create and activate a virtual environment
python -m venv .venv
.venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt
```

If PowerShell blocks the activation script, run this once and try again:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

<details>
<summary>Git Bash commands</summary>

```bash
cd LexiScope
python -m venv .venv
source .venv/Scripts/activate
pip install -r requirements.txt
python app.py
```
</details>

## Run the application

```powershell
python app.py
```

Open <http://127.0.0.1:5000> in your browser.

Optional settings (PowerShell):

```powershell
$env:PORT = "5001"          # use another port
$env:FLASK_DEBUG = "1"      # development only: shows Flask's debugger in the browser
```

## Run the tests

```powershell
python -m pytest
```

## Example usage

1. Open the homepage and type `serendipity`, then press Enter.
2. Or open a word directly: `http://127.0.0.1:5000/word/ephemeral`
3. Select a synonym or antonym chip to look that word up.
4. Return to the homepage to see your recent searches.

## Error handling

| Situation | What the visitor sees |
|-----------|----------------------|
| Empty search | "Enter a word to search" (HTTP 400) |
| Word not found (API 404) | "No entry found" with spelling advice |
| Timeout | "The lookup timed out" |
| No internet / DNS failure | "Can't reach the dictionary" |
| API error or invalid JSON | "Dictionary service problem" |
| Any other exception | A generic message; details are only written to the server log |

## Future improvement ideas

- Cache lookups to respect the API's fair-use request
- Word of the day
- Translations (the API has a translations endpoint)
- Dark mode
- Favourite words and quizzes
- Deploy with a production server such as Gunicorn or Waitress

## Attribution and licensing

- Dictionary content comes from [Wiktionary](https://en.wiktionary.org), extracted by [Wiktextract](https://github.com/tatuylonen/wiktextract) and published by [kaikki.org](https://kaikki.org), under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/).
- Audio files come from Wikimedia Commons, each under its own license (shown by the API).
- The API's own code is MIT licensed. See <https://opendictionary.dev/docs/>.
- Because dictionary text is CC BY-SA 4.0, show attribution and share any copied text under the same license.
- The LexiScope source code has no license file yet. Add one (for example MIT) before publishing.
