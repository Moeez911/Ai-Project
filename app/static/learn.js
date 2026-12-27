// "We don't know this yet, so we read about it", and "Simpler words" (Member C)

const learning = document.getElementById("learning");
const nothing = document.getElementById("nothing-found");

// Show the results again, now with the new page in them. `learned` tells the server
// that this is not a new search, and stops us from asking a second time.
function showLearned() {
  const address = new URL(location.href);
  address.searchParams.set("learned", "1");
  location.replace(address);
}

async function learn() {
  learning.hidden = false;
  if (nothing) nothing.hidden = true; // don't say "nothing found" while we are still looking
  let status = "nothing";
  try {
    const response = await fetch(learning.dataset.url, {
      method: "POST",
      body: new URLSearchParams({ q: learning.dataset.query }),
    });
    if (response.ok) ({ status } = await response.json());
  } catch {
    // No connection. The results we have are still there.
  }
  if (status !== "found" && status !== "meanings") {
    learning.hidden = true;
    if (nothing) nothing.hidden = false;
  } else if (scrollY < 150) {
    showLearned();
  } else { // somebody is reading further down, so don't move the page under their eyes
    const button = document.createElement("button");
    button.className = "btn btn-primary";
    button.textContent = "We found an answer. Show it";
    button.addEventListener("click", showLearned);
    learning.classList.add("ready");
    learning.replaceChildren(button);
  }
}

if (learning) learn();

// Take "learned" out of the address again, so a saved or shared link is a normal one.
const here = new URL(location.href);
if (here.searchParams.has("learned")) {
  here.searchParams.delete("learned");
  history.replaceState(null, "", here);
}

// ---------- Simpler words ----------

const simpler = document.getElementById("simpler");
const answerText = document.getElementById("quick-text");

if (simpler) {
  const texts = { false: answerText.textContent }; // aria-pressed -> the text that belongs to it
  simpler.addEventListener("click", async () => {
    const pressed = simpler.getAttribute("aria-pressed") !== "true";
    if (pressed && !texts.true) {
      simpler.disabled = true;
      simpler.textContent = "One moment";
      try {
        const response = await fetch(simpler.dataset.url);
        if (!response.ok) throw new Error(response.status);
        texts.true = (await response.json()).text;
      } catch {
        simpler.textContent = "No simpler text found";
        return;
      }
      simpler.disabled = false;
    }
    answerText.textContent = texts[pressed];
    simpler.setAttribute("aria-pressed", pressed);
    simpler.textContent = pressed ? "Normal words" : "Simpler words";
  });
}
