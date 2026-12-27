// The search box and the list of suggestions under it (Member C)
//
// Enter always searches for the letters in the box. The list never changes that by surprise:
// the arrow keys put a suggested search in the box, where you can see it. Websites and pages
// open with a click, or with Tab and Enter.

const searchForm = document.querySelector(".search-box");
const searchInput = searchForm?.querySelector("input[name=q]");
const searchList = document.getElementById("search-list");
const clearButton = searchForm?.querySelector("[data-clear]");
const HISTORY = searchForm?.dataset.historyUrl;

let recent = null;     // the last searches, newest first. null = not loaded yet
let marked = -1;       // which line is marked, -1 is none
let typedText = "";    // what the person typed, to put back after the arrow keys
let timer = null;
let request = null;    // the question to the server that is on its way
let question = 0;      // counts the questions, so an old answer never replaces a newer one

// ---------- Recent searches ----------
// Logged in: the server knows them (History). Not logged in: they stay in this browser only.

function localRecent() {
  try {
    return JSON.parse(localStorage.getItem("recent") || "[]");
  } catch {
    return [];
  }
}

async function loadRecent() {
  if (recent) return;
  recent = HISTORY ? [] : localRecent();
  if (!HISTORY) return;
  try {
    const response = await fetch(HISTORY);
    if (response.ok) recent = [...new Set((await response.json()).queries.map((item) => item.query))]; // a Set removes doubles
  } catch {
    // No connection. The search box works without them.
  }
}

// A result page says what was searched in data-remember.
const searched = document.querySelector("[data-remember]")?.dataset.remember;
if (searched && !HISTORY) {
  const others = localRecent().filter((text) => text !== searched);
  localStorage.setItem("recent", JSON.stringify([searched, ...others].slice(0, 20)));
}

// ---------- The lines of the list ----------

const searchAddress = (text) => `${searchForm.action.split("?")[0]}?q=${encodeURIComponent(text)}`;
const HINTS = { instant: "Answer", history: "Your search", page: "Page", image: "Picture" };

function picture(address) {
  const image = document.createElement("img");
  image.src = address;
  image.alt = "";
  image.referrerPolicy = "no-referrer";
  image.addEventListener("error", () => image.replaceWith(lens()));
  return image;
}

function lens() {
  const icon = searchForm.querySelector("button:not([type=button]) .icon").cloneNode(true);
  icon.classList.add("line-icon");
  return icon;
}

// Every line is a real link, so a middle click and "open in a new tab" work too.
function makeLine({ kind, title, url, image, host }, number) {
  const isSearch = !url;
  const line = document.createElement("li");
  const link = document.createElement("a");
  const label = document.createElement("span");
  const hint = document.createElement("small");
  line.id = `suggestion-${number}`;
  line.role = "option";
  line.setAttribute("aria-selected", "false");
  if (isSearch && kind !== "instant") line.dataset.query = title;
  link.href = isSearch ? searchAddress(kind === "instant" ? typedText : title) : url;
  link.tabIndex = -1; // only the marked line can be reached with Tab
  label.dir = "auto"; // Urdu goes from right to left
  label.textContent = kind === "search" ? `Search for ${title}` : title; // textContent, so what you type can never run as code
  hint.textContent = kind === "site" ? `Open ${host}` : HINTS[kind] || "";
  link.append(kind === "site" ? picture(new URL("/favicon.ico", url).href) : image ? picture(image) : lens(), label, hint);
  line.append(link);
  line.addEventListener("pointermove", () => mark(number));
  return line;
}

function show(suggestions) {
  searchList.replaceChildren(...suggestions.map(makeLine));
  marked = -1;
  searchInput.removeAttribute("aria-activedescendant");
  open(suggestions.length > 0);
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
  searchForm.classList.remove("loading");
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

// ---------- Asking the server ----------

function showRecent() {
  show((recent || []).slice(0, 5).map((title) => ({ kind: "history", title })));
}

function update() {
  typedText = searchInput.value.trim();
  clearButton.hidden = !searchInput.value;
  clearTimeout(timer);
  request?.abort(); // the answer for the old letters is not needed any more
  question += 1;
  if (!typedText) {
    searchForm.classList.remove("loading");
    showRecent();
    return;
  }
  // The first line changes at once. The other lines stay until the new ones are here, so nothing blinks.
  const first = makeLine({ kind: "search", title: typedText }, 0);
  if (searchList.children.length && searchList.firstChild.dataset.query !== undefined) searchList.firstChild.replaceWith(first);
  else searchList.prepend(first);
  mark(-1);
  open(true);
  searchForm.classList.add("loading");
  const mine = question;
  // Wait until the fingers rest for a moment, so we don't ask for every letter.
  timer = setTimeout(async () => {
    request = new AbortController();
    try {
      const response = await fetch(`${searchForm.dataset.suggestUrl}?q=${encodeURIComponent(typedText)}`, { signal: request.signal });
      if (!response.ok) throw new Error(response.status);
      const { suggestions } = await response.json();
      if (mine === question) show(withRecent(suggestions));
    } catch {
      // Stopped by new letters, or no connection. A normal search still works.
      if (mine === question) show([{ kind: "search", title: typedText }]);
    }
    if (mine === question) searchForm.classList.remove("loading");
  }, 120);
}

// People who are not logged in have their searches only in this browser, so the server can't send them.
function withRecent(suggestions) {
  if (HISTORY) return suggestions;
  const known = new Set(suggestions.map((item) => item.title.toLowerCase()));
  const mine = (recent || [])
    .filter((text) => text.toLowerCase().startsWith(typedText.toLowerCase()) && !known.has(text.toLowerCase()))
    .slice(0, 2).map((title) => ({ kind: "history", title }));
  const place = suggestions.findIndex((item) => !["search", "instant", "site"].includes(item.kind));
  const at = place < 0 ? suggestions.length : place;
  return [...suggestions.slice(0, at), ...mine, ...suggestions.slice(at)].slice(0, 8);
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

  searchInput.addEventListener("focus", loadRecent);
  // A click opens the list. Only having the cursor in the box does not, so a new page stays calm.
  searchInput.addEventListener("click", async () => {
    if (!searchList.hidden) return;
    await loadRecent();
    typedText = searchInput.value.trim();
    if (!typedText) showRecent();
    else update();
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
  if (document.activeElement === searchInput) {
    loadRecent();
    // Somebody may have typed before this file was loaded.
    if (searchInput.value !== searchInput.defaultValue) update();
  }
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
