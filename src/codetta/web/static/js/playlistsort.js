// Sorting a playlist's page: by title, artist, genre, rating, date added, release date or plays. It changes what you see
// (and what Play follows), never the playlist itself, until you save the order. Each playlist remembers its own.

import { ask, h, icon } from "./dom.js";
import { first } from "./state.js";
import { popMenu } from "./tools.js";
import { t as tr } from "./i18n.js";

const SORTS = {
  list: { label: "Playlist order", order: "As the playlist has them", turned: "Last first", icon: "grip" },
  title: { label: "Title", order: "A to Z", turned: "Z to A", icon: "note", text: (t) => first(t, "title") || t.name },
  artist: { label: "Artist", order: "A to Z", turned: "Z to A", icon: "user", text: (t) => first(t, "artist") },
  genre: { label: "Genre", order: "A to Z", turned: "Z to A", icon: "note", text: (t) => first(t, "genre") },
  rating: { label: "Rating", order: "Best first", turned: "Worst first", icon: "star", number: (t, d) => d.ratings?.[t.path] },
  added: { label: "Date added", order: "Newest first", turned: "Oldest first", icon: "plus", number: (t, d) => d.added?.[t.path] },
  released: { label: "Release date", order: "Newest first", turned: "Oldest first", icon: "disc", text: (t) => first(t, "date"), down: true },
  played: { label: "Most played", order: "Most played first", turned: "Least played first", icon: "plays", number: (t, d) => d.plays?.[t.path] },
};

const key = (id) => `codetta-playlist-sort-${id}`; // "title", or "title:turned"
const collator = new Intl.Collator(undefined, { sensitivity: "base", numeric: true });

/** How playlist ``id`` is sorted: { by, turned }. */
export function playlistSort(id) {
  let saved = "";
  try { saved = localStorage.getItem(key(id)) || ""; } catch { /* private mode */ }
  const [by, way] = saved.split(":");
  return SORTS[by] ? { by, turned: way === "turned" } : { by: "list", turned: false };
}

export const playlistSorted = (id) => { const s = playlistSort(id); return s.by !== "list" || s.turned; };

function remember(id, by, turned) {
  try {
    if (by === "list" && !turned) localStorage.removeItem(key(id));
    else localStorage.setItem(key(id), turned ? `${by}:turned` : by);
  } catch { /* private mode */ }
}

/** ``d.tracks`` in the order chosen for playlist ``id``. Songs without the value come last, either way round. */
export function sortedPlaylist(id, d) {
  const { by, turned } = playlistSort(id), sort = SORTS[by];
  if (by === "list") return turned ? [...d.tracks].reverse() : d.tracks;
  const value = sort.number ? (t) => sort.number(t, d) || null : (t) => sort.text(t) || null;
  const downward = !!(sort.number || sort.down) !== turned;
  const compare = sort.number ? (a, b) => a - b : collator.compare;
  return d.tracks.map((t) => [value(t), t]).sort(([a], [b]) => {
    if (a === null || b === null) return (a === null) - (b === null);
    return downward ? compare(b, a) : compare(a, b);
  }).map(([, t]) => t);
}

/** The chip that says how the playlist is sorted. ``reload`` draws the page again; ``save`` keeps the order shown. */
export function playlistSortChip(id, name, reload, save) {
  const { by, turned } = playlistSort(id), now = SORTS[by];
  let menu;
  const item = (label, on, run, mark, role = "menuitemradio") => h("button", { class: `tools-item${on ? " on" : ""}`, type: "button", role,
    "aria-checked": role === "menuitem" ? null : String(on), onclick: () => { menu.remove(); run(); } },
    icon(mark), h("span", { class: "sort-label" }, label), on ? icon("check") : null);
  const choose = (nextBy, nextTurned) => { remember(id, nextBy, nextTurned); reload(); };
  const keep = async () => {
    const yes = await ask({ title: tr("Save this order to “{x}”?", { x: name }), confirmLabel: "Save order",
      message: "The playlist takes the order you see, here and in your music apps. The old order is replaced." });
    if (!yes) return;
    if (await save()) { remember(id, "list", false); reload(); }
  };
  const open = (e) => {
    menu = h("div", { class: "tools-menu sort-menu", role: "menu" }, h("div", { class: "tools-head", role: "presentation" }, "Sort by"),
      Object.entries(SORTS).map(([k, o]) => item(o.label, k === by, () => { if (k !== by) choose(k, false); }, o.icon)),
      h("div", { class: "ctx-sep", role: "separator" }),
      item(now.order, !turned, () => { if (turned) choose(by, false); }, "chevron"),
      item(now.turned, turned, () => { if (!turned) choose(by, true); }, "swap"),
      by !== "list" || turned ? [h("div", { class: "ctx-sep", role: "separator" }),
        item("Save this order", false, keep, "check", "menuitem")] : null);
    popMenu(e.currentTarget, menu);
  };
  return h("button", { class: "sort-chip", type: "button", "aria-haspopup": "menu", title: tr(turned ? now.turned : now.order), onclick: open },
    h("span", {}, now.label), h("span", { class: "sort-dir", "aria-hidden": "true" }, turned ? "↑" : "↓"));
}
