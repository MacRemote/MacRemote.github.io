// The still frame for the image pages (card.html, banner.html, poster.html): it copies the demo
// scene from index.html into each figure[data-mr-still], so the images always show the current
// drawing. A figure's data-label replaces the phone's label. When it is done, <html> gets
// data-ready and the render script takes the screenshot.

const html = await (await fetch("./")).text();
const stage = new DOMParser().parseFromString(html, "text/html").querySelector("#demo .mr-stage");
stage.querySelectorAll("[id]").forEach((el) => el.removeAttribute("id"));

for (const figure of document.querySelectorAll("[data-mr-still]")) {
  const copy = document.importNode(stage, true);
  if (figure.dataset.label)
    copy.querySelector('[data-part="label"]').textContent = figure.dataset.label;
  figure.append(copy);
}

// Fonts load only once layout asks for them: wait two frames for layout, then for the fonts.
await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)));
await document.fonts.ready;
document.documentElement.dataset.ready = "";
