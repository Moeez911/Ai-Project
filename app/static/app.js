// The small moving parts of the pages (Member C)

function localTime(text) {
  return text ? new Date(text).toLocaleString() : "";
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
