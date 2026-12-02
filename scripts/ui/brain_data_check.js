// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (C) 2026 Rohn Springfield
// Repeatable interaction checks for Brain's field and Data's coverage chart.
//
// Usage: node scripts/ui/brain_data_check.js <out-dir>                 component checks only (no app needed)
//        BASE=http://localhost:8501 LYST_HOME=<home> node scripts/ui/brain_data_check.js <out-dir>
//                                                                      ...and the same checks on the running demo
// Needs node with playwright on NODE_PATH. Writes report.json, screenshots and (with BASE) trace-brain.zip and
// trace-data.zip (open with `npx playwright show-trace`). Exits 1 when a check fails.
//
// Part 1 mounts each component alone in a page (the page's design tokens, no Streamlit) and drives it: a thing keeps
// its place across updates, a change ripples and is announced, a pick survives an update, a picked thing that goes
// keeps its place as an outline, dense and sparse data draw, reduced motion turns the ripple off; on the chart, a bar
// pick reports its dataset and period, the keyboard moves through the grid, focus survives an update, and a pick of
// something gone draws nothing picked. With BEFORE_FIELD=<old field.js> it also times the old field on the same data.
// Part 2 drives the demo: Brain keeps the picked thing through its own re-reads and marks a new version of Monthly P&L
// as it lands (the event re-ingests the P&L with one more month); Data's picked bar reconciles to its records.
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const OUT = process.argv[2] || 'var/brain-data-check';
const ROOT = path.resolve(__dirname, '..', '..');
const UI = path.join(ROOT, 'src', 'lyst', 'ui');
const read = (p) => fs.readFileSync(p, 'utf8');
const results = [];
const check = (name, ok, detail = '') => { results.push({ name, ok: !!ok, detail }); console.log(ok ? 'ok  ' : 'FAIL', name, detail); };

function tokens() {
  // the light theme's tokens, as the app writes them (lyst.ui.tokens.css); a fallback keeps the check standalone
  const f = process.env.TOKENS_CSS;
  return f && fs.existsSync(f) ? read(f) : ':root{--lyst-info:#0b5cad;--lyst-accent:#0b6b64;--lyst-raised:#fff;--lyst-surface:#f5f6f8}';
}

async function mount(page, js, css, width = 900) {
  await page.setContent(`<!doctype html><html><head><style>${tokens()}\nbody{margin:16px;font:14px system-ui;background:var(--lyst-surface,#f5f6f8)}\n${css}</style></head>
    <body><div id="host" style="width:${width}px"></div></body></html>`);
  await page.addScriptTag({ type: 'module', content: js.replace('export default function', 'window.__mount = function')
    + '\nwindow.__events=[];window.__draw=(data)=>window.__mount({data,parentElement:document.getElementById("host"),setTriggerValue:(k,v)=>window.__events.push(v)});' });
  await page.waitForFunction(() => !!window.__draw);
}

// -- synthetic data ------------------------------------------------------------------------------------------------
const KINDS = ['metric', 'dataset', 'term', 'document', 'memory', 'analysis'];
function knowledge(n, { extra = [], at = {}, selected = null, gone = [] } = {}) {
  const nodes = [];
  for (let i = 0; i < n; i++) {
    const kind = KINDS[i % KINDS.length];
    const id = `${kind}:t${i}`;
    nodes.push({ id, kind, label: `Thing ${i}`, short: `Thing ${i}`, kindLabel: kind, degree: (i * 7) % 9, at: at[id] || '2026-12-01T10:00:00Z',
                 changed: !!at[id], change: at[id] ? 'v2 loaded' : undefined, label_always: i < 8 });
  }
  extra.forEach((x) => nodes.push({ kindLabel: x.kind, degree: 0, at: x.at || '', short: x.label, ...x }));
  gone.forEach((x) => nodes.push({ ...x, gone: true, kindLabel: x.kind, degree: 0, short: x.label }));
  const links = [];
  for (let i = 1; i < Math.min(n, 120); i++) links.push({ source: nodes[i].id, target: nodes[(i * 5) % i].id, rel: 'reads' });
  const kinds = [...new Set(nodes.map((x) => x.kind))];
  return { nodes, links, selected, collection: 'all', hits: [], alt: 'test', hint: '', key: [{ mark: 'size', text: 'Larger: connected to more' }],
           collections: [{ id: 'all', label: 'Everything', count: nodes.length }, ...kinds.map((k) => ({ id: k, label: k, count: nodes.filter((x) => x.kind === k).length }))] };
}
function coverage(datasets, periods, { selected = null, groups = [] } = {}) {
  const axis = [];
  for (let i = 0; i < periods; i++) { const y = 2020 + Math.floor(i / 12), m = (i % 12) + 1; axis.push(`${y}-${String(m).padStart(2, '0')}-01`); }
  const rows = [];
  for (let r = 0; r < datasets; r++) {
    const cells = {};
    axis.forEach((p, i) => { if (!(r % 7 === 3 && i % 11 === 5)) cells[p] = [10 + ((r + i) % 5), i % 17 === 4 ? 2 : 0, i % 23 === 9 ? 1 : 0]; });
    const have = axis.filter((p) => cells[p]);
    rows.push({ name: `ds${r}`, title: `Dataset ${r}`, source: 'Files', total: 999, cells, undated: 0, first: have[0], last: have[have.length - 1],
                gaps: [], feeds: r % 2 ? ['Revenue'] : [], tone: r % 9 === 2 ? 'bad' : '', status: r % 9 === 2 ? '1 to fix' : '', flagged: 0 });
  }
  return { grain: 'month', axis, labels: Object.fromEntries(axis.map((p) => [p, p.slice(0, 7)])), rows, groups, read: '', selected,
           unit: 'month', filters: [], alt: 'test' };
}

