// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 Rohn Springfield
// Data's coverage: every dataset as a row of bars on one shared time axis, one bar per period. A bar's height is the
// rows that period against the dataset's own typical (median) period, drawn at three quarters of the row (so a
// 12-rows-a-month table and a 1-row-a-month table are both readable, and a period above or below the usual shows as
// taller or shorter; the hover and the evidence give the count). A dot over a bar marks rows the catalog flags that period
// (red: rows sharing a key, amber: a required value missing); a dashed foot marks a period missing inside the
// dataset's span. Picking a bar asks Python for its evidence; the picked period is drawn across every row, so the
// same month can be compared down the chart.
//
// Drawn in the page (st.components.v2, no iframe, no library, no network). Python decides everything; this reports:
//   {type: "cell", ds, p}   a bar picked (picked again: put down)
//   {type: "open", ds}      a dataset's name picked (Python opens it)
//   {type: "clear"}         put down (Escape)
// Keyboard: the bars are one stop; arrow keys move between periods and datasets, Home and End go to a row's ends,
// Enter or Space picks, Escape puts down. On a narrow screen the chart scrolls sideways with the names held at the
// left, opening on the latest periods.

const esc = (s) =>
  String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const nonce = () => `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
const NUM = new Intl.NumberFormat("en-US");
const plural = (n, w) => `${NUM.format(n)} ${w}${n === 1 ? "" : "s"}`;

class Coverage {
  constructor(host) {
    this.host = host;
    this.el = document.createElement("div");
    this.el.className = "cv";
    this.el.innerHTML = `<p class="cv-key" aria-hidden="true"></p>
      <div class="cv-scroll"><div class="cv-grid" role="grid"></div></div>
      <div class="cv-tip" role="tooltip" hidden></div><div class="cv-none"></div>
      <div class="sr cv-say" role="status" aria-live="polite"></div>`;
    host.appendChild(this.el);
    this.keyEl = this.el.querySelector(".cv-key");
    this.scroll = this.el.querySelector(".cv-scroll");
    this.grid = this.el.querySelector(".cv-grid");
    this.tip = this.el.querySelector(".cv-tip");
    this.none = this.el.querySelector(".cv-none");
    this.live = this.el.querySelector(".cv-say");
    this.el.addEventListener("click", (e) => {
      const o = e.target.closest("[data-open]");
      if (o) return this.emit({ type: "open", ds: o.dataset.open });
      const c = e.target.closest(".cv-c");
      if (c) this.pick(c);
    });
    this.grid.addEventListener("keydown", (e) => this.key(e));
    this.grid.addEventListener("pointerover", (e) => { const c = e.target.closest(".cv-c"); if (c && e.pointerType !== "touch") this.show(c); });
    this.grid.addEventListener("pointerleave", () => this.hide());
    this.grid.addEventListener("focusin", (e) => { const c = e.target.closest(".cv-c"); if (c) this.show(c); });
    this.grid.addEventListener("focusout", () => this.hide());
    this.scrolled = false;
  }

  connect(fns) { this.fns = fns; }
  emit(ev) { if (this.fns) this.fns.setTriggerValue("action", { ...ev, nonce: nonce() }); }

  pick(c) {
    const on = c.getAttribute("aria-selected") === "true";
    this.mark(on ? null : { ds: c.dataset.ds, p: c.dataset.p });
    this.emit(on ? { type: "clear" } : { type: "cell", ds: c.dataset.ds, p: c.dataset.p });
  }

  // draw the pick at once (Python's answer follows): the bar, its row, and its period down the chart. Only what
  // changes is touched, so a chart of thousands of bars answers a pick at once.
  mark(sel) {
    const q = (s) => CSS.escape(s || "");
    this.grid.querySelectorAll('.cv-c[aria-selected="true"], .cv-c.col, .cv-row.on').forEach((c) => {
      if (c.classList.contains("cv-row")) c.classList.remove("on");
      else { c.setAttribute("aria-selected", "false"); c.classList.remove("col"); }
    });
    if (sel) {
      this.grid.querySelectorAll(`.cv-c[data-p="${q(sel.p)}"]`).forEach((c) => c.classList.add("col"));
      const c = this.grid.querySelector(`.cv-c[data-ds="${q(sel.ds)}"][data-p="${q(sel.p)}"]`);
      if (c) c.setAttribute("aria-selected", "true");
      const r = this.grid.querySelector(`.cv-row[data-ds="${q(sel.ds)}"]`);
      if (r) r.classList.add("on");
    }
    this.el.classList.toggle("has-sel", !!sel);
  }

  cells(row) { return [...row.querySelectorAll(".cv-c")]; }

  key(e) {
    const c = e.target.closest(".cv-c");
    if (!c) return;
    const row = c.closest(".cv-row");
    const rows = [...this.grid.querySelectorAll(".cv-row")];
    const here = this.cells(row);
    const i = here.indexOf(c), r = rows.indexOf(row);
    let to = null;
    if (e.key === "ArrowRight") to = here[Math.min(i + 1, here.length - 1)];
    else if (e.key === "ArrowLeft") to = here[Math.max(i - 1, 0)];
    else if (e.key === "ArrowDown" && r < rows.length - 1) to = this.cells(rows[r + 1])[i];
    else if (e.key === "ArrowUp" && r > 0) to = this.cells(rows[r - 1])[i];
    else if (e.key === "Home") to = here[0];
    else if (e.key === "End") to = here[here.length - 1];
    else if (e.key === "Enter" || e.key === " ") { e.preventDefault(); return this.pick(c); }
    else if (e.key === "Escape" && this.el.classList.contains("has-sel")) { e.preventDefault(); this.mark(null); return this.emit({ type: "clear" }); }
    if (to) { e.preventDefault(); this.rove(to); to.focus(); to.scrollIntoView({ block: "nearest", inline: "nearest" }); }
  }

  rove(on) {
    this.grid.querySelectorAll('.cv-c[tabindex="0"]').forEach((b) => { if (b !== on) b.setAttribute("tabindex", "-1"); });
    on.setAttribute("tabindex", "0");
  }

  say(c) {
    const d = this.data;
    const row = (d.rows || []).find((x) => x.name === c.dataset.ds);
    const v = (row && row.cells[c.dataset.p]) || [0, 0, 0];
    const when = d.labels[c.dataset.p] || c.dataset.p;
    const bits = [`${row ? row.title : ""} · ${when}`, plural(v[0], "row")];
    if (v[1]) bits.push(`${v[1]} share a key`);
    if (v[2]) bits.push(`${v[2]} missing a value`);
    if (!v[0] && row && row.first && c.dataset.p > row.first && c.dataset.p < row.last) bits.push("missing period");
    return bits.join(" · ");
  }

  show(c) {
    this.tip.textContent = this.say(c);
    this.tip.hidden = false;
    const a = c.getBoundingClientRect(), h = this.el.getBoundingClientRect();
    const w = this.tip.offsetWidth;
    const x = Math.min(Math.max(a.left - h.left + a.width / 2 - w / 2, 4), h.width - w - 4);
    this.tip.style.left = `${x}px`;
    this.tip.style.top = `${a.top - h.top - this.tip.offsetHeight - 6}px`;
  }

  hide() { this.tip.hidden = true; }

  update(d) {
    this.data = d;
    // what the bars are drawn from; when it is the same as last time (a pick, a re-read with nothing new), the bars
    // are left as they are and only the pick is redrawn
    const sig = JSON.stringify([d.axis, d.rows, d.untimed, d.unit]);
    if (sig !== this.sig) { this.sig = sig; this.draw(d); }
    this.after(d);
  }

  draw(d) {
    const axis = d.axis || [];
    this.el.style.setProperty("--n", Math.max(axis.length, 1));
    this.grid.setAttribute("aria-label", d.alt || "What the data covers");
    this.keyEl.innerHTML = axis.length ? `<span>Bars: rows per ${esc(d.unit)}; a typical ${esc(d.unit)} stands at three quarters</span>
      <span class="k-dup"><i></i>Rows sharing a key</span><span class="k-miss"><i></i>A required value missing</span>
      <span class="k-gap"><i></i>Missing ${esc(d.unit)}</span>` : "";
    // the time axis: a year's name where it starts, a tick each period
    const years = axis.map((p, i) => (i === 0 || p.slice(0, 4) !== axis[i - 1].slice(0, 4))
      ? `<span style="grid-column:${i + 1}">${p.slice(0, 4)}</span>` : "").join("");
    const head = `<div class="cv-row cv-axis" role="row"><span class="cv-name" role="columnheader">Dataset</span>
      <div class="cv-ticks" role="presentation">${years}</div><span class="cv-end" role="columnheader">Latest</span></div>`;
    const body = (d.rows || []).map((r) => {
      // a bar's height is its rows against the dataset's typical (median) period, which stands at three quarters of
      // the row, so a period above the usual stands taller and one below stands shorter; it never passes the row
      const vals = axis.map((p) => (r.cells[p] || [0])[0]).filter((v) => v > 0).sort((a, b) => a - b);
      const typical = vals.length ? vals[Math.floor((vals.length - 1) / 2)] : 1;
      const top = typical / 0.75;
      const cells = axis.map((p) => {
        const v = r.cells[p] || [0, 0, 0];
        const inside = r.first && p >= r.first && p <= r.last;
        const yr = p !== axis[0] && p.slice(5, 7) === "01";
        const cls = ["cv-c", v[0] ? "" : inside ? "gap" : "out", v[1] ? "dup" : v[2] ? "miss" : "",
          p === r.last ? "last" : "", yr ? "yr" : ""].filter(Boolean).join(" ");
        return `<button type="button" role="gridcell" class="${cls}" data-ds="${esc(r.name)}" data-p="${esc(p)}" tabindex="-1"
          aria-selected="false" aria-label="${esc(d.labels[p])}: ${plural(v[0], "row")}${v[1] ? `, ${v[1]} share a key` : ""}${v[2] ? `, ${v[2]} missing a value` : ""}${!v[0] && inside ? ", missing" : ""}"
          ><i style="--h:${Math.min(v[0] / top, 1).toFixed(3)}"></i></button>`;
      }).join("");
      const meta = [r.source, plural(r.total, "row"), r.feeds.length ? `feeds ${r.feeds.length}` : ""].filter(Boolean).join(" · ");
      return `<div class="cv-row${r.tone ? ` t-${esc(r.tone)}` : ""}" role="row" data-ds="${esc(r.name)}">
        <button type="button" class="cv-name" role="rowheader" data-open="${esc(r.name)}" title="Open ${esc(r.title)}">
          <b>${esc(r.title)}</b><small>${esc(meta)}</small>${r.status ? `<em>${esc(r.status)}</em>` : ""}</button>
        <div class="cv-cells">${cells}</div>
        <span class="cv-end">${r.last ? esc(d.labels[r.last]) : "—"}</span></div>`;
    }).join("");
    const focused = this.grid.contains(document.activeElement) && document.activeElement.closest(".cv-c");
    this.was = focused ? { ds: focused.dataset.ds, p: focused.dataset.p } : null;
    this.grid.innerHTML = head + body;
    this.el.classList.add("drawn");
    this.none.innerHTML = (d.untimed || []).length
      ? `<p>No time column, so not on the chart: ${(d.untimed || []).map((u) => `<button type="button" data-open="${esc(u.name)}">${esc(u.title)} <span>${plural(u.total, "row")}</span></button>`).join("")}</p>` : "";
  }

  after(d) {
    const was = this.was;
    this.was = null;
    const sel = d.selected && d.selected.ds ? d.selected : null;
    this.mark(sel);
    const find = (s) => s && this.grid.querySelector(`.cv-c[data-ds="${CSS.escape(s.ds)}"][data-p="${CSS.escape(s.p || "")}"]`);
    const home = find(was) || find(sel) || this.grid.querySelector(".cv-row:not(.cv-axis) .cv-c.last") || this.grid.querySelector(".cv-c");
    if (home && (was || !this.grid.querySelector('.cv-c[tabindex="0"]'))) { this.rove(home); if (was) home.focus({ preventScroll: true }); }
    // a narrow screen opens on the latest periods (once; after that the reader's own scroll is kept)
    if (!this.scrolled && this.scroll.scrollWidth > this.scroll.clientWidth) {
      const target = find(sel);
      this.scroll.scrollLeft = target ? target.offsetLeft - this.scroll.clientWidth / 2 : this.scroll.scrollWidth;
      this.scrolled = true;
    }
    if (sel) {
      const row = (d.rows || []).find((x) => x.name === sel.ds);
      if (row) this.live.textContent = `Picked ${row.title}, ${d.labels[sel.p] || ""}`;
    }
  }
}

export default function (component) {
  const { data, parentElement, setTriggerValue } = component;
  let c = parentElement.__lystCoverage;
  if (!c) { c = new Coverage(parentElement); parentElement.__lystCoverage = c; }
  c.connect({ setTriggerValue });
  if (data) c.update(data);
  return () => { window.setTimeout(() => { if (!c.el.isConnected) delete parentElement.__lystCoverage; }, 0); };
}
