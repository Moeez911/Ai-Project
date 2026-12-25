// Home page: saved websites, folders and dragging (Member C)

const saved = document.getElementById("saved");
const siteWindow = document.getElementById("site-window");
const siteForm = siteWindow.querySelector("form");
let editing = null; // the box that the window is changing, or empty for a new website

// ---------- The window to add or change a website ----------

function openSiteWindow(box) {
  editing = box;
  siteForm.reset();
  siteForm.action = box ? box.querySelector("[data-change]").dataset.change : siteForm.dataset.saveUrl;
  document.getElementById("site-window-title").textContent = box ? "Change website" : "Save a website";
  document.getElementById("site-url-row").hidden = Boolean(box); // the address stays as it is
  siteForm.elements.url.disabled = Boolean(box);                 // a disabled box is not sent
  document.getElementById("move-buttons").hidden = !box;
  if (box) {
    siteForm.elements.name.value = box.dataset.name;
    siteForm.elements.folder.value = box.dataset.folder;
  }
  siteWindow.showModal();
}

document.getElementById("add-site").addEventListener("click", () => openSiteWindow(null));

saved.addEventListener("click", (event) => {
  const folder = event.target.closest("[data-open-folder]");
  const change = event.target.closest("[data-change]");
  if (folder) document.getElementById(folder.dataset.openFolder).showModal();
  if (change) openSiteWindow(change.closest("[data-id]"));
});

// ---------- The order of the boxes ----------

function sendOrder() {
  const ids = [...saved.querySelectorAll("[data-id]")].map((box) => Number(box.dataset.id));
  fetch(saved.dataset.orderUrl, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ids }),
  });
}

for (const button of document.querySelectorAll("[data-move]")) {
  button.addEventListener("click", () => {
    const left = button.dataset.move === "-1";
    const neighbour = left ? editing.previousElementSibling : editing.nextElementSibling;
    if (!neighbour?.matches("[data-id]")) return; // already the first or the last
    if (left) neighbour.before(editing);
    else neighbour.after(editing);
    sendOrder();
  });
}

let dragged = null;

saved.addEventListener("dragstart", (event) => {
  dragged = event.target.closest("[data-id]");
  dragged?.classList.add("dragged");
});

saved.addEventListener("dragover", (event) => {
  const target = event.target.closest("[data-id], .saved-folder");
  if (!dragged || !target || target === dragged) return;
  event.preventDefault(); // this tells the browser that you may drop here
  if (target.matches(".saved-folder")) return;
  // Left half of a box: go in front of it. Right half: go behind it.
  const { left, width } = target.getBoundingClientRect();
  if (event.clientX < left + width / 2) target.before(dragged);
  else target.after(dragged);
});

saved.addEventListener("drop", (event) => {
  const folder = event.target.closest(".saved-folder");
  if (!dragged) return;
  event.preventDefault();
  if (!folder) return;
  // Dropped on a folder: send the same form as the window would.
  openSiteWindow(dragged);
  siteForm.elements.folder.value = folder.dataset.folder;
  siteForm.submit();
});

saved.addEventListener("dragend", () => {
  dragged?.classList.remove("dragged");
  dragged = null;
  sendOrder();
});
