// Result pages: save with one click, and more results when you scroll (Member C)

// ---------- Save ----------

document.addEventListener("submit", async (event) => {
  const form = event.target.closest("form[data-save]");
  if (!form) return;
  event.preventDefault(); // stay on this page
  const button = form.querySelector("button");
  const savedId = form.dataset.savedId;
  button.disabled = true; // no double clicks
  try {
    // Already saved? Then the same button removes it again.
    const response = await fetch(savedId ? `${form.action}${savedId}/remove` : form.action, {
      method: "POST",
      body: new FormData(form),
      headers: { Accept: "application/json" },
    });
    const answer = await response.json();
    if (!response.ok) throw new Error(answer.message);
    if (savedId) delete form.dataset.savedId;
    else form.dataset.savedId = answer.id;
    button.querySelector("span").textContent = savedId ? "Save" : "Saved";
    button.setAttribute("aria-pressed", !savedId);
  } catch (error) {
    button.querySelector("span").textContent = error.message || "Try again";
  }
  button.disabled = false;
});

// ---------- More results on scroll ----------

const more = document.querySelector("[data-more]");

// The page buttons stay for people without JavaScript. We read the link of "Next",
// fetch that page like a browser would, and move its cards to the end of this one.
async function loadNextPage(pages) {
  const next = pages.querySelector("a[rel=next]");
  if (!next) return;
  const waiting = ["", "", ""].map(() => {
    const box = document.createElement("div");
    box.className = "surface placeholder-card";
    return box;
  });
  more.append(...waiting);
  try {
    const response = await fetch(next.href);
    if (!response.ok) throw new Error(response.status);
    const nextPage = new DOMParser().parseFromString(await response.text(), "text/html");
    more.append(...nextPage.querySelectorAll("[data-card]"));
    const nextPages = nextPage.querySelector("[data-pages]");
    pages.replaceWith(nextPages);
    watch(nextPages);
  } catch {
    // Leave the page buttons, so people can still go on by hand.
  }
  waiting.forEach((box) => box.remove());
}

// The observer tells us when the page buttons come near the bottom of the screen.
function watch(pages) {
  const observer = new IntersectionObserver((entries) => {
    if (!entries[0].isIntersecting) return;
    observer.disconnect(); // once is enough: the next page brings its own buttons
    loadNextPage(pages);
  }, { rootMargin: "400px" });
  observer.observe(pages);
}

const pageButtons = document.querySelector("[data-pages]");
if (more && pageButtons) watch(pageButtons);
