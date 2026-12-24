// Images and Videos pages: open the picture or the video in a side panel (Member C)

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

function openViewer(tile) {
  const link = tile.querySelector("a");
  const title = link.textContent;
  viewerMedia.replaceChildren(makeMedia(tile.dataset, title));
  document.getElementById("viewer-title").textContent = title;
  viewer.querySelector("a").href = tile.dataset.page;
  viewer.showModal();
}

for (const tile of document.querySelectorAll("[data-image], [data-embed], [data-file]")) {
  tile.addEventListener("click", (event) => {
    // Ctrl+click and Shift+click still open the page in a new tab or window.
    if (event.ctrlKey || event.metaKey || event.shiftKey) return;
    event.preventDefault();
    openViewer(tile);
  });
}

viewer.addEventListener("click", (event) => {
  if (event.target === viewer || event.target.closest(".viewer-close")) viewer.close();
});
// Take the video out when the panel closes, or it keeps playing.
viewer.addEventListener("close", () => viewerMedia.replaceChildren());
