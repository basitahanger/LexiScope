/* LexiScope front-end: search checks, recent searches (localStorage), audio. */
(function () {
  "use strict";

  var STORAGE_KEY = "lexiscope.recentSearches";
  var MAX_HISTORY = 10;

  /* ---------- localStorage helpers (wrapped: storage can be blocked) ---------- */
  function loadHistory() {
    try {
      var parsed = JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]");
      if (!Array.isArray(parsed)) { return []; }
      return parsed.filter(function (item) { return typeof item === "string" && item; });
    } catch (error) {
      return [];
    }
  }

  function saveHistory(words) {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(words));
    } catch (error) {
      /* Storage unavailable (private mode, quota): history is optional, so ignore. */
    }
  }

  function addToHistory(word) {
    var cleaned = word.trim();
    if (!cleaned) { return; }
    // Remove any earlier copy (case-insensitive) so there are no duplicates.
    var history = loadHistory().filter(function (item) {
      return item.toLowerCase() !== cleaned.toLowerCase();
    });
    history.unshift(cleaned);                       // newest first
    saveHistory(history.slice(0, MAX_HISTORY));     // keep the latest 10
  }

  function clearHistory() {
    try {
      localStorage.removeItem(STORAGE_KEY);
    } catch (error) { /* nothing to clear */ }
  }

  /* ---------- Homepage: render the recent searches ---------- */
  function renderHistory() {
    var container = document.querySelector("[data-history]");
    if (!container) { return; }

    var list = container.querySelector("[data-history-list]");
    var emptyNote = container.querySelector("[data-history-empty]");
    var clearButton = document.querySelector("[data-clear-history]");
    var searchUrl = container.getAttribute("data-search-url");
    var history = loadHistory();

    list.textContent = "";
    history.forEach(function (word) {
      var item = document.createElement("li");
      var link = document.createElement("a");
      link.className = "chip";
      link.href = searchUrl + "?q=" + encodeURIComponent(word);
      link.textContent = word;                      // textContent: never raw HTML
      item.appendChild(link);
      list.appendChild(item);
    });

    emptyNote.hidden = history.length > 0;
    if (clearButton) { clearButton.hidden = history.length === 0; }
  }

  function setUpClearButton() {
    var clearButton = document.querySelector("[data-clear-history]");
    if (!clearButton) { return; }
    clearButton.addEventListener("click", function () {
      clearHistory();
      renderHistory();
    });
  }

  /* ---------- Result page: remember the word that was found ---------- */
  function recordCurrentWord() {
    var entry = document.querySelector("[data-entry]");
    if (entry) { addToHistory(entry.getAttribute("data-word") || ""); }
  }

  /* ---------- Search forms: trim and block empty searches ---------- */
  function setUpSearchForms() {
    document.querySelectorAll("[data-search-form]").forEach(function (form) {
      var input = form.querySelector("input[name='q']");
      var feedback = form.parentElement.querySelector("[data-search-feedback]");

      form.addEventListener("submit", function (event) {
        input.value = input.value.trim();
        if (!input.value) {
          event.preventDefault();                   // Enter and the button both land here
          if (feedback) { feedback.hidden = false; }
          input.focus();
        }
      });

      input.addEventListener("input", function () {
        if (feedback) { feedback.hidden = true; }
      });
    });
  }

  /* ---------- Audio: show a message on failure, play one clip at a time ---------- */
  function setUpAudio() {
    var players = document.querySelectorAll("[data-audio-item] audio");

    players.forEach(function (player) {
      var message = player.parentElement.querySelector("[data-audio-error]");

      player.addEventListener("error", function () {
        player.hidden = true;
        if (message) { message.hidden = false; }
      });

      player.addEventListener("play", function () {
        players.forEach(function (other) {
          if (other !== player) { other.pause(); }
        });
      });
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    setUpSearchForms();
    setUpClearButton();
    renderHistory();
    recordCurrentWord();
    setUpAudio();
  });
})();
