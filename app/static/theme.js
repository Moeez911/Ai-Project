// Runs before the page is drawn: light or dark, menu open or closed, broken pictures (Member C)

const page = document.documentElement; // the <html> tag. style.css looks at its data-... values.

// Use what the person picked last time. If they never picked, copy their computer's setting.
page.dataset.bsTheme = localStorage.getItem("theme")
  || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");

// The menu is hidden until somebody opens it. On a phone it covers the page, so there it always starts hidden.
page.dataset.menu = innerWidth >= 768 && localStorage.getItem("menu") === "open" ? "open" : "closed";

// Images page: take away a picture that no longer exists on its website.
// This listener is here, and not in media.js, because a picture can fail before media.js has loaded.
document.addEventListener("error", (event) => {
  if (event.target.matches?.(".tile > img")) event.target.closest(".tile").remove();
}, true); // true: "error" does not travel up to the document, so catch it on the way down
