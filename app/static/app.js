// The small moving parts of the pages (Member C)

function localTime(text) {
  return text ? new Date(text).toLocaleString() : "";
}

// Menu buttons: remember what the person picked, so the next page looks the same.
document.getElementById("theme-button").addEventListener("click", () => {
  page.dataset.bsTheme = page.dataset.bsTheme === "dark" ? "light" : "dark";
  localStorage.setItem("theme", page.dataset.bsTheme);
});

const menuButton = document.getElementById("menu-button"); // the small button that shows the menu
const hideButton = document.getElementById("sidebar-button"); // the button inside the menu that hides it

function setMenu(state) {
  page.dataset.menu = state;
  localStorage.setItem("menu", state);
  menuButton.setAttribute("aria-expanded", state === "open");
}

function toggleMenu() {
  const opening = page.dataset.menu === "closed";
  setMenu(opening ? "open" : "closed");
  // The button that was clicked is now hidden, so move the keyboard to the other one.
  (opening ? hideButton : menuButton).focus();
}

menuButton.setAttribute("aria-expanded", page.dataset.menu === "open");
menuButton.addEventListener("click", toggleMenu);
hideButton.addEventListener("click", toggleMenu);

// On a phone, a tap next to the menu hides it.
document.querySelector(".page").addEventListener("click", () => {
  if (innerWidth < 768 && page.dataset.menu === "open") setMenu("closed");
});

// Press / to jump to the search box, unless you are already typing somewhere.
document.addEventListener("keydown", (event) => {
  const box = document.querySelector(".search-box input, .home .palette input");
  const busy = document.activeElement.matches("input, textarea, select") || document.querySelector("dialog[open]");
  if (event.key !== "/" || event.ctrlKey || event.metaKey || busy || !box) return;
  event.preventDefault();
  box.focus();
  box.select();
});

// Every window (<dialog>) closes with its own button or with a click on the dark area around it.
document.addEventListener("click", (event) => {
  const box = event.target.closest("dialog");
  if (!box) return;
  // The dark area belongs to the <dialog> too, so look if the click was next to the box itself.
  const { left, right, top, bottom } = box.getBoundingClientRect();
  const outside = event.target === box
    && (event.clientX < left || event.clientX > right || event.clientY < top || event.clientY > bottom);
  if (outside || event.target.closest("[data-close], .viewer-close")) box.close();
});

// Small menus (<details class="menu">) close with Esc or with a click next to them.
function closeMenus(except) {
  for (const menu of document.querySelectorAll("details.menu[open]")) {
    if (menu !== except) menu.open = false;
  }
}
document.addEventListener("click", (event) => closeMenus(event.target.closest("details.menu")));
document.addEventListener("keydown", (event) => {
  if (event.key !== "Escape") return;
  document.activeElement.closest("details.menu[open]")?.querySelector("summary").focus();
  closeMenus();
});

// A button that deletes a lot asks once more: the first click only changes its text.
for (const form of document.querySelectorAll("form[data-confirm]")) {
  form.addEventListener("submit", (event) => {
    const button = form.querySelector("button");
    if (button.textContent === form.dataset.confirm) return;
    event.preventDefault();
    button.textContent = form.dataset.confirm;
  });
}

// The eyes of the big logo look at the mouse.
const bigLogo = document.querySelector(".home .logo");
if (bigLogo && matchMedia("(prefers-reduced-motion: no-preference)").matches) {
  document.addEventListener("pointermove", (event) => {
    const box = bigLogo.getBoundingClientRect();
    // At most 4 steps in each direction, or the eyes would leave the glass.
    const look = (distance) => Math.max(-1, Math.min(1, distance / 200)) * 4;
    const x = look(event.clientX - (box.left + box.width / 2));
    const y = look(event.clientY - (box.top + box.height / 2));
    bigLogo.querySelector(".logo-eyes").style.transform = `translate(${x}px, ${y}px)`;
  });
}

// The server sends times in UTC. Show them in the reader's own time.
for (const time of document.querySelectorAll("time")) {
  time.textContent = localTime(time.dateTime);
}

// Switch a button off while its form is being sent, so nobody clicks twice.
for (const form of document.querySelectorAll("form[data-busy]")) {
  form.addEventListener("submit", () => {
    const button = form.querySelector("button");
    button.disabled = true;
    button.textContent = form.dataset.busy;
  });
}

// Admin page: ask for the crawl jobs every 3 seconds.
const table = document.getElementById("jobs");

function jobRow(job) {
  const row = document.createElement("tr");
  const cells = [
    job.id,
    job.seed_urls.join("\n"),
    job.error ? `${job.status}: ${job.error}` : job.status,
    `${job.pages_crawled} / ${job.max_pages}`,
    localTime(job.started_at),
    localTime(job.finished_at),
  ];
  for (const text of cells) {
    // textContent, not innerHTML, so text from outside can never run as code.
    row.insertCell().textContent = text;
  }
  row.cells[1].className = "text-break";
  return row;
}

async function refreshJobs() {
  const message = document.getElementById("jobs-message");
  try {
    const response = await fetch(table.dataset.url);
    if (response.status === 401 || response.status === 403) {
      message.textContent = "You are logged out. Log in again to see the jobs.";
      return; // stop asking
    }
    if (!response.ok) throw new Error(response.status);
    const { jobs } = await response.json();
    table.tBodies[0].replaceChildren(...jobs.map(jobRow));
    table.hidden = jobs.length === 0;
    message.textContent = jobs.length ? "" : "No crawls yet.";
  } catch {
    message.textContent = "Can't reach the server. Trying again...";
  }
  setTimeout(refreshJobs, 3000);
}

if (table) refreshJobs();
