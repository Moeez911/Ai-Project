// The search box and the list under it (Member C)
//
// The list only has your own earlier searches that fit what you are typing. It is closed when
// the box is empty and when nothing fits. We never recommend a search.
// Enter always searches for the letters in the box. The arrow keys put an earlier search in the
// box, where you can see it.

const searchForm = document.querySelector(".search-box");
const searchInput = searchForm?.querySelector("input[name=q]");
const searchList = document.getElementById("search-list");
const clearButton = searchForm?.querySelector("[data-clear]");
const HISTORY = searchForm?.dataset.historyUrl;
const MOST_LINES = 5;

let marked = -1;       // which line is marked, -1 is none
let typedText = "";    // what the person typed, to put back after the arrow keys
let timer = null;
let request = null;    // the question to the server that is on its way
let question = 0;      // counts the questions, so an old answer never replaces a newer one

// ---------- Your earlier searches ----------
// Logged in: the server knows them (History). Not logged in: they stay in this browser only.

function localSearches() {
  try {
    return JSON.parse(localStorage.getItem("recent") || "[]");
  } catch {
    return [];
  }
}

// A result page says what was searched in data-remember.
const searched = document.querySelector("[data-remember]")?.dataset.remember;
if (searched && !HISTORY) {
  const others = localSearches().filter((text) => text.toLowerCase() !== searched.toLowerCase());
  localStorage.setItem("recent", JSON.stringify([searched, ...others].slice(0, 50)));
}

// The same rule as earlier_searches() on the server: a word starts with the letters.
function fitsLocally(text) {
  const letters = typedText.toLowerCase().replace(/\s+/g, " ");
  return text.toLowerCase().startsWith(letters) || text.toLowerCase().includes(` ${letters}`);
}

// ---------- The lines of the list ----------

const searchAddress = (text) => `${searchForm.action.split("?")[0]}?q=${encodeURIComponent(text)}`;

// Every line is a real link, so a middle click and "open in a new tab" work too.
function makeLine(text, number) {
  const line = document.createElement("li");
  const link = document.createElement("a");
  const label = document.createElement("span");
  const hint = document.createElement("small");
  line.id = `earlier-${number}`;
  line.role = "option";
  line.setAttribute("aria-selected", "false");
  line.dataset.query = text;
  link.href = searchAddress(text);
  link.tabIndex = -1; // only the marked line can be reached with Tab
  label.dir = "auto"; // Urdu goes from right to left
  label.textContent = text; // textContent, so what you type can never run as code
  hint.textContent = "You searched this";
  link.append(label, hint);
  line.append(link);
  line.addEventListener("pointermove", () => mark(number));
  return line;
}

function show(searches) {
  searchList.replaceChildren(...searches.slice(0, MOST_LINES).map(makeLine));
  marked = -1;
  searchInput.removeAttribute("aria-activedescendant");
  open(searches.length > 0);
}

function open(yes) {
  searchList.hidden = !yes;
  searchInput.setAttribute("aria-expanded", yes);
  searchForm.classList.toggle("open", yes);
}

function close() {
  clearTimeout(timer);
  request?.abort();
  question += 1; // an answer that is still on its way must not open the list again
  open(false);
}

function mark(number) {
  const lines = [...searchList.children];
  marked = number;
  lines.forEach((line, i) => {
    line.setAttribute("aria-selected", i === marked);
    line.firstChild.tabIndex = i === marked ? 0 : -1;
  });
  // Tells screen readers which line is marked, while the cursor stays in the box.
  if (lines[marked]) searchInput.setAttribute("aria-activedescendant", lines[marked].id);
  else searchInput.removeAttribute("aria-activedescendant");
}

function move(step) {
  const lines = searchList.children;
  // One extra place, -1, is the box itself with the letters you typed.
  const places = lines.length + 1;
  mark(((marked + 1 + step + places) % places) - 1);
  searchInput.value = lines[marked]?.dataset.query || typedText;
  lines[marked]?.scrollIntoView({ block: "nearest" });
}

// ---------- Finding them ----------

function update() {
  typedText = searchInput.value.trim();
  clearButton.hidden = !searchInput.value;
  clearTimeout(timer);
  request?.abort(); // the answer for the old letters is not needed any more
  question += 1;
  if (!typedText) return show([]);
  if (!HISTORY) return show(localSearches().filter(fitsLocally));
  const mine = question;
  // Wait until the fingers rest for a moment, so we don't ask for every letter.
  timer = setTimeout(async () => {
    request = new AbortController();
    try {
      const response = await fetch(`${HISTORY}?q=${encodeURIComponent(typedText)}`, { signal: request.signal });
      if (!response.ok) throw new Error(response.status);
      const { queries } = await response.json();
      if (mine === question) show(queries.map((item) => item.query));
    } catch {
      // Stopped by new letters, or no connection. A normal search still works.
      if (mine === question) show([]);
    }
  }, 120);
}

// ---------- Keys and clicks ----------

if (searchForm) {
  searchInput.addEventListener("input", update);

  searchInput.addEventListener("keydown", (event) => {
    if (event.isComposing) return; // still writing a letter, for example in Chinese
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      if (searchList.hidden) {
        if (searchList.children.length) open(true);
        else update();
      } else move(event.key === "ArrowDown" ? 1 : -1);
    } else if (event.key === "Escape" && !searchList.hidden) {
      event.preventDefault();
      searchInput.value = typedText;
      close();
    }
    // Enter is not here on purpose: the browser sends the form with what is in the box.
  });

  clearButton.hidden = !searchInput.value;
  clearButton.addEventListener("click", () => {
    searchInput.value = "";
    update();
    searchInput.focus();
  });

  searchForm.addEventListener("submit", close);
  document.addEventListener("pointerdown", (event) => {
    if (!searchForm.contains(event.target)) close();
  });
  searchForm.addEventListener("focusout", (event) => {
    if (event.relatedTarget && !searchForm.contains(event.relatedTarget)) close();
  });
  searchList.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    close();
    searchInput.focus();
  });
  // Coming back with the Back button: the list must not be open still.
  addEventListener("pageshow", (event) => event.persisted && close());

  typedText = searchInput.value.trim();
  // Somebody may have typed before this file was loaded.
  if (document.activeElement === searchInput && searchInput.value !== searchInput.defaultValue) update();
}

// Ctrl+K or / jumps to the search box.
document.addEventListener("keydown", (event) => {
  if (!searchForm || document.querySelector("dialog[open]")) return;
  const ctrlK = (event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k";
  const slash = event.key === "/" && !event.ctrlKey && !event.metaKey && !document.activeElement.matches("input, textarea, select");
  if (!ctrlK && !slash) return;
  event.preventDefault();
  searchInput.focus();
  searchInput.select();
});
