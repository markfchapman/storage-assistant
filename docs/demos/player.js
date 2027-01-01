const films = [...document.querySelectorAll("[data-film]")];
const video = document.querySelector("video");
const play = document.querySelector("#play");
const errorMessage = document.querySelector("#error");
const download = document.querySelector("#download");
const formats = document.querySelector(".formats");
const wide = document.querySelector("#wide");
const short = document.querySelector("#short");
let current;

function selectFilm() {
  const vertical = location.hash.startsWith("#shorts-");
  const key = location.hash.replace(/^#(shorts-)?/, "");
  const film = films.find(link => link.dataset.film === key) || films[0];
  const src = vertical ? film.dataset.short : film.dataset.src;
  if (current === film && video.getAttribute("src") === src) return;
  current?.removeAttribute("aria-current");
  current = film;
  film.setAttribute("aria-current", "true");

  document.querySelector("main").classList.toggle("vertical", vertical);
  wide.href = "#" + film.dataset.film;
  short.href = "#shorts-" + film.dataset.film;
  (vertical ? short : wide).setAttribute("aria-current", "true");
  (vertical ? wide : short).removeAttribute("aria-current");
  formats.hidden = false;
  for (const link of films) {
    link.href = (vertical ? "#shorts-" : "#") + link.dataset.film;
    link.querySelector("img").src = vertical
      ? "short-" + link.dataset.film + ".jpg"
      : link.dataset.film + ".png";
  }

  const title = film.querySelector("span").firstChild.textContent;
  document.title = title + (vertical ? " · Short" : "") + " · Storage Assistant";
  document.querySelector("#title").textContent = title;
  document.querySelector("#description").textContent = film.dataset.description;
  download.href = src;
  document.querySelector(".details").hidden = false;

  video.pause();
  video.hidden = true;
  video.replaceChildren();
  video.src = src;
  // In the vertical cut the captions are part of the picture.
  if (!vertical && film.dataset.film === "zombies") {
    const track = document.createElement("track");
    Object.assign(track, { kind: "captions", label: "English", srclang: "en", src: "zombies.vtt" });
    video.append(track);
  }
  video.load();
  errorMessage.hidden = true;
  play.querySelector("img").src = film.querySelector("img").src;
  play.setAttribute("aria-label", "Play " + title);
  play.hidden = false;
  if (document.activeElement === film) {
    play.focus({ preventScroll: true });
    play.scrollIntoView({ block: "nearest" });
  }
}

function showError() {
  errorMessage.hidden = false;
  video.hidden = true;
  play.hidden = false;
}

play.addEventListener("click", async () => {
  const film = current;
  errorMessage.hidden = true;
  play.hidden = true;
  video.hidden = false;
  video.focus({ preventScroll: true });
  try {
    if (video.error) video.load();
    await video.play();
  } catch (error) {
    if (current === film && error.name !== "AbortError") showError();
  }
});
video.addEventListener("error", showError);

// Preserve direct MP4 links for visitors with JavaScript disabled.
for (const film of films) {
  film.dataset.src = film.getAttribute("href");
}
window.addEventListener("hashchange", selectFilm);
selectFilm();