// One update's cost to the screen: from handing the component its data to the frame after it is painted, updates spaced
// apart as the page's own re-reads are (seconds apart; 60 ms here). The median of `runs`.
async function timeUpdates(page, make, runs = 7) {
  return page.evaluate(async ({ src, runs }) => {
    const make = eval(src);  // eslint-disable-line no-eval
    const t = [];
    window.__draw(make(-1));
    await new Promise((r) => setTimeout(r, 300));
    for (let i = 0; i < runs; i++) {
      const d = make(i);
      const t0 = performance.now();
      window.__draw(d);
      await new Promise((r) => requestAnimationFrame(() => setTimeout(r, 0)));
      t.push(performance.now() - t0);
      await new Promise((r) => setTimeout(r, 60));
    }
    t.sort((a, b) => a - b);
    return { median: +t[Math.floor(t.length / 2)].toFixed(1), max: +t[t.length - 1].toFixed(1) };
  }, { src: make, runs });
}

async function brainChecks(browser) {
  const js = read(path.join(UI, 'brain_component', 'field.js'));
  const css = read(path.join(UI, 'brain_component', 'field.css'));
  const page = await browser.newPage({ viewport: { width: 960, height: 800 } });
  await mount(page, js, css);
  const pos = () => page.evaluate(() => Object.fromEntries([...document.querySelectorAll('.k-n:not(.off)')].map((b) => [b.dataset.id, [parseFloat(b.style.left), parseFloat(b.style.top)]])));

  await page.evaluate((d) => window.__draw(d), knowledge(30));
  await page.waitForTimeout(400);
  const before = await pos();
  // a new thing in one collection and a new version of another: nothing else moves; both ripple and are announced
  const changed = 'dataset:t1';
  await page.evaluate((d) => window.__draw(d), knowledge(30, { at: { [changed]: '2026-12-02T14:00:00Z' }, extra: [{ id: 'metric:new', kind: 'metric', label: 'Brand new', at: '2026-12-02T14:00:01Z', changed: true, change: 'definition approved' }] }));
  await page.waitForTimeout(100);
  const after = await pos();
  const moved = Object.keys(before).filter((id) => Math.hypot(before[id][0] - after[id][0], before[id][1] - after[id][1]) > 0.5);
  check('brain: things keep their place when one is added and one changes', moved.length === 0, moved.length ? `moved: ${moved.join(', ')}` : '30 of 30 still');
  const rippled = await page.evaluate(() => [...document.querySelectorAll('.k-n.pulse')].map((b) => b.dataset.id).sort());
  check('brain: the changed and the new thing ripple, nothing else', JSON.stringify(rippled) === JSON.stringify([changed, 'metric:new'].sort()), rippled.join(', '));
  const said = await page.textContent('.k-say');
  check('brain: the change is announced', /Thing 1 changed: v2 loaded/.test(said) && /Brand new changed/.test(said), said);
  const marked = await page.evaluate(() => [...document.querySelectorAll('.k-n.chg')].map((b) => b.dataset.id).sort());
  check('brain: changed things carry the change mark', marked.includes(changed) && marked.includes('metric:new'), marked.join(', '));
  await page.screenshot({ path: `${OUT}/field-change.png` });

  // the first draw is not a change
  const fresh = await browser.newPage({ viewport: { width: 960, height: 800 } });
  await mount(fresh, js, css);
  await fresh.evaluate((d) => window.__draw(d), knowledge(30, { at: { [changed]: '2026-12-02T14:00:00Z' } }));
  check('brain: opening the page is not a change (no ripple on the first draw)', (await fresh.$$('.k-n.pulse')).length === 0);
  await fresh.close();

  // a pick survives an update; a picked thing that goes keeps its place, outlined, still picked
  const sel = 'metric:t6';
  await page.evaluate((d) => window.__draw(d), knowledge(30, { selected: sel }));
  const at1 = (await pos())[sel];
  await page.evaluate((d) => window.__draw(d), knowledge(30, { selected: sel, at: { 'term:t2': '2026-12-02T15:00:00Z' } }));
  check('brain: a pick survives an update', await page.getAttribute(`.k-n[data-id="${sel}"]`, 'aria-pressed') === 'true');
  const without = knowledge(30, { selected: sel });
  const goneNode = without.nodes.find((x) => x.id === sel);
  without.nodes = without.nodes.filter((x) => x.id !== sel);
  without.nodes.push({ ...goneNode, gone: true });
  await page.evaluate((d) => window.__draw(d), without);
  const g = await page.evaluate((id) => { const b = document.querySelector(`.k-n[data-id="${id}"]`); return b && { cls: b.className, pressed: b.getAttribute('aria-pressed'), x: parseFloat(b.style.left), y: parseFloat(b.style.top) }; }, sel);
  check('brain: a picked thing that goes stays picked, outlined, in its place', g && /gone/.test(g.cls) && g.pressed === 'true' && Math.hypot(g.x - at1[0], g.y - at1[1]) < 0.5, JSON.stringify(g));
  await page.screenshot({ path: `${OUT}/field-gone.png` });

  // sparse and dense
  await page.evaluate((d) => window.__draw(d), knowledge(1));
  check('brain: one thing alone draws', (await page.$$('.k-n:not(.off)')).length === 1);
  // the routine re-read (nothing changed) and the one where a change lands (a ripple starts)
  const quiet = `(() => { const KINDS=${JSON.stringify(KINDS)}; return (i) => (${knowledge.toString()})(400, {}); })()`;
  const landing = `(() => { const KINDS=${JSON.stringify(KINDS)}; return (i) => (${knowledge.toString()})(400, { at: { 'metric:t0': '2026-12-02T1' + i + ':00:00Z' } }); })()`;
  const tNew = await timeUpdates(page, quiet);
  const tLand = await timeUpdates(page, landing);
  const inField = await page.evaluate(() => { const f = document.querySelector('.k-field').getBoundingClientRect(); return [...document.querySelectorAll('.k-n:not(.off) i')].every((i) => { const r = i.getBoundingClientRect(); return r.left >= f.left - 1 && r.right <= f.right + 1 && r.top >= f.top - 1 && r.bottom <= f.bottom + 1; }); });
  check('brain: 400 things draw inside the field', inField, `re-read median ${tNew.median} ms; with a change landing ${tLand.median} ms`);
  check('brain: a change landing on 400 things stays under one long task (50 ms)', tLand.median < 50, `${tLand.median} ms`);
  await page.screenshot({ path: `${OUT}/field-dense.png` });
  const timing = { field_new: tNew, field_new_change: tLand };
  if (process.env.BEFORE_FIELD && fs.existsSync(process.env.BEFORE_FIELD)) {
    const old = await browser.newPage({ viewport: { width: 960, height: 800 } });
    await mount(old, read(process.env.BEFORE_FIELD), read(process.env.BEFORE_FIELD.replace(/\.js$/, '.css')));
    timing.field_before = await timeUpdates(old, quiet);
    await old.close();
    check('brain: a re-read of 400 things costs no more than before (within half a frame)', tNew.median <= timing.field_before.median + 8,
          `before ${timing.field_before.median} ms, after ${tNew.median} ms`);
  }
  await page.close();

  // reduced motion: no ripple, no line drawing; the change mark stays
  const rm = await browser.newContext({ reducedMotion: 'reduce', viewport: { width: 960, height: 800 } });
  const rp = await rm.newPage();
  await mount(rp, js, css);
  await rp.evaluate((d) => window.__draw(d), knowledge(12));
  await rp.evaluate((d) => window.__draw(d), knowledge(12, { at: { 'dataset:t1': '2026-12-02T14:00:00Z' } }));
  const ripple = await rp.evaluate(() => getComputedStyle(document.querySelector('.k-n.pulse i'), '::before').display);
  const mark = await rp.evaluate(() => getComputedStyle(document.querySelector('.k-n.chg i'), '::after').display);
  check('brain: reduced motion turns the ripple off and keeps the change mark', ripple === 'none' && mark !== 'none', `ripple ${ripple}, mark ${mark}`);
  await rm.close();
  return timing;
}

