// Our robot looks for an answer while you wait, and "Simpler words" (Member C)

const learning = document.getElementById("learning");
const noAnswer = document.getElementById("no-answer");
const nothingFound = document.getElementById("nothing-found");

// Show the results again, now with the new page in them. `learned` tells the server
// that this is not a new search, and stops us from asking a second time.
function showLearned() {
  const address = new URL(location.href);
  address.searchParams.set("learned", "1");
  location.replace(address);
}

// An answer came while somebody was already reading. Offer it in its place, above the results.
function offerAnswer() {
  const button = document.createElement("button");
  button.className = "btn btn-primary";
  button.textContent = "We found an answer. Show it";
  button.addEventListener("click", showLearned);
  learning.replaceChildren(button);
  learning.hidden = false;
}

async function learn() {
  const quiet = "quiet" in learning.dataset; // there are results already, so nobody has to wait
  const want = learning.dataset.want;        // results, images or videos
  if (!quiet) {
    learning.hidden = false;
    // Don't say "we don't have it" while we are still looking.
    if (noAnswer) noAnswer.hidden = true;
    if (nothingFound) nothingFound.hidden = true;
  }
  let found = {};
  try {
    const response = await fetch(learning.dataset.url, {
      method: "POST",
      body: new URLSearchParams({ q: learning.dataset.query }),
    });
    if (response.ok) found = await response.json();
  } catch {
    // No connection. The results we have are still there.
  }
  // Reading a page is not the same as having an answer. The server has looked if there is one now.
  const isAnswer = want === "results" ? found.has_answer || found.status === "meanings" : found[want] > 0;
  const nothingYet = !document.querySelector("[data-card]");
  learning.hidden = true;
  if (isAnswer && !quiet && scrollY < 150) showLearned();
  else if (isAnswer) offerAnswer();
  else if (want === "results" && found.new_results > 0 && nothingYet) showLearned(); // no answer, but there are results now
  else {
    if (noAnswer) noAnswer.hidden = false;
    if (nothingFound) nothingFound.hidden = false;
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
