// Five stars on a song's row (the ratings music apps show), and a button to put it in a playlist.
import { h, icon, setKids } from "./dom.js";
import { playlistCover } from "./playlistcover.js";
import { api } from "./api.js";
import { toast } from "./state.js";
import { openAddTo } from "./yours.js";
import { hashFor } from "./browse.js";
import { yoursKey } from "./yours.js";

const known = new Map(); // path -> 0..5
const rows = new Map(); // path -> the stars on screen
let wanted = new Set(), asking = null;

function draw(box, path) {
  const n = known.get(path) || 0;
  [...box.children].forEach((b, i) => {
    b.classList.toggle("on", i < n);
    b.setAttribute("aria-pressed", String(i < n));
  });
}

async function fetchWanted() {
  const paths = [...wanted];
  wanted = new Set();
  asking = null;
  for (let i = 0; i < paths.length; i += 100) {
    const some = paths.slice(i, i + 100);
    try {
      const { ratings } = await api("GET", `/api/yours/ratings?${some.map((p) => `paths=${encodeURIComponent(p)}`).join("&")}`);
      for (const p of some) {
        known.set(p, ratings[p] || 0);
        const box = rows.get(p);
        if (box) draw(box, p);
      }
    } catch { /* the stars stay empty until the list is drawn again */ }
  }
}

async function rate(path, n) {
  const before = known.get(path) || 0;
  const next = n === before ? 0 : n; // the same star again takes the rating away
  known.set(path, next);
  draw(rows.get(path), path);
  try {
    await api("POST", "/api/yours/rating", { path, rating: next });
  } catch (err) {
    known.set(path, before);
    draw(rows.get(path), path);
    toast(err.message, "error");
  }
}

export function ratingCell(path, label) {
  const stars = h("span", { class: "stars", role: "group", "aria-label": `Rating for ${label}` },
    [1, 2, 3, 4, 5].map((n) => h("button", { type: "button", class: "star-btn", "aria-label": `${n} of 5 stars`,
      onclick: (e) => { e.preventDefault(); e.stopPropagation(); rate(path, n); } }, icon("star"))));
  rows.set(path, stars);
  draw(stars, path);
  wanted.add(path);
  asking ||= setTimeout(fetchWanted, 0);
  return h("div", { class: "col-rate", onclick: (e) => e.stopPropagation() }, stars,
    h("button", { type: "button", class: "add-btn", title: "Add to a playlist", "aria-label": `Add ${label} to a playlist`,
      onclick: (e) => { e.stopPropagation(); openAddTo(e.currentTarget, [path]); } }, icon("plus")));
}

// ---- Which playlists a song is in ---------------------------------------------------------------------

const listCells = new Map(); // path -> the cell on screen
let listsWanted = new Set(), listsAsking = null;

async function fetchLists() {
  const paths = [...listsWanted];
  listsWanted = new Set();
  listsAsking = null;
  for (let i = 0; i < paths.length; i += 100) {
    const some = paths.slice(i, i + 100);
    try {
      const { playlists } = await api("GET", `/api/yours/in-playlists?${some.map((p) => `paths=${encodeURIComponent(p)}`).join("&")}`);
      for (const p of some) {
        const cell = listCells.get(p);
        if (!cell) continue;
        const mine = playlists[p] || [];
        setKids(cell, mine.slice(0, 4).map((pl) => h("a", { class: "in-list", href: hashFor(yoursKey("playlist", pl.id)), title: pl.name,
          "aria-label": pl.name, onclick: (e) => e.stopPropagation() }, playlistCover(pl, 96))),
        mine.length === 1 ? h("span", { class: "in-list-name" }, mine[0].name) : null,
        mine.length > 4 ? h("span", { class: "in-list-more", title: mine.slice(4).map((pl) => pl.name).join(", ") }, `+${mine.length - 4}`) : null);
      }
    } catch { /* stays empty until the list is drawn again */ }
  }
}

function askLists(path) {
  listsWanted.add(path);
  listsAsking ||= setTimeout(fetchLists, 0);
}

export function playlistsCell(path) {
  const cell = h("div", { class: "col-lists", translate: "no", dir: "auto" });
  listCells.set(path, cell);
  askLists(path);
  return cell;
}

// Added to or taken out of a playlist: the rows on screen follow.
document.addEventListener("codetta:yours-changed", () => {
  for (const [path, cell] of listCells) if (cell.isConnected) askLists(path); else listCells.delete(path);
});