async function coverageChecks(browser) {
  const js = read(path.join(UI, 'data_component', 'coverage.js'));
  const css = read(path.join(UI, 'data_component', 'coverage.css'));
  const page = await browser.newPage({ viewport: { width: 1200, height: 900 } });
  await mount(page, js, css, 1100);
  await page.evaluate((d) => window.__draw(d), coverage(4, 33));
  await page.click('.cv-c[data-ds="ds2"][data-p="2022-03-01"]');
  const ev = await page.evaluate(() => window.__events.at(-1));
  check('data: picking a bar reports its dataset and period', ev && ev.type === 'cell' && ev.ds === 'ds2' && ev.p === '2022-03-01', JSON.stringify(ev));
  const col = await page.$$eval('.cv-c.col', (els) => els.length);
  check('data: the picked period is drawn down every row', col === 4, `${col} of 4`);
  // focus survives an update; arrows move through the grid; Enter picks
  await page.focus('.cv-c[data-ds="ds2"][data-p="2022-03-01"]');
  await page.keyboard.press('ArrowRight');
  await page.keyboard.press('ArrowDown');
  await page.evaluate((d) => window.__draw(d), coverage(4, 33, { selected: { ds: 'ds2', p: '2022-03-01' } }));
  const focused = await page.evaluate(() => { const a = document.activeElement; return a && `${a.dataset.ds} ${a.dataset.p}`; });
  check('data: arrow keys move through the grid and focus survives an update', focused === 'ds3 2022-04-01', focused);
  check('data: a pick survives an update', await page.getAttribute('.cv-c[data-ds="ds2"][data-p="2022-03-01"]', 'aria-selected') === 'true');
  await page.keyboard.press('Enter');
  const ev2 = await page.evaluate(() => window.__events.at(-1));
  check('data: Enter picks the focused bar', ev2.type === 'cell' && ev2.ds === 'ds3' && ev2.p === '2022-04-01', JSON.stringify(ev2));
  await page.keyboard.press('Escape');
  check('data: Escape puts the pick down', (await page.evaluate(() => window.__events.at(-1))).type === 'clear');
  await page.evaluate((d) => window.__draw(d), coverage(4, 33, { selected: { ds: 'gone', p: '2022-03-01' } }));
  check('data: a pick of something gone draws nothing picked', (await page.$$('.cv-c[aria-selected="true"]')).length === 0);
  const meta = { name: 'u', title: 'Metadata', source: 'Files', total: 119, columns: 16, key: ['image_id'], missing: ['total_objects'],
                 by: 'split', options: ['split', 'bottle_count'], values: [['train', 95, 0, 2], ['val', 24, 0, 1]],
                 labels: { train: 'train', val: 'val' }, feeds: [], tone: '', status: '', dup: 0, miss: 3 };
  await page.evaluate((d) => window.__draw(d), coverage(1, 2, { groups: [meta] }));
  check('data: one dataset over two months draws, and one with no dates is shown by its main category',
        (await page.$$('.cv-c')).length === 2 && (await page.$$('.cv-g')).length === 2 && /Metadata/.test(await page.textContent('.cv-groups')));
  await page.evaluate((d) => window.__draw(d), coverage(0, 0, { groups: [meta], selected: { ds: 'u', p: 'val' } }));
  check('data: with no dated dataset the time grid is hidden and the overview stands alone',
        await page.isHidden('.cv-scroll') && await page.getAttribute('.cv-g[data-p="val"]', 'aria-selected') === 'true');
  await page.click('.cv-g[data-p="train"]');
  const gev = await page.evaluate(() => window.__events.at(-1));
  check('data: a group bar picks its group', gev.type === 'cell' && gev.ds === 'u' && gev.p === 'train', JSON.stringify(gev));
  await page.selectOption('select[data-by="u"]', 'bottle_count');
  const bev = await page.evaluate(() => window.__events.at(-1));
  check('data: another category regroups the overview', bev.type === 'by' && bev.col === 'bottle_count', JSON.stringify(bev));
  const dense = `(i) => (${coverage.toString()})(60, 60, { selected: { ds: 'ds' + Math.max(i, 0), p: '2022-01-01' } })`;
  const t = await timeUpdates(page, dense);
  check('data: 60 datasets over 60 months (past 60 the chart goes by quarter) draw, and a new pick lands within 100 ms', (await page.$$('.cv-c')).length === 3600 && t.median < 100,
        `update median ${t.median} ms, max ${t.max} ms`);
  await page.screenshot({ path: `${OUT}/coverage-dense.png` });
  await page.close();
  // narrow: the chart scrolls sideways, names held, opening on the latest periods
  const phone = await browser.newPage({ viewport: { width: 390, height: 844 } });
  await mount(phone, js, css, 358);
  await phone.evaluate((d) => window.__draw(d), coverage(4, 33));
  const sc = await phone.evaluate(() => { const s = document.querySelector('.cv-scroll'); return { left: s.scrollLeft, max: s.scrollWidth - s.clientWidth }; });
  check('data (phone): the chart opens on the latest periods', sc.max > 0 && sc.left >= sc.max - 2, JSON.stringify(sc));
  const w = await phone.evaluate(() => document.querySelector('.cv-c').getBoundingClientRect().width);
  check('data (phone): bars are wide enough to pick', w >= 20, `${w.toFixed(1)} px`);
  await phone.screenshot({ path: `${OUT}/coverage-phone.png` });
  await phone.close();
  return { coverage_dense: t };
}

