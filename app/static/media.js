// The side panel: a big picture, a video or a page preview (Member C)

const viewer = document.getElementById("viewer");
const viewerMedia = viewer.querySelector(".viewer-media");

// Make the right player for this tile: a frame, a video or a picture.
function makeMedia({ embed, file, image }, title) {
  const media = document.createElement(embed ? "iframe" : file ? "video" : "img");
  media.src = embed || file || image;
  if (embed) {
    media.title = title;
    media.allow = "fullscreen; encrypted-media; picture-in-picture";
  } else if (file) {
    media.controls = true;
  } else {
    media.alt = title;
  }
  return media;
}

function openViewer(title, address, media, text = "") {
  document.getElementById("viewer-title").textContent = title;
  viewer.querySelector(".viewer-text").textContent = text;
  viewer.querySelector("a").href = address;
  viewerMedia.replaceChildren(...(media ? [media] : []));
  if (!viewer.open) viewer.showModal();
}

// "Preview" on a result: read the start of the page without leaving ours.
async function showPreview(button) {
  const title = button.closest("[data-card]").querySelector("h2").textContent;
  viewer.classList.add("loading"); // grey boxes until the text is here
  openViewer(title, button.dataset.page);
  let show;
  try {
    const response = await fetch(button.dataset.preview);
    if (!response.ok) throw new Error(response.status);
    const { text, image } = await response.json();
    show = [image && makeMedia({ image }, ""), text];
  } catch {
    show = [null, "The preview did not load. You can still open the page."];
  }
  viewer.classList.remove("loading");
  // Somebody may have closed the panel while we were waiting. Then leave it closed.
  if (viewer.open) openViewer(title, button.dataset.page, ...show);
}

// One listener for the whole page, so it also works for cards that are added later by scrolling.
document.addEventListener("click", (event) => {
  const preview = event.target.closest("[data-preview]");
  if (preview) return showPreview(preview);

  const tile = event.target.closest("[data-image], [data-embed], [data-file]");
  // Ctrl+click and Shift+click still open the page in a new tab or window.
  if (!tile || event.ctrlKey || event.metaKey || event.shiftKey) return;
  event.preventDefault();
  const title = tile.querySelector("a").textContent;
  openViewer(title, tile.dataset.page, makeMedia(tile.dataset, title));
});

// Take the video out when the panel closes, or it keeps playing.
viewer.addEventListener("close", () => viewerMedia.replaceChildren());
