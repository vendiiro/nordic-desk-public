// Stock-page fan: draws the simulated paths, bands, end-point bars and the analysts' target from the embedded data.
// No model maths here: paths, quantiles, histogram and chances all come from the payload (D.fan).
(function () {
  const root = document.getElementById("fan"); if (!root) return;
  const D = JSON.parse(document.getElementById("analysis-data").textContent), F = D.fan;
  const host = document.getElementById("fan-chart"), pbtn = document.getElementById("fan-paths");
  const price = F.price, SVGNS = "http://www.w3.org/2000/svg", MINUS = "−";
  const anAll = D.checks && D.checks.analyst && D.checks.analyst.show && D.analysts ? D.analysts : null;
  const money = v => v >= 100 ? Math.round(v).toLocaleString("en-GB") : v.toFixed(2);
  const pc = v => v == null ? "–" : Math.round(v * 100) + " %";
  const sg = v => (v >= 0 ? "+" : MINUS) + Math.abs(Math.round(v * 100)) + " %";
  const QK = ["0.05", "0.1", "0.25", "0.5", "0.75", "0.9", "0.95"];
  const st = { y: "1", idx: null };
  // Analyst targets look 12 months ahead, so they are only drawn and counted on the 1-year view.
  const anNow = () => st.y === "1" ? anAll : null;
  const el = (tag, attrs, text) => { const e = document.createElementNS(SVGNS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (text != null) e.textContent = text; return e; };

  function draw() {
    const an = anNow(), h = F.horizons[st.y], years = +st.y, steps = h.steps, W = 900, H = 430;
    const phone = host.clientWidth && host.clientWidth < 700;
    const padl = 46, padr = 250, padt = 14, padb = 28, pr = W - padr;
    const histN = Math.min(D.c.length, Math.round(18 / 12 * 252)), hist = D.c.slice(-histN).filter(v => v != null);
    const histMonths = 18, tot = histMonths + years * 12;
    const X = mo => padl + (mo + histMonths) * (pr - padl) / tot;
    const ends = h.paths.map(p => p[p.length - 1] * price);
    let lo = Math.min(...hist, h.q["0.05"][steps] * 0.97, ...(an ? [an.low] : [])) * 0.94;
    let hi = Math.max(...hist, h.q["0.95"][steps] * 1.1, ...(an ? [an.high] : []), 0) * 1.06;
    // Log scale: a stock that can end several times higher than today (long horizons) keeps the median and the lower paths readable.
    lo = Math.max(lo, price * 0.02);
    const L0 = Math.log(lo), L1 = Math.log(hi);
    const Y = v => H - padb - (Math.log(Math.min(hi, Math.max(lo, v))) - L0) * (H - padb - padt) / (L1 - L0);
    const above = ends.filter(v => v > hi).length, below = ends.filter(v => v < lo).length;
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `Simulated price paths for ${years} year(s)` });
    for (let e = Math.floor(Math.log10(lo)); e <= Math.ceil(Math.log10(hi)); e++) for (const m of [1, 1.5, 2, 3, 5, 7]) {
      const v = m * 10 ** e; if (v <= lo || v >= hi) continue;
      svg.append(el("line", { class: "gl", x1: padl, x2: pr, y1: Y(v), y2: Y(v) }), el("text", { class: "ax", x: padl - 6, y: Y(v) + 4, "text-anchor": "end" }, money(v)));
    }
    svg.append(el("text", { class: "ax", x: padl, y: padt - 3 }, "log scale"));
    const tick = years <= 1 ? 6 : years <= 3 ? 12 : 24;
    for (let mo = -histMonths; mo <= years * 12; mo += tick) svg.append(el("text", { class: "ax", x: X(mo), y: H - 8, "text-anchor": "middle" }, mo === 0 ? "Now" : (mo > 0 ? "+" : MINUS) + Math.abs(mo) + " mo"));
    svg.append(el("line", { class: "now", x1: X(0), x2: X(0), y1: padt, y2: H - padb }));
    const xs = k => X(years * 12 * k / steps);
    const band = (a, b, cls) => {
      const top = h.q[b].map((v, k) => `${xs(k).toFixed(1)},${Y(v).toFixed(1)}`), bot = h.q[a].map((v, k) => `${xs(k).toFixed(1)},${Y(v).toFixed(1)}`).reverse();
      svg.append(el("polygon", { class: cls, points: top.concat(bot).join(" ") }));
    };
    band("0.1", "0.9", "b90"); band("0.25", "0.75", "b50");
    const tgt = an ? an.median / price : null;
    h.paths.forEach(p => { const e = p[p.length - 1]; const c = tgt != null && e >= tgt ? "gd" : e >= 1 ? "up" : "dn";
      svg.append(el("polyline", { class: "pp " + c, points: p.map((v, k) => `${xs(k).toFixed(1)},${Y(v * price).toFixed(1)}`).join(" ") })); });
    h.examples.forEach(e => svg.append(el("polyline", { class: "hl", points: e.path.map((v, k) => `${xs(k).toFixed(1)},${Y(v).toFixed(1)}`).join(" ") })));
    if (hist.length > 1) svg.append(el("polyline", { class: "hist", points: hist.map((v, i) => `${X(-histMonths + i * histMonths / (hist.length - 1)).toFixed(1)},${Y(v).toFixed(1)}`).join(" ") }));
    svg.append(el("polyline", { class: "med", points: h.q["0.5"].map((v, k) => `${xs(k).toFixed(1)},${Y(v).toFixed(1)}`).join(" ") }));
    ["0.1", "0.9"].forEach(q => svg.append(el("polyline", { class: "edge", points: h.q[q].map((v, k) => `${xs(k).toFixed(1)},${Y(v).toFixed(1)}`).join(" ") })));
    svg.append(el("circle", { class: "dot", cx: X(0), cy: Y(price), r: 4 }));
    // end-point bars
    const x0 = X(years * 12) + 12, bw = 78, hs = h.hist, mx = Math.max(...hs.counts);
    hs.counts.forEach((c, i) => { if (!c) return; const a = hs.edges[i] * price, b = hs.edges[i + 1] * price, mid = (hs.edges[i] + hs.edges[i + 1]) / 2;
      if (a >= hi || b <= lo) return;  // wholly outside the drawn range: counted in the note above instead
      const cls = tgt != null && mid >= tgt ? "gd" : mid >= 1 ? "up" : "dn";
      svg.append(el("rect", { class: "bar " + cls, x: x0, y: Y(b) + 0.5, width: c / mx * bw, height: Math.max(Y(a) - Y(b) - 1, 1) })); });
    const lx = x0 + bw + 8;
    [["0.9", "90 %"], ["0.5", "median"], ["0.1", "10 %"]].forEach(([q, l]) => { const v = h.q[q][steps], y = Y(v);
      svg.append(el("line", { class: "tick", x1: x0 - 12, x2: lx - 4, y1: y, y2: y }), el("text", { class: "lab" + (q === "0.5" ? " strong" : ""), x: lx, y: y + 4 }, `${l} ${money(v)}`)); });
    if (an) { const xa = x0 - 6;
      svg.append(el("line", { class: "aw", x1: xa, x2: xa, y1: Y(an.high), y2: Y(an.low) }),
        el("rect", { class: "ad", x: xa - 5, y: Y(an.median) - 5, width: 10, height: 10, transform: `rotate(45 ${xa} ${Y(an.median)})` }),
        el("text", { class: "lab ana", x: lx, y: Y(an.median) + 4 }, `analysts ${money(an.median)}`),
        el("text", { class: "ax", x: lx, y: Y(an.high) + 4 }, `high ${money(an.high)}`), el("text", { class: "ax", x: lx, y: Y(an.low) + 14 }, `low ${money(an.low)}`)); }
    const out = [above ? `${above} of ${ends.length} example paths end above ${money(hi)}` : "", below ? `${below} end below ${money(lo)}` : ""].filter(Boolean).join("; ");
    if (out) svg.append(el("text", { class: "ax", x: pr, y: padt - 3, "text-anchor": "end" }, out + " (not shown)"));
    const cross = el("line", { class: "cross", y1: padt, y2: H - padb, visibility: "hidden" }); svg.append(cross);
    host.replaceChildren(svg);
    const tip = document.createElement("div"); tip.className = "fan-tip"; tip.hidden = true; host.append(tip);
    const show = k => {
      k = Math.max(0, Math.min(steps, k)); st.idx = k; const x = xs(k);
      cross.setAttribute("x1", x); cross.setAttribute("x2", x); cross.setAttribute("visibility", "visible");
      const m = (years * 12 * k / steps), when = m === 0 ? "Now" : `In ${m % 1 ? m.toFixed(1) : m} months`;
      tip.innerHTML = `<b>${when}</b>` + [["90 %", "0.9"], ["75 %", "0.75"], ["Median", "0.5"], ["25 %", "0.25"], ["10 %", "0.1"]]
        .map(([l, q]) => `<span>${l}: <span class="num">${money(h.q[q][k])}</span></span><br>`).join("");
      tip.hidden = false; const r = svg.getBoundingClientRect(), left = x / W * r.width;
      tip.style.left = Math.min(r.width - 170, left + 12) + "px"; tip.style.top = "8px";
    };
    const hide = () => { tip.hidden = true; cross.setAttribute("visibility", "hidden"); };
    svg.addEventListener("pointermove", e => { const r = svg.getBoundingClientRect(), x = (e.clientX - r.left) / r.width * W;
      const mo = (x - padl) / (pr - padl) * tot - histMonths; if (mo < 0 || mo > years * 12) return hide(); show(Math.round(mo / (years * 12) * steps)); });
    svg.addEventListener("pointerleave", hide);
    host.onkeydown = e => { if (e.key === "ArrowRight") show((st.idx == null ? 0 : st.idx) + 1); else if (e.key === "ArrowLeft") show((st.idx == null ? 0 : st.idx) - 1);
      else if (e.key === "Escape") hide(); else return; e.preventDefault(); };
    if (phone) host.replaceChildren();
  }

  function update() {
    const an = anNow(), h = F.horizons[st.y], s = h.stats, years = +st.y;
    const k = document.getElementById("fan-key-an"); if (k) k.hidden = !an;
    const note = document.getElementById("fan-an-note"); if (note) note.hidden = !!an;
    document.querySelectorAll("#fan [data-y]").forEach(b => b.setAttribute("aria-pressed", b.dataset.y === st.y ? "true" : "false"));
    document.getElementById("fan-hz").textContent = years === 1 ? "1 year" : years + " years";
    const t = [["Median", money(s.median * price), sg(s.median - 1) + " from today"], ["80 % range", `${money(s.p10 * price)}–${money(s.p90 * price)}`, "10th to 90th percentile"],
      ["Above today’s price", pc(s.above_now), "chance, by the model"]];
    if (an) t.push(["Above analysts’ median", pc(s.above_target), "median target " + money(an.median)]);
    document.getElementById("fan-stats").innerHTML = t.map(([a, b, c]) => `<div><dt>${a}</dt><dd>${b}<small>${c}</small></dd></div>`).join("");
    const p = [["Falls by more than 20 %", s.down20, "dn"], ["Ends below today’s price", 1 - s.above_now, "dn"], ["Ends above today’s price", s.above_now, "up"]];
    if (an) p.push(["Reaches the analysts’ median target", s.above_target, "gd"], ["Reaches the highest target", s.above_high, "gd"]);
    document.getElementById("fan-pb").innerHTML = p.map(([a, v, c]) => `<li><span>${a}</span><div class="tr"><i class="${c}" style="width:${Math.max(v * 100, 1).toFixed(0)}%"></i></div><b>${pc(v)}</b></li>`).join("");
    draw();
  }

  root.querySelectorAll("[data-y]").forEach(b => b.addEventListener("click", () => { st.y = b.dataset.y; update(); }));
  pbtn.addEventListener("click", () => { const on = pbtn.getAttribute("aria-pressed") !== "true"; pbtn.setAttribute("aria-pressed", on ? "true" : "false"); root.classList.toggle("nopaths", !on); });
  const tabs = [...root.querySelectorAll("[role=tab]")];
  const pick = t => tabs.forEach(b => { const on = b === t; b.setAttribute("aria-selected", on ? "true" : "false"); b.tabIndex = on ? 0 : -1;
    document.getElementById(b.getAttribute("aria-controls")).hidden = !on; if (on && b.dataset.t === "fan") draw(); });
  tabs.forEach((b, i) => { b.addEventListener("click", () => pick(b));
    b.addEventListener("keydown", e => { const n = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0; if (n) { const t = tabs[(i + n + tabs.length) % tabs.length]; t.focus(); pick(t); } }); });
  let rz; addEventListener("resize", () => { clearTimeout(rz); rz = setTimeout(draw, 150); });
  update();
})();
