const films = [...document.querySelectorAll("[data-film]")];
const video = document.querySelector("video");
const play = document.querySelector("#play");
const errorMessage = document.querySelector("#error");
const download = document.querySelector("#download");
let current;

function selectFilm() {
  const film = films.find(link => link.hash === location.hash) || films[0];
  if (current === film) return;
  current?.removeAttribute("aria-current");
  current = film;
  film.setAttribute("aria-current", "true");

  const title = film.querySelector("span").firstChild.textContent;
  document.title = title + " · Storage Assistant";
  document.querySelector("#title").textContent = title;
  document.querySelector("#description").textContent = film.dataset.description;
  download.href = film.dataset.src;
  document.querySelector(".details").hidden = false;

  video.pause();
  video.hidden = true;
  video.replaceChildren();
  video.src = film.dataset.src;
  if (film.dataset.film === "zombies") {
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
  film.dataset.src = film.href;
  film.href = "#" + film.dataset.film;
}
window.addEventListener("hashchange", selectFilm);
selectFilm();
