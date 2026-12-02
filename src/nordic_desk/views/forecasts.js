// Forecasts page: one stock and amount drive every section. No statistics here: the script picks precomputed sets,
// scales per-euro values by the amount, and draws charts at their measured width.
(function () {
  const D = JSON.parse(document.getElementById("fc-data").textContent);
  const MINUS = "−", THIN = " ";  // narrow no-break space: amounts never wrap
  const BUY = ["pullback", "steady"], WAIT = ["stretched", "wait_down", "wait_mixed"];
  const LABEL = { pullback: "Good entry · pullback", steady: "Good entry · steady", stretched: "Stretched",
    wait_down: "Wait · trend down", wait_mixed: "Wait · no clear trend" };
  const TONE = { pullback: "t-helps", steady: "t-helps", stretched: "t-str", wait_down: "t-against", wait_mixed: "t-against" };
  const $ = id => document.getElementById(id);
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  const sg = (x, d) => (x > 0 ? "+" : x < 0 ? MINUS : "") + Math.abs(x).toFixed(d);
  const pc = (x, d = 1, sign = true) => x == null ? "–" : (sign ? sg(x * 100, d) : Math.abs(x * 100).toFixed(d)) + "%";
  const grp = n => String(Math.round(Math.abs(n))).replace(/\B(?=(\d{3})+(?!\d))/g, THIN);
  const eur = (x, sign = false) => (x < 0 ? MINUS : sign && x > 0 ? "+" : "") + "€" + grp(x);
  const plural = (n, w) => `${n} ${w}${n === 1 ? "" : "s"}`;
  const tagCls = r => ({ "helps": "t-helps", "works against": "t-against", "no clear edge": "t-noedge", "too few": "t-few",
    "consistent with the pooled reading": "t-consistent", "too noisy to trust alone": "t-noisy" })[r] || "t-noedge";
  const names = Object.fromEntries(D.subjects.map(s => [s.ticker, s.name]));
  names.SPY = "S&P 500";

  // state, kept in the URL hash so a reload or a link returns to the same view
  const h = new URLSearchParams(location.hash.slice(1));
  const first = (D.subjects.find(s => s.groups[0] === "held") || D.subjects[0] || { ticker: "SPY" }).ticker;
  const wanted = h.get("t");
  const st = { t: Object.prototype.hasOwnProperty.call(names, wanted) ? wanted : first, a: +h.get("a") || +$("fc-amount").value,
    hz: ["63", "126", "252"].includes(h.get("h")) ? h.get("h") : "126", k: ["3", "6", "12"].includes(h.get("k")) ? h.get("k") : "6",
    scope: h.get("s") === "one" ? "one" : "all", o: h.has("o") ? h.get("o").split(",").filter(Boolean) : null };
  $("fc-amount").value = st.a || "";
  const secs = [...document.querySelectorAll("details.sec")];
  const save = () => history.replaceState(null, "", "#" + new URLSearchParams({ t: st.t, a: st.a || "", h: st.hz, k: st.k, s: st.scope,
    o: secs.filter(d => d.open).map(d => d.id).join(",") }));
  if (st.o) secs.forEach(d => { d.open = st.o.includes(d.id); });
  const amountOk = () => st.a > 0 && st.a <= 1e7;

  function summary() {
    const t = st.t, name = esc(names[t] || t), today = (D.today || {})[t], g = today && today.group;
    const per = g && ((D.scorecard["126"].per_stock[t] || {})[g]), pooled = g && D.scorecard["126"].groups[g];
    const head = t === "SPY" ? `<p class="now">${name}: the yardstick every signal is compared with.</p>`
      : g ? `<p class="now">${name} today: <span class="tag ${TONE[g]}">${LABEL[g]}</span></p>`
      : `<p class="now">${name}: no verdict today (not enough price history).</p>`;
    let f1;
    if (t === "SPY" || !g) f1 = `<div><h3>Its signal before</h3><p>${t === "SPY" ? "Not scored against itself." : "Nothing to score yet."}</p></div>`;
    else if (!per) f1 = `<div><h3>Its signal before</h3><p>No past ${LABEL[g]} months for this stock.${pooled ? ` Across all stocks: ${pc(pooled.mean)} vs SPY at 6 m, ${esc(pooled.reading)}.` : ""}</p></div>`;
    else f1 = `<div><h3>When it said ${LABEL[g]} before</h3><p class="big">${pc(per.mean)} <span class="fine">vs SPY, 6 m</span></p>` +
      `<p>Average of ${plural(per.n_months, "month")} since ${esc(per.since)}; ahead of SPY ${pc(per.beat, 0, false)} of the time. <span class="tag ${tagCls(per.reading)}">${esc(per.reading)}</span></p></div>`;
    const e = (D.expected || {})[t], anc = D.anchor;
    const f0 = e ? `<div><h3>Expected return, 12 m</h3><p class="big">${pc(e.combined)} <span class="fine">combined</span></p>` +
        `<p>Market anchor ${pc(e.anchor)}${e.analyst != null ? `, analyst ${pc(e.analyst, 0)}` : ""}${e.signal != null ? `, signal ${pc(e.signal)}` : ""}. ` +
        `${e.pieces ? "Pulled halfway to the anchor." : "Anchor only: nothing stock-specific to add."} <a href="#expected">How</a></p></div>`
      : t === "SPY" && anc ? `<div><h3>Expected return, 12 m</h3><p class="big">${pc(anc.rate)} <span class="fine">a year, ${esc(anc.from)}–${esc(anc.to)}</span></p><p>SPY's own past return: the anchor for every stock.</p></div>`
      : `<div><h3>Expected return, 12 m</h3><p>Not available for this stock.</p></div>`;
    const vs = ((D.volsize || {})[t] || {}).now;
    const rec = ((D.volsize || {})[t] || {})["6"];
    const record = !rec ? "" : rec.held_back ? ` On this stock it beat the lump ${pc(rec.beat_lump, 0, false)} of the ${rec.held_back} times it held back.` : " It never held back on this stock before.";
    const hint = !vs ? "" : vs.first < 1
      ? ` Jumpy now: volatility ${pc(vs.current, 0, false)} against a usual ${pc(vs.usual, 0, false)}; a rule of thumb would put about ${pc(vs.first, 0, false)} in now${amountOk() ? ` (${eur(vs.first * st.a)})` : ""} and the rest over the next months.${record}`
      : " Volatility is close to usual: the rule would buy it all now.";
    const r = (D.lump[t] || {})["6"];
    const f2 = !r ? `<div><h3>Lump now or spread over 6 m</h3><p>Not enough price history.</p></div>`
      : `<div><h3>Lump now or spread over 6 m</h3><p class="big">${pc(r.lump_ahead, 0, false)} <span class="fine">lump ahead</span></p>` +
        `<p>Of ${plural(r.starts, "past start")}.${amountOk() ? ` Median difference ${eur(r.median_diff * st.a, true)} on ${eur(st.a)}.` : ""}${hint}</p></div>`;
    const row = D.targets.rows.find(x => x.ticker === t);
    const f3 = !row ? `<div><h3>Analyst target</h3><p>No analyst target: Yahoo has none for it, or it is not an Ideas card yet.</p></div>`
      : `<div><h3>Analyst target, made realistic</h3><p class="big">${pc(row.realistic, 0)} <span class="fine">realistic upside</span></p>` +
        `<p>Analysts imply ${pc(row.upside, 0)}; ${D.targets.rates.n_checked >= 30 ? "the desk's own record" : "a published study"} says targets run about ${pc(D.targets.rates.overshoot, 0, false)} high.</p></div>`;
    $("fc-summary").innerHTML = head + `<div class="facts">${f0}${f1}${f2}${f3}</div>` +
      (amountOk() ? "" : `<p class="fine">Enter an amount between €1 and €${grp(1e7)} to see euros.</p>`);
  }

  const sub = t => D.subjects.find(x => x.ticker === t);
  const pathOf = (v, w, h, pad = 2) => { const lo = Math.min(...v), hi = Math.max(...v), span = (hi - lo) || 1;
    return v.map((x, i) => (i ? "L" : "M") + (pad + i * (w - 2 * pad) / (v.length - 1)).toFixed(1) + "," + (h - pad - (x - lo) / span * (h - 2 * pad)).toFixed(1)).join(" "); };

  // the hero's year line and the key figure on each section's summary row: formatting of numbers computed in Python
  function heroExtras() {
    const x = sub(st.t), box = $("fc-spark");
    if (x && x.hist && x.hist.v.length > 8) { const v = x.hist.v.slice(-53), down = v[v.length - 1] < v[0];
      box.className = "hero-spark" + (down ? " down" : ""); box.innerHTML = `<svg viewBox="0 0 240 90" preserveAspectRatio="none"><path d="${pathOf(v, 240, 90, 4)}"/></svg>`; }
    else { box.innerHTML = ""; }
    const set = (id, txt, cls) => { const e = $("sk-" + id); if (e) { e.textContent = txt; e.className = "sk" + (cls ? " " + cls : ""); } };
    const e = (D.expected || {})[st.t], today = (D.today || {})[st.t], r = (D.lump[st.t] || {})["6"], row = D.targets.rows.find(y => y.ticker === st.t);
    set("expected", e ? `${st.t} ${pc(e.combined)}` : D.anchor ? `SPY anchor ${pc(D.anchor.rate)} a year` : "–", e ? (e.combined >= 0 ? "up" : "down") : "");
    set("scorecard", today ? LABEL[today.group] : "no verdict", today && BUY.includes(today.group) ? "up" : today && WAIT.includes(today.group) ? "down" : "");
    set("lump", r ? `lump ahead ${pc(r.lump_ahead, 0, false)}` : "not enough history");
    set("targets", row ? `realistic ${pc(row.realistic, 0)}` : "no target");
  }

  function forest(el, rows, ext, good, cur) {
    const W = Math.max(280, el.clientWidth), labW = Math.min(190, W * 0.42), R = W - 12, rowH = 40, top = 26, H = top + rows.length * rowH + 8;
    const X = v => labW + (R - labW) * (v + ext) / (2 * ext);
    let s = `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="${esc(el.getAttribute("aria-label") || "")}">`;
    s += good > 0 ? `<rect class="good" x="${X(0)}" y="${top - 8}" width="${R - X(0)}" height="${H - top}"/>` : `<rect class="good" x="${labW}" y="${top - 8}" width="${X(0) - labW}" height="${H - top}"/>`;
    s += `<text class="ax" x="${labW}" y="12">${pc(-ext, 0)}</text><text class="ax" x="${X(0)}" y="12" text-anchor="middle">0</text><text class="ax" x="${R}" y="12" text-anchor="end">${pc(ext, 0)}</text>`;
    s += `<line class="zero" x1="${X(0)}" x2="${X(0)}" y1="${top - 8}" y2="${H}"/>`;
    rows.forEach(([g, st_], i) => {
      const y = top + i * rowH + rowH / 2, isCur = g === cur;
      const col = /helps|consistent/.test(st_.reading) ? "var(--color-up)" : st_.reading === "works against" ? "var(--color-down)" : "var(--color-muted)";
      s += `<text class="lab halo${isCur ? " cur" : ""}" x="0" y="${y + 4}">${LABEL[g]}${isCur ? " · today" : ""}</text>`;
      if (st_.lo != null && st_.hi != null) s += `<line class="ci" x1="${X(st_.lo)}" x2="${X(st_.hi)}" y1="${y}" y2="${y}"/>`;
      if (isCur) s += `<circle class="ring" cx="${X(st_.mean)}" cy="${y}" r="10"/>`;
      s += `<circle class="dot" cx="${X(st_.mean)}" cy="${y}" r="6" fill="${col}"/>`;
    });
    el.innerHTML = rows.length ? s + "</svg>" : `<p class="fine">No months with ${Math.round(+st.hz / 21)}-month results for this choice.</p>`;
  }

  function scorecard() {
    const set = D.scorecard[st.hz], src = st.scope === "one" ? (set.per_stock[st.t] || {}) : set.groups;
    const cur = ((D.today || {})[st.t] || {}).group;
    const all = [...BUY, ...WAIT].filter(g => src[g]);
    const ext = Math.max(0.02, ...all.flatMap(g => [src[g].lo, src[g].hi, src[g].mean].filter(v => v != null).map(Math.abs))) * 1.1;
    $("sc-buy").setAttribute("aria-label", "Buy signals: average return against SPY with 95% intervals");
    $("sc-wait").setAttribute("aria-label", "Wait signals: average return against SPY with 95% intervals");
    forest($("sc-buy"), BUY.filter(g => src[g]).map(g => [g, src[g]]), ext, 1, cur);
    forest($("sc-wait"), WAIT.filter(g => src[g]).map(g => [g, src[g]]), ext, -1, cur);
    const m = Math.round(+st.hz / 21);
    $("sc-avg").textContent = `Average vs SPY, ${m} m`;
    $("sc-rows").innerHTML = all.length ? all.map(g => { const s = src[g];
      return `<tr${g === cur ? ' aria-current="true"' : ""}><th scope="row">${LABEL[g]}${g === cur ? " · today" : ""}</th><td class="num r" data-l="Months">${s.n_months}</td>` +
        `<td class="num r" data-l="Beat SPY">${pc(s.beat, 0, false)}</td><td class="num r" data-l="Average">${pc(s.mean)}</td>` +
        `<td class="num r" data-l="95%">${s.lo == null ? "too few months" : `${pc(s.lo)} to ${pc(s.hi)}`}</td><td><span class="tag ${tagCls(s.reading)}">${esc(s.reading)}</span></td></tr>`; }).join("")
      : `<tr><td colspan="6">${st.scope === "one" && st.t === "SPY" ? "SPY isn't scored against itself." : `No verdicts with ${m} months of later prices for this choice.`}</td></tr>`;
  }

  function lump() {
    const r = (D.lump[st.t] || {})[st.k], out = $("ls-out"), plot = $("ls-plot");
    if (!r) { out.innerHTML = `<p class="fine">Not enough history for ${esc(names[st.t] || st.t)}: it needs about ${12 + +st.k} months of prices.</p>`; plot.innerHTML = ""; return; }
    let html = `<p class="headline">${pc(r.lump_ahead, 0, false)}</p><p>of ${plural(r.starts, "past start month")}, buying all at once was ahead after 12 months.</p>`;
    if (amountOk()) {
      const a = st.a, med = r.median_diff * a, tail = (r.spread_p5 - r.lump_p5) * a;
      html += `<p>${med >= 0 ? `Spreading typically cost ${eur(med)}` : `Spreading typically gained ${eur(-med)}`} on ${eur(a)} (median). ` +
        (tail > 0 ? `In return, its worst 5% was ${eur(tail)} better than the lump's.` : `It did not soften the worst 5% (${eur(-tail)} worse).`) + `</p>` +
        `<div class="table-wrap"><table><thead><tr><th scope="col"></th><th scope="col" class="r">Lump now</th><th scope="col" class="r">Spread ${st.k} m</th></tr></thead><tbody>` +
        `<tr><th scope="row">Median after 12 m</th><td class="num r">${eur(r.lump_median * a)}</td><td class="num r">${eur(r.spread_median * a)}</td></tr>` +
        `<tr><th scope="row">Worst 5%</th><td class="num r">${eur(r.lump_p5 * a)}</td><td class="num r">${eur(r.spread_p5 * a)}</td></tr>` +
        `<tr><th scope="row">Worst regret</th><td class="num r">${eur(r.worst_lump_regret * a, true)}</td><td class="num r">${eur(r.worst_spread_regret * a, true)}</td></tr>` +
        `</tbody></table></div><p class="fine">Worst regret: the most one choice ended behind the other in any past start month.</p>`;
    } else html += `<p class="fine">Enter an amount between €1 and €${grp(1e7)} to see euros.</p>`;
    html += volBlock();
    out.innerHTML = html;
    const W = Math.max(280, plot.clientWidth), H = 220, L = 34, B = 176, T = 30, e = r.hist.edges, c = r.hist.counts, mx = Math.max(...c, 1);
    const x0 = e[0], x1 = e[e.length - 1], X = v => L + (W - L - 8) * (v - x0) / ((x1 - x0) || 1), Y = n => B - (B - T) * n / mx;
    let s = `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="Lump minus spread after 12 months across ${plural(r.starts, "start month")}; median ${pc(r.median_diff)}">`;
    s += `<line class="gl" x1="${L}" x2="${W - 8}" y1="${B}" y2="${B}"/><line class="gl" x1="${L}" x2="${L}" y1="${T}" y2="${B}"/>`;
    s += `<text class="ax" x="${L - 4}" y="${T + 4}" text-anchor="end">${mx}</text><text class="ax" x="${L - 4}" y="${B}" text-anchor="end">0</text>`;
    s += `<text class="ax" x="${L}" y="${T - 14}">start months</text>`;
    c.forEach((n, i) => { const mid = (e[i] + e[i + 1]) / 2;
      s += `<rect class="bar${mid > 0 ? " pos" : ""}" x="${X(e[i]) + 1}" y="${Y(n)}" width="${Math.max(1, X(e[i + 1]) - X(e[i]) - 2)}" height="${B - Y(n)}"/>`; });
    if (x0 < 0 && x1 > 0) s += `<line class="zero" x1="${X(0)}" x2="${X(0)}" y1="${T}" y2="${B + 4}"/>`;
    const mxX = X(r.median_diff), anchor = mxX > W * 0.7 ? "end" : "start";
    s += `<line class="med" x1="${mxX}" x2="${mxX}" y1="${T - 6}" y2="${B}"/><text class="ax halo" x="${mxX + (anchor === "start" ? 4 : -4)}" y="${T - 14}" text-anchor="${anchor}">median ${pc(r.median_diff)}</text>`;
    s += `<text class="ax" x="${L}" y="${B + 18}">${pc(x0, 0)}</text><text class="ax" x="${W - 8}" y="${B + 18}" text-anchor="end">${pc(x1, 0)}</text>` +
      `<text class="ax" x="${(L + W) / 2}" y="${B + 36}" text-anchor="middle">← spread better · lump better →</text></svg>`;
    plot.innerHTML = s;
  }

  function volBlock() {
    const v = ((D.volsize || {})[st.t] || {})[st.k], now = ((D.volsize || {})[st.t] || {}).now;
    let s = `<h3 class="vs-h">Vol-sized: less now when it's jumpy</h3>`;
    if (now) s += `<p>${now.first < 1 ? `Today: volatility ${pc(now.current, 0, false)} against a usual ${pc(now.usual, 0, false)}, so about ${pc(now.first, 0, false)} now${amountOk() ? ` (${eur(now.first * st.a)})` : ""} and the rest over ${st.k} months.` : `Today: volatility ${pc(now.current, 0, false)} is about usual (${pc(now.usual, 0, false)}), so the rule says buy it all now.`}</p>`;
    if (!v) return s + `<p class="fine">${st.k === "12" ? "Can't be tested with a 12-month spread: the last part would fall after the 12-month valuation date. Pick 3 or 6 months." : "Not enough history to test it: it needs a year of volatility before each start."}</p>`;
    if (!v.held_back) return s + `<p class="fine">Never triggered in this history: on all ${plural(v.starts, "start month")} volatility was close to usual.</p>`;
    s += `<p>It held back on ${v.held_back} of ${plural(v.starts, "start month")} (median first part ${pc(v.f_median, 0, false)}). On those months it beat the lump ${pc(v.beat_lump, 0, false)} of the time and the ${st.k}-month spread ${pc(v.beat_spread, 0, false)}.</p>`;
    if (amountOk()) { const a = st.a;
      s += `<div class="table-wrap"><table><thead><tr><th scope="col">On those months</th><th scope="col" class="r">Lump</th><th scope="col" class="r">Spread</th><th scope="col" class="r">Vol-sized</th></tr></thead><tbody>` +
        `<tr><th scope="row">Median after 12 m</th><td class="num r">${eur(v.lump_median * a)}</td><td class="num r">${eur(v.spread_median * a)}</td><td class="num r">${eur(v.median * a)}</td></tr>` +
        `<tr><th scope="row">Worst 5%</th><td class="num r">${eur(v.lump_p5 * a)}</td><td class="num r">${eur(v.spread_p5 * a)}</td><td class="num r">${eur(v.p5 * a)}</td></tr></tbody></table></div>`; }
    return s;
  }

  function targets() { document.querySelectorAll("#tg-rows tr, #ex-rows tr").forEach(tr => tr.dataset.t === st.t ? tr.setAttribute("aria-current", "true") : tr.removeAttribute("aria-current")); }

  const all = () => { summary(); heroExtras(); scorecard(); lump(); targets(); save(); };
  const seg = (attr, key, fn) => document.querySelectorAll(`[data-${attr}]`).forEach(b => {
    b.setAttribute("aria-pressed", b.dataset[attr] === st[key]);
    b.addEventListener("click", () => { st[key] = b.dataset[attr]; document.querySelectorAll(`[data-${attr}]`).forEach(x => x.setAttribute("aria-pressed", x === b)); fn(); save(); }); });
  seg("hz", "hz", scorecard); seg("scope", "scope", scorecard); seg("k", "k", lump);
  // stock picker: the desk's own stocks at once; any other US stock or ETF is fetched and computed by the local server
  const api = path => fetch(path, { headers: { "X-Desk": "1" } }).then(r => r.json().then(j => { if (!r.ok) throw new Error(j.error || r.status); return j; }));
  function addStock(x) {
    const fc = x.fc || {}, t = x.ticker;
    D.subjects.push({ ticker: t, name: x.name, groups: ["search"], href: x.href, hist: x.hist, facts: x.facts }); names[t] = x.name;
    if (x.today) (D.today = D.today || {})[t] = x.today;
    for (const H of ["63", "126", "252"]) D.scorecard[H].per_stock[t] = (fc.per_stock || {})[H] || {};
    D.lump[t] = fc.lump || {}; (D.volsize = D.volsize || {})[t] = fc.volsize || {};
    if (fc.expected) (D.expected = D.expected || {})[t] = fc.expected;
    if (fc.target) D.targets.rows.push(fc.target);
  }
  const desk = [...D.subjects.map(s => ({ ticker: s.ticker, name: s.name, groups: s.groups })), { ticker: "SPY", name: "S&P 500", groups: ["market"] }];
  const pick = t => { if (Object.prototype.hasOwnProperty.call(names, t)) { st.t = t; all(); return null; }
    return api(`/api/stock?t=${encodeURIComponent(t)}`).then(x => { addStock(x); desk.push({ ticker: t, name: x.name, groups: ["search"] }); st.t = t; all(); }); };
  const box = window.stockSearch($("fc-stock"), $("fc-stock-list"), $("fc-stock-status"), desk, pick, () => st.t);
  let timer;
  $("fc-amount").addEventListener("input", e => { st.a = parseFloat(e.target.value); clearTimeout(timer); timer = setTimeout(() => { summary(); lump(); save(); }, 300); });
  let w = 0;
  new ResizeObserver(() => { const nw = $("sc-buy").clientWidth; if (Math.abs(nw - w) > 8) { w = nw; scorecard(); lump(); } }).observe(document.body);
  // own-record table: sort by the precomputed data-v of each cell (text for stock and date, numbers otherwise)
  const lg = $("lg-rows");
  if (lg) {
    const ls = {s: "0", dir: 1};
    document.querySelectorAll("#lg-table thead [data-s]").forEach(b => b.addEventListener("click", () => {
      const k = +b.dataset.s, text = k < 2;
      ls.dir = ls.s === b.dataset.s ? -ls.dir : (text ? 1 : -1); ls.s = b.dataset.s;
      const val = r => { const x = r.cells[k].dataset.v; return x === "" ? null : text ? x : +x; };
      [...lg.rows].sort((a, c) => { const x = val(a), y = val(c);
        if (x === null || y === null) return (x === null) - (y === null);
        return (x > y ? 1 : x < y ? -1 : 0) * ls.dir; }).forEach(r => lg.append(r));
      document.querySelectorAll("#lg-table thead [data-s]").forEach(h => { const th = h.closest("th");
        h === b ? th.setAttribute("aria-sort", ls.dir < 0 ? "descending" : "ascending") : th.removeAttribute("aria-sort"); });
    }));
  }

  // ---- drawer: a stock's price history (weekly, euros) and facts, opened from any stock name
  const dr = { t: null, n: "156", from: null };
  const drawer = $("fc-drawer"), scrim = $("fc-scrim");
  function drChart(x) {
    const el = $("dr-chart"), hist = x.hist, n = hist ? Math.min(+dr.n, hist.v.length - 1) : 0;
    if (!hist || n < 2) { el.innerHTML = `<p class="fine">Not enough price history.</p>`; $("dr-legend").textContent = ""; return; }
    const d = hist.d.slice(-n - 1), v = hist.v.slice(-n - 1), sp = hist.spy.slice(-n - 1), W = Math.max(280, el.clientWidth), H = 220, L = 8, R = W - 8, T = 14, B = H - 22;
    const rb = a => a.map(z => z / a[0] * 100), a = rb(v), b = rb(sp), all = [...a, ...b], lo = Math.min(...all), hi = Math.max(...all), span = (hi - lo) || 1;
    const X = i => L + i * (R - L) / (a.length - 1), Y = z => B - (z - lo) / span * (B - T), line = arr => arr.map((z, i) => (i ? "L" : "M") + X(i).toFixed(1) + "," + Y(z).toFixed(1)).join(" ");
    let s = `<svg viewBox="0 0 ${W} ${H}" width="100%" height="${H}" style="aspect-ratio:${W}/${H};height:auto" role="img" aria-label="${esc(names[x.ticker] || x.ticker)}: total return in euros from ${d[0]} to ${d[d.length - 1]}, ${pc(a[a.length - 1] / 100 - 1)} against SPY ${pc(b[b.length - 1] / 100 - 1)}">`;
    for (let i = 0; i < 4; i++) s += `<line class="gl" x1="${L}" x2="${R}" y1="${(T + i * (B - T) / 3).toFixed(1)}" y2="${(T + i * (B - T) / 3).toFixed(1)}"/>`;
    s += `<path class="area" d="${line(a)} L${X(a.length - 1)},${B} L${X(0)},${B} Z"/><path class="ref" d="${line(b)}"/><path class="main" d="${line(a)}"/>`;
    s += `<circle class="dot" cx="${X(a.length - 1)}" cy="${Y(a[a.length - 1])}" r="4"/><text class="ax" x="${L}" y="${H - 4}">${d[0]}</text><text class="ax" x="${R}" y="${H - 4}" text-anchor="end">${d[d.length - 1]}</text>`;
    s += `<g class="xh" hidden><line class="cur" y1="${T}" y2="${B}"/><circle class="dot" r="4"/></g></svg>`;
    el.innerHTML = s;
    const g = el.querySelector(".xh"), lg = $("dr-legend"), base = `${esc(names[x.ticker] || x.ticker)} ${pc(a[a.length - 1] / 100 - 1)} · SPY ${pc(b[b.length - 1] / 100 - 1)} over this range`;
    lg.innerHTML = base;
    const at = e => { const r = el.getBoundingClientRect(), i = Math.max(0, Math.min(a.length - 1, ((e.clientX - r.left) / r.width * W - L) / (R - L) * (a.length - 1)));
      const j = Math.round(i); g.removeAttribute("hidden"); g.querySelector("line").setAttribute("x1", X(j)); g.querySelector("line").setAttribute("x2", X(j));
      g.querySelector("circle").setAttribute("cx", X(j)); g.querySelector("circle").setAttribute("cy", Y(a[j]));
      lg.innerHTML = `${d[j]} · ${esc(names[x.ticker] || x.ticker)} ${pc(a[j] / 100 - 1)} · SPY ${pc(b[j] / 100 - 1)} since ${d[0]}`; };
    el.onpointermove = at; el.onpointerdown = at; el.onpointerleave = () => { g.setAttribute("hidden", ""); lg.innerHTML = base; };
  }
  function drFacts(x) {
    const f = x.facts || {}, exact = (f.ret || {})[dr.n], ret = exact || (f.ret || {}).all, e = (D.expected || {})[x.ticker], today = (D.today || {})[x.ticker], row = D.targets.rows.find(y => y.ticker === x.ticker);
    const cell = (k, v) => `<div><dt>${k}</dt><dd class="num">${v}</dd></div>`, ahead = ret ? ret.stock - ret.spy : null;
    const label = exact ? { "52": "1 y", "156": "3 y", "261": "5 y" }[dr.n] : ret ? `Since ${ret.since}` : "Return";
    $("dr-facts").innerHTML = cell(`${label}, in €`, ret ? `<span class="${ret.stock >= 0 ? "up" : "down"}">${pc(ret.stock, 0)}</span>` : "–") +
      cell("Against SPY", ahead == null || Number.isNaN(ahead) ? "–" : `<span class="${ahead >= 0 ? "up" : "down"}">${sg(ahead * 100, 0)} pp</span>`) +
      `<div><dt>Verdict today</dt><dd>${today && today.group ? `<span class="tag ${TONE[today.group]}">${LABEL[today.group]}</span>` : "–"}</dd></div>` +
      cell("Expected, 12 m", e ? pc(e.combined) : "–") + cell("From 52 w high", f.from_high == null ? "–" : pc(f.from_high, 0)) +
      cell("Volatility, a year", f.vol == null ? "–" : pc(f.vol, 0, false)) + (row ? cell("Realistic upside", pc(row.realistic, 0)) + cell("Analyst target", pc(row.upside, 0)) : "");
  }
  function drDraw() {
    const x = sub(dr.t); if (!x) return;
    $("dr-title").textContent = names[x.ticker] || x.ticker; $("dr-sub").textContent = `${x.ticker} · weekly closes, euros`;
    $("dr-more").hidden = !x.href; if (x.href) $("dr-more").href = x.href;
    document.querySelectorAll("[data-range]").forEach(b => b.setAttribute("aria-pressed", b.dataset.range === dr.n));
    drChart(x); drFacts(x);
  }
  function drOpen(t, from) {
    if (!sub(t)) return; dr.t = t; dr.from = from; scrim.hidden = false; drawer.hidden = false; document.body.classList.add("dr-open"); drDraw(); drawer.focus();
  }
  function drClose() { if (drawer.hidden) return; drawer.hidden = true; scrim.hidden = true; document.body.classList.remove("dr-open"); if (dr.from && document.contains(dr.from)) dr.from.focus(); }
  document.addEventListener("click", e => { const b = e.target.closest("[data-stock]"); if (b) drOpen(b.dataset.stock, b); });
  scrim.addEventListener("click", drClose); $("dr-close").addEventListener("click", drClose);
  document.querySelectorAll("[data-range]").forEach(b => b.addEventListener("click", () => { dr.n = b.dataset.range; drDraw(); }));
  document.addEventListener("keydown", e => {
    if (drawer.hidden) return;
    if (e.key === "Escape") return drClose();
    if (e.key === "Tab") { const f = [...drawer.querySelectorAll("button, a[href], [tabindex]")].filter(z => !z.hidden && z.tabIndex >= 0 || z === drawer);
      const first = f[0], last = f[f.length - 1]; if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); } else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); } } });

  // ---- sections: jump list opens its section, "Open all" toggles every one, print shows everything
  document.querySelectorAll("[data-jump]").forEach(a => a.addEventListener("click", e => { e.preventDefault(); const d = $(a.dataset.jump); if (d) { d.open = true; d.scrollIntoView({ block: "start" }); save(); } }));
  const oa = $("fc-openall"), syncOa = () => { const all_ = secs.every(d => d.open); oa.textContent = all_ ? "Close all" : "Open all"; oa.setAttribute("aria-pressed", all_); };
  oa.addEventListener("click", () => { const open = !secs.every(d => d.open); secs.forEach(d => { d.open = open; }); syncOa(); save(); });
  secs.forEach(d => d.addEventListener("toggle", () => { syncOa(); save(); if (d.open) { scorecard(); lump(); } }));
  window.addEventListener("beforeprint", () => secs.forEach(d => { d.open = true; }));
  syncOa();
  all();
  if (wanted && !Object.prototype.hasOwnProperty.call(names, wanted) && /^[A-Z0-9.^=-]{1,15}$/.test(wanted)) box.pick(wanted);  // a searched stock in a saved link
})();
