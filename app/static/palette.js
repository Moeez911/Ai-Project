// The Ctrl+K command palette (Member C)

const palette = document.getElementById("palette");
const paletteInput = palette.querySelector("input");
const paletteList = document.getElementById("palette-list");
let pastSearches = []; // only for people who are logged in
let chosen = 0;        // which line is marked now

function openPalette() {
  if (palette.open) return;
  paletteInput.value = "";
  showCommands();
  palette.showModal();
  loadPastSearches();
}

async function loadPastSearches() {
  if (!palette.dataset.historyUrl || pastSearches.length) return;
  const response = await fetch(palette.dataset.historyUrl);
  if (!response.ok) return;
  const { queries } = await response.json();
  // A Set removes the searches that were made twice.
  pastSearches = [...new Set(queries.map((item) => item.query))];
  showCommands();
}

function searchFor(text) {
  location.href = `${palette.dataset.searchUrl}?q=${encodeURIComponent(text)}`;
}

// Every command is a label, a small hint and what to do when it is picked.
function findCommands(typed) {
  const has = (label) => label.toLowerCase().includes(typed.toLowerCase());
  // The menu already has our pages and buttons, so read them from there.
  const menu = [...document.querySelectorAll("[data-command]")]
    .map((item) => ({ label: item.textContent.trim(), hint: "Menu", run: () => item.click() }));
  const past = pastSearches
    .map((text) => ({ label: text, hint: "Past search", run: () => searchFor(text) }));

  const commands = [...menu.filter((c) => has(c.label)), ...past.filter((c) => has(c.label)).slice(0, 5)];
  if (typed) commands.unshift({ label: typed, hint: "Search", run: () => searchFor(typed) });
  return commands;
}

function showCommands() {
  const lines = findCommands(paletteInput.value.trim()).map((command, number) => {
    const line = document.createElement("li");
    const hint = document.createElement("small");
    line.id = `command-${number}`;
    line.role = "option";
    line.textContent = command.label; // textContent, so what you type can never run as code
    hint.textContent = command.hint;
    line.append(hint);
    line.addEventListener("click", () => {
      palette.close();
      command.run();
    });
    line.addEventListener("pointermove", () => mark(number));
    return line;
  });
  paletteList.replaceChildren(...lines);
  mark(0);
}

function mark(number) {
  const lines = [...paletteList.children];
  if (!lines.length) return;
  chosen = (number + lines.length) % lines.length; // after the last line comes the first
  lines.forEach((line, i) => line.setAttribute("aria-selected", i === chosen));
  lines[chosen].scrollIntoView({ block: "nearest" });
  // Tells screen readers which line is marked, while the cursor stays in the box.
  paletteInput.setAttribute("aria-activedescendant", lines[chosen].id);
}

paletteInput.addEventListener("input", showCommands);
paletteInput.addEventListener("keydown", (event) => {
  if (event.isComposing) return; // still writing a letter, for example in Chinese
  if (event.key === "ArrowDown") mark(chosen + 1);
  else if (event.key === "ArrowUp") mark(chosen - 1);
  else if (event.key === "Enter") paletteList.children[chosen]?.click();
  else return;
  event.preventDefault();
});

// A click on the dark area around the box closes it.
palette.addEventListener("click", (event) => {
  if (event.target === palette) palette.close();
});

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