// -- part 2: the demo ------------------------------------------------------------------------------------------------
async function newVersion(home) {
  // the replayed event: Monthly P&L gets one more month (a new version), through the engine's own upload
  const run = JSON.parse(read(path.join(home, 'lyst.run.json')));
  const H = { Authorization: `Bearer ${read(path.join(home, 'dev-token')).trim()}` };
  const api = `http://127.0.0.1:${run.api_port}/v1/workspaces/northwind`;
  const r = await (await fetch(`${api}/query`, { method: 'POST', headers: { ...H, 'Content-Type': 'application/json' }, body: JSON.stringify({ sql: 'SELECT * FROM "pnl" ORDER BY month', max_rows: 10000 }) })).json();
  const m = r.columns.indexOf('month');
  const last = r.rows.map((x) => String(x[m]).slice(0, 10)).sort().at(-1);
  const d = new Date(`${last}T00:00:00Z`); d.setUTCMonth(d.getUTCMonth() + 1);
  const next = d.toISOString().slice(0, 10);
  const add = r.rows.filter((x) => String(x[m]).startsWith(last)).map((x) => x.map((v, i) => (i === m ? next : typeof v === 'number' ? +(v * 1.03).toFixed(2) : v)));
  const csv = [r.columns, ...r.rows, ...add].map((row) => row.map((v) => (v == null ? '' : /[",\n]/.test(String(v)) ? `"${String(v).replace(/"/g, '""')}"` : v)).join(',')).join('\n');
  const form = new FormData();
  form.append('name', 'pnl');
  form.append('file', new Blob([csv], { type: 'text/csv' }), 'pnl.csv');
  const out = await (await fetch(`${api}/datasets`, { method: 'POST', headers: H, body: form })).json();
  return { ...out, month: next };
}

async function settle(page) {
  await page.waitForFunction(() => !document.querySelector('[data-testid="stStatusWidget"]'), null, { timeout: 30000 }).catch(() => {});
  await page.waitForTimeout(600);
}

async function longTasks(page) {
  return page.evaluate(() => (window.__long || []).reduce((a, x) => ({ n: a.n + 1, ms: a.ms + x }), { n: 0, ms: 0 }));
}
const LONG = 'window.__long=[];new PerformanceObserver((l)=>l.getEntries().forEach((e)=>window.__long.push(e.duration))).observe({type:"longtask",buffered:true});';

async function demoChecks(browser, base, home) {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
  await ctx.addInitScript(LONG);
  await ctx.tracing.start({ screenshots: true, snapshots: true, title: 'Brain: a new version lands while a thing is picked' });
  const page = await ctx.newPage();
  await page.goto(`${base}/brain`);
  await page.waitForSelector('.k-n');
  await settle(page);
  await page.click('.k-n[data-id="metric:operating_margin"]');
  await settle(page);
  check('demo brain: picking opens its panel', await page.isVisible('.st-key-brain_essence'));
  const t0 = Date.now();
  const ev = await newVersion(home);
  // the field re-reads on its own; wait for the mark on Monthly P&L without touching the page
  const seen = await page.waitForSelector('.k-n.chg[data-id="dataset:pnl"]', { timeout: 45000 }).then(() => true).catch(() => false);
  check('demo brain: the new version of Monthly P&L is marked as it lands, untouched', seen, `${ev.rows} rows, v${ev.version}, seen after ${((Date.now() - t0) / 1000).toFixed(0)} s`);
  check('demo brain: the pick survives the re-read', await page.getAttribute('.k-n[data-id="metric:operating_margin"]', 'aria-pressed') === 'true'
        && await page.isVisible('.st-key-brain_essence'));
  await page.click('.k-n[data-id="dataset:pnl"]');
  await settle(page);
  const panel = await page.textContent('.st-key-brain_essence');
  const want = `v${ev.version} loaded`;
  check('demo brain: the panel states the change the engine recorded', panel.includes(want) && panel.includes(`${ev.rows.toLocaleString('en-US')} rows`), panel.replace(/\s+/g, ' ').slice(0, 160));
  await page.screenshot({ path: `${OUT}/demo-brain.png` });
  const lt = await longTasks(page);
  await ctx.tracing.stop({ path: `${OUT}/trace-brain.zip` });
  await ctx.close();

  const dctx = await browser.newContext({ viewport: { width: 1440, height: 1000 } });
  await dctx.addInitScript(LONG);
  await dctx.tracing.start({ screenshots: true, snapshots: true, title: 'Data: a bar down to its records' });
  const dp = await dctx.newPage();
  await dp.goto(`${base}/data`);
  await dp.waitForSelector('.cv-c');
  await settle(dp);
  const cell = `.cv-c[data-ds="pnl"][data-p="${ev.month}"]`;
  const label = await dp.getAttribute(cell, 'aria-label');
  const n = +(label.match(/([\d,]+) rows?/) || [0, '0'])[1].replace(/,/g, '');
  await dp.click(cell);
  await dp.waitForSelector('.st-key-cov_ev');
  await settle(dp);
  const tally = await dp.textContent('.lyst-ev-tally');
  check('demo data: the picked bar reconciles to its records', tally.includes(`${n} rows`) && /match the bar/.test(tally), `bar ${n}, evidence "${tally.trim()}"`);
  const chips = await dp.textContent('.lyst-ev-chips');
  check('demo data: dataset, time range and unit are shown', /Monthly P&L/.test(chips) && /rows per month/.test(chips) && /month: 1–/.test(chips), chips.trim());
  await dp.screenshot({ path: `${OUT}/demo-data.png`, fullPage: true });
  // leave for Brain and come back through the app's own links: the pick is where it was
  const link = (to) => dp.locator(`a[href$="/${to}"]`).first();
  await link('brain').click();
  await dp.waitForSelector('.k-n');
  await settle(dp);
  await link('data').click();
  await dp.waitForSelector('.cv-c');
  await settle(dp);
  const kept = await dp.getAttribute(cell, 'aria-selected');
  check('demo data: the pick is kept when you leave and come back', kept === 'true' && await dp.isVisible('.st-key-cov_ev'), `selected=${kept} url=${dp.url()}`);
  const dl = await longTasks(dp);
  await dctx.tracing.stop({ path: `${OUT}/trace-data.zip` });
  await dctx.close();
  return { brain_long_tasks: lt, data_long_tasks: dl };
}

(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const browser = await chromium.launch();
  const timing = { ...(await brainChecks(browser)), ...(await coverageChecks(browser)) };
  if (process.env.BASE && process.env.LYST_HOME) Object.assign(timing, await demoChecks(browser, process.env.BASE, process.env.LYST_HOME));
  await browser.close();
  fs.writeFileSync(`${OUT}/report.json`, JSON.stringify({ results, timing }, null, 2));
  console.log(JSON.stringify(timing));
  process.exit(results.every((r) => r.ok) ? 0 : 1);
})();
