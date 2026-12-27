// The Ctrl+K command palette (Member C)
// On the home page it is always open, as a part of the page. On other pages it is a <dialog>.

const palette = document.getElementById("palette");
const isWindow = palette.matches("dialog");
const paletteForm = palette.querySelector("form");
const paletteInput = palette.querySelector("input");
const paletteList = document.getElementById("palette-list");
let recent = [];      // the last searches, newest first
let suggestions = []; // what the server found for the letters typed so far
let chosen = 0;       // which line is marked now

function openPalette() {
  if (!isWindow) {
    paletteInput.focus();
    paletteInput.select();
    return;
  }
  paletteInput.value = "";
  suggestions = [];
  showCommands();
  palette.showModal();
  loadRecent();
}

// ---------- Recent searches ----------
// Logged in: the server knows them (History). Not logged in: they stay in this browser only.

const HISTORY = palette.dataset.historyUrl;

function localRecent() {
  return JSON.parse(localStorage.getItem("recent") || "[]");
}

async function loadRecent() {
  if (!HISTORY) {
    recent = localRecent();
  } else {
    const response = await fetch(HISTORY);
    if (!response.ok) return;
    const { queries } = await response.json();
    recent = [...new Set(queries.map((item) => item.query))]; // a Set removes doubles
  }
  showCommands();
}

// A result page says what was searched in data-remember.
const searched = document.querySelector("[data-remember]")?.dataset.remember;
if (searched && !HISTORY) {
  const others = localRecent().filter((text) => text !== searched);
  localStorage.setItem("recent", JSON.stringify([searched, ...others].slice(0, 20)));
}

function clearRecent() {
  localStorage.removeItem("recent");
  recent = [];
  showCommands();
  paletteInput.focus();
}

// ---------- Live results ----------

let timer = null;
let request = null;

function askServer() {
  clearTimeout(timer);
  request?.abort(); // the answer for the old letters is not needed any more
  const typed = paletteInput.value.trim();
  if (typed.length < 2) return;
  // Wait until the fingers rest for a moment, so we don't ask for every letter.
  timer = setTimeout(async () => {
    request = new AbortController();
    try {
      const response = await fetch(`${palette.dataset.suggestUrl}?q=${encodeURIComponent(typed)}`, { signal: request.signal });
      if (!response.ok) return;
      suggestions = (await response.json()).suggestions;
      showCommands();
    } catch {
      // Stopped by new letters, or no connection. A normal search still works.
    }
  }, 150);
}

// ---------- The lines ----------

function searchFor(text) {
  location.href = `${paletteForm.action}?q=${encodeURIComponent(text)}`;
}

// Every command is a label, a small hint and what to do when it is picked.
function searchCommand(text, hint) {
  return { label: text, hint, run: () => searchFor(text) };
}

const HINTS = { page: "Page", image: "Image", instant: "Answer" };

function suggestionCommand({ kind, title, url, image, host }) {
  return {
    label: title,
    hint: kind === "site" ? `Open ${host}` : HINTS[kind],
    image: kind === "image" ? image : null,
    run: () => (url ? location.assign(url) : searchFor(paletteInput.value.trim())),
  };
}

function findCommands(typed) {
  // The menu already has our pages and buttons, so read them from there.
  const menu = [...document.querySelectorAll("[data-command]")]
    // Without letters, leave out the page we are on and rows like "Log in". Type their name to see them.
    .filter((item) => typed || !item.matches("[data-typed-only], [aria-current]"))
    .map((item) => ({ label: item.textContent.trim(), hint: "Menu", run: () => item.click() }));

  if (!typed) {
    const lines = recent.slice(0, 4).map((text) => searchCommand(text, "Recent"));
    // People who are logged in clear their searches on the History page, where they see all of them.
    if (recent.length && !HISTORY) lines.push({ label: "Clear recent searches", hint: "Clear", stay: true, run: clearRecent });
    return isWindow ? [...lines, ...menu] : lines; // the home page stays empty until you type
  }

  const has = (label) => label.toLowerCase().includes(typed.toLowerCase());
  const found = suggestions.map(suggestionCommand);
  // A famous website goes first, so "you" and Enter opens YouTube. Shift+Enter always searches.
  const best = suggestions[0]?.kind === "site" ? [found.shift()] : [];
  return [
    ...best,
    searchCommand(typed, best.length ? "Search (Shift+Enter)" : "Search"),
    ...found,
    ...recent.filter((text) => has(text) && text !== typed).slice(0, 3).map((text) => searchCommand(text, "Recent")),
    ...menu.filter((command) => has(command.label)),
  ];
}

function makeLine(command, number) {
  const line = document.createElement("li");
  const label = document.createElement("span");
  const hint = document.createElement("small");
  line.id = `command-${number}`;
  line.role = "option";
  label.dir = "auto";                 // Urdu goes from right to left
  label.textContent = command.label;  // textContent, so what you type can never run as code
  hint.textContent = command.hint;
  if (command.image) {
    const picture = document.createElement("img");
    picture.src = command.image;
    picture.alt = "";
    picture.referrerPolicy = "no-referrer";
    line.append(picture);
  }
  line.append(label, hint);
  line.addEventListener("click", () => {
    if (isWindow && !command.stay) palette.close();
    command.run();
  });
  line.addEventListener("pointermove", () => mark(number));
  return line;
}

function showCommands() {
  paletteList.replaceChildren(...findCommands(paletteInput.value.trim()).map(makeLine));
  mark(0);
}

function mark(number) {
  const lines = [...paletteList.children];
  if (!lines.length) return;
  chosen = (number + lines.length) % lines.length; // after the last line comes the first
  lines.forEach((line, i) => line.setAttribute("aria-selected", i === chosen));
  // Tells screen readers which line is marked, while the cursor stays in the box.
  paletteInput.setAttribute("aria-activedescendant", lines[chosen].id);
}

function move(step) {
  mark(chosen + step);
  paletteList.children[chosen]?.scrollIntoView({ block: "nearest" });
}

// ---------- Keys and clicks ----------

paletteInput.addEventListener("input", () => {
  suggestions = []; // they belong to the old letters
  showCommands();
  askServer();
});

paletteInput.addEventListener("keydown", (event) => {
  if (event.isComposing) return; // still writing a letter, for example in Chinese
  const typed = paletteInput.value.trim();
  if (event.key === "ArrowDown") move(1);
  else if (event.key === "ArrowUp") move(-1);
  else if (event.key === "Enter" && event.shiftKey && typed) searchFor(typed);
  else if (event.key === "Enter") paletteList.children[chosen]?.click();
  else return;
  event.preventDefault();
});

// On the home page the list is there from the start.
if (!isWindow) {
  paletteInput.focus({ preventScroll: true }); // at once, so fast fingers don't lose their first letters
  showCommands();
  askServer(); // somebody may have typed before this file was loaded
  loadRecent();
}

for (const button of document.querySelectorAll("[data-open-palette]")) {
  button.addEventListener("click", openPalette);
}

document.addEventListener("keydown", (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
    event.preventDefault(); // the browser uses Ctrl+K too
    if (palette.open) palette.close();
    else openPalette();
  }
});
