// Runs before the page is drawn: light or dark, menu open or closed, pictures (Member C)

const page = document.documentElement; // the <html> tag. style.css looks at its data-... values.

// Use what the person picked last time. If they never picked, copy their computer's setting.
page.dataset.bsTheme = localStorage.getItem("theme")
  || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");

// The menu is hidden until somebody opens it. On a phone it covers the page, so there it always starts hidden.
page.dataset.menu = innerWidth >= 768 && localStorage.getItem("menu") === "open" ? "open" : "closed";

// Pictures from other websites. These two listeners are here, and not in app.js, because a picture can
// be ready before app.js has loaded. They also work for cards that are added later by scrolling.
// "load" and "error" don't travel up to the document, so `true` catches them on the way down.
document.addEventListener("load", (event) => {
  // Show a website's icon once it has loaded. Until then you see its first letter.
  if (event.target.matches?.(".favicon img, .cover img")) event.target.classList.add("loaded");
}, true);

document.addEventListener("error", (event) => {
  const picture = event.target;
  if (!picture.matches?.("img")) return;
  if (picture.dataset.next) { // the cover of a saved website: try its small icon
    picture.src = picture.dataset.next;
    delete picture.dataset.next;
  } else if (picture.matches(".tile > img")) {
    picture.closest(".tile").remove(); // an image result without its image is useless
  } else if (picture.matches(".thumbnail, .quick > img")) {
    picture.remove();
  }
}, true);
