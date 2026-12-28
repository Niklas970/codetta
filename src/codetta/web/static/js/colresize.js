// Drag the line between two column headers to share their room differently. The lists' grid reads
// --w-title and friends, so a drag only has to set those. Double click: back to the usual widths.
import { h } from "./dom.js";
import { COLUMNS, columnFr, setColumnFr } from "./yours.js";

const MIN_PX = 60;
const minPx = (id) => (id === "rate" ? 150 : MIN_PX); // five stars and the + button

export function applyColumnWidths(list) {
  for (const [id] of COLUMNS) list.style.setProperty(`--w-${id}`, `${columnFr(id)}fr`);
}

export function addColumnHandles(list, head) {
  // The headers on screen, left to right (the optional columns can be in any order).
  const cells = () => COLUMNS.map(([id]) => [id, head.querySelector(`[data-col="${id}"]`)])
    .filter(([, el]) => el && el.offsetWidth).sort(([, x], [, y]) => x.offsetLeft - y.offsetLeft);

  const show = (widths) => {
    for (const [c, w] of Object.entries(widths)) list.style.setProperty(`--w-${c}`, `${w}fr`);
    return widths;
  };

  // Moves the line after column `id` by dx pixels; returns every shown column's new share.
  function measure(id) {
    const shown = cells();
    const i = shown.findIndex(([c]) => c === id);
    if (i < 0 || i + 1 >= shown.length) return null;
    // Shares follow the pixels on screen, so a column held at its smallest width doesn't jump.
    const each = shown.reduce((n, [c]) => n + columnFr(c), 0) / shown.reduce((n, [, el]) => n + el.offsetWidth, 0);
    const now = Object.fromEntries(shown.map(([c, el]) => [c, el.offsetWidth * each]));
    const [[a, left], [b, right]] = [shown[i], shown[i + 1]];
    const px = left.offsetWidth, both = px + right.offsetWidth;
    return (dx) => {
      const size = Math.max(Math.min(px + dx, both - minPx(b)), minPx(a));
      return show({ ...now, [a]: size * each, [b]: (both - size) * each });
    };
  }

  function reset() {
    setColumnFr(Object.fromEntries(COLUMNS.map(([id, , base]) => [id, base])));
    applyColumnWidths(list);
  }

  for (const [id, cell] of COLUMNS.map(([c]) => [c, head.querySelector(`[data-col="${c}"]`)])) {
    if (!cell) continue;
    const handle = h("span", { class: "col-grip", role: "separator", "aria-orientation": "vertical", tabindex: "0",
      "aria-label": "Column width", title: "Drag to resize. Double click to reset." });
    handle.addEventListener("pointerdown", (e) => {
      const move = measure(id);
      if (!move || e.button) return;
      e.preventDefault();
      handle.setPointerCapture(e.pointerId);
      let widths = null;
      const drag = (ev) => { widths = move(ev.clientX - e.clientX); };
      const end = () => {
        handle.removeEventListener("pointermove", drag);
        handle.removeEventListener("pointerup", end);
        handle.removeEventListener("pointercancel", end);
        if (widths) setColumnFr(widths);
      };
      handle.addEventListener("pointermove", drag);
      handle.addEventListener("pointerup", end);
      handle.addEventListener("pointercancel", end);
    });
    handle.addEventListener("keydown", (e) => {
      const step = { ArrowLeft: -16, ArrowRight: 16 }[e.key];
      const move = step && measure(id);
      if (!move) return;
      e.preventDefault();
      e.stopPropagation();
      setColumnFr(move(step));
    });
    handle.addEventListener("dblclick", reset);
    cell.append(handle);
  }
}
