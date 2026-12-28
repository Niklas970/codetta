// The song lists' optional columns (genre, rating, playlists): which show, and in what order. Changed
// with the button at the end of a list's header, or by dragging one of those headers onto another.
import { h, setKids } from "./dom.js";
import { genreColumnOn, listsColumnOn, rateColumnOn, setGenreColumnOn, setListsColumnOn, setRateColumnOn } from "./yours.js";

const ORDER_KEY = "codetta-column-order";
const EXTRAS = {
  genre: { label: "Genre", on: genreColumnOn, set: setGenreColumnOn },
  rate: { label: "Rating", on: rateColumnOn, set: setRateColumnOn },
  lists: { label: "Playlists", on: listsColumnOn, set: setListsColumnOn },
};

export function columnOrder() {
  let saved = [];
  try { saved = (localStorage.getItem(ORDER_KEY) || "").split(","); } catch { /* private mode */ }
  saved = saved.filter((id) => EXTRAS[id]);
  return [...new Set([...saved, ...Object.keys(EXTRAS)])];
}
export const shownColumns = () => columnOrder().filter((id) => EXTRAS[id].on());

function move(id, to) {
  const order = columnOrder().filter((x) => x !== id);
  order.splice(Math.max(0, to), 0, id);
  try { localStorage.setItem(ORDER_KEY, order.join(",")); } catch { /* private mode */ }
}

/** Let a header be dragged onto another one to swap their places. */
export function dragColumn(cell, id, redraw) {
  cell.draggable = true;
  cell.title = "Drag to move this column";
  cell.addEventListener("dragstart", (e) => e.dataTransfer.setData("text/x-column", id));
  cell.addEventListener("dragover", (e) => { if (e.dataTransfer.types.includes("text/x-column")) e.preventDefault(); });
  cell.addEventListener("drop", (e) => {
    const from = e.dataTransfer.getData("text/x-column");
    if (!EXTRAS[from] || from === id) return;
    e.preventDefault();
    move(from, columnOrder().indexOf(id));
    redraw();
  });
  return cell;
}

/** The button at the end of the header: tick columns on and off, move them up and down. */
export function columnsButton(redraw, showMenu) {
  return h("button", { class: "columns-btn", type: "button", title: "Columns", "aria-label": "Choose columns", "aria-haspopup": "menu",
    onclick: (e) => {
      e.stopPropagation();
      const menu = h("div", { class: "tools-menu columns-menu", onclick: (ev) => ev.stopPropagation() });
      const draw = () => setKids(menu, h("div", { class: "tools-head" }, "Columns"),
        columnOrder().map((id, i, all) => h("div", { class: "columns-row" },
          h("label", {}, h("input", { type: "checkbox", checked: EXTRAS[id].on(),
            onchange: (ev) => { EXTRAS[id].set(ev.target.checked); draw(); redraw(); } }), EXTRAS[id].label),
          h("button", { type: "button", "aria-label": `Move ${EXTRAS[id].label} left`, title: "Further left", disabled: i === 0,
            onclick: () => { move(id, i - 1); draw(); redraw(); } }, "←"),
          h("button", { type: "button", "aria-label": `Move ${EXTRAS[id].label} right`, title: "Further right", disabled: i === all.length - 1,
            onclick: () => { move(id, i + 1); draw(); redraw(); } }, "→"))));
      draw();
      showMenu(e.currentTarget, menu);
    } }, "⋮");
}
