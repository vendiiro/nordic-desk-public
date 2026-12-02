// Stock search box shared by Forecasts and Analysis: the desk's own stocks first (filtered in the page), then any US
// stock or ETF from the local symbol list (/api/universe, needs `nordic-desk serve`). Picking a stock that is not on the
// desk calls onPick, which returns a promise; a clock shows how long the fetch has taken. No numbers are computed here.
window.stockSearch = function (input, list, status, desk, onPick, current) {
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  const GROUP = { held: "Holding", watch: "Watchlist", idea: "Ideas", search: "Searched", market: "Market" };
  let items = [], active = -1, seq = 0, timer = null, busy = false;
  const label = t => { const d = desk.find(x => x.ticker === t); return d ? `${d.name} · ${t}` : t; };
  const show = () => { list.hidden = false; input.setAttribute("aria-expanded", "true"); };
  const hide = () => { list.hidden = true; input.setAttribute("aria-expanded", "false"); input.removeAttribute("aria-activedescendant"); active = -1; };
  const reset = () => { input.value = label(current()); };
  function draw(own, us, msg) {
    items = [...own.map(x => ({ ...x, own: true })), ...us];
    let h = own.length ? `<li class="ss-h" role="presentation">On the desk</li>` : "";
    h += own.map((x, i) => opt(x, i, GROUP[x.groups && x.groups[0]] || "")).join("");
    if (us.length) h += `<li class="ss-h" role="presentation">US market</li>` + us.map((x, i) => opt(x, own.length + i, `${x.etf ? "ETF" : "Stock"} · ${esc(x.exchange)}`)).join("");
    if (msg) h += `<li class="ss-msg" role="presentation">${msg}</li>`;
    list.innerHTML = h; active = -1; show();
  }
  const opt = (x, i, meta) => `<li role="option" id="ss-o${i}" data-i="${i}" aria-selected="false"><span class="tk">${esc(x.ticker)}</span><span class="nm2">${esc(x.name)}</span><span class="meta">${meta}</span></li>`;
  function run() {
    const q = input.value.trim().toLowerCase(), my = ++seq;
    const own = desk.filter(x => !q || x.ticker.toLowerCase().includes(q) || x.name.toLowerCase().includes(q)).slice(0, q ? 8 : 40);
    if (!q) return draw(own, [], "");
    draw(own, [], "Searching the US market…");
    fetch(`/api/universe?q=${encodeURIComponent(q)}`, { headers: { "X-Desk": "1" } })
      .then(r => r.json().then(j => { if (!r.ok) throw new Error(j.error || r.status); return j; }))
      .then(rows => { if (my !== seq) return; const have = new Set(desk.map(x => x.ticker));
        const us = rows.filter(r => !have.has(r.symbol)).slice(0, 10).map(r => ({ ticker: r.symbol, name: r.name, etf: r.etf, exchange: r.exchange }));
        draw(own, us, us.length || own.length ? "" : `No US stock or ETF matches “${esc(input.value.trim())}”.`); })
      .catch(err => { if (my !== seq) return;
        draw(own, [], /fetch|NetworkError|JSON|token/i.test(String(err.message)) ? "Searching the whole US market needs the local server: run <code>nordic-desk serve</code> and open the page from it."
          : esc(err.message)); });
  }
  function move(d) {
    const opts = [...list.querySelectorAll('[role="option"]')]; if (!opts.length) return;
    active = (active + d + opts.length) % opts.length;
    opts.forEach((o, i) => o.setAttribute("aria-selected", i === active)); input.setAttribute("aria-activedescendant", opts[active].id);
    opts[active].scrollIntoView({ block: "nearest" });
  }
  function pick(i) {
    const x = items[i]; if (!x || busy) return;
    const r = onPick(x.ticker, x);
    if (!r || !r.then) { hide(); reset(); input.blur(); return; }
    busy = true; const t0 = performance.now();
    const tick = () => { status.innerHTML = `<span class="ss-spin" aria-hidden="true"></span><b>Fetching ${esc(x.ticker)}</b> · <span class="num">${((performance.now() - t0) / 1000).toFixed(1)} s</span>` +
      `<span class="fine"> prices, company data and signal history from Yahoo. The first time takes a while; after that it is cached.</span>`; };
    tick(); timer = setInterval(tick, 100); status.hidden = false; hide(); input.value = `${x.name} · ${x.ticker}`; input.disabled = true;
    r.then(() => { status.innerHTML = `<b>${esc(x.ticker)}</b> loaded in <span class="num">${((performance.now() - t0) / 1000).toFixed(1)} s</span>.`; },
      err => { status.innerHTML = `Could not load ${esc(x.ticker)}: ${esc(err.message || err)}`; reset(); })
      .finally(() => { clearInterval(timer); busy = false; input.disabled = false; });
  }
  input.addEventListener("focus", () => { input.select(); run(); });
  input.addEventListener("input", () => { clearTimeout(input._t); input._t = setTimeout(run, 200); });
  input.addEventListener("keydown", e => {
    if (e.key === "ArrowDown") { e.preventDefault(); if (list.hidden) run(); else move(1); }
    else if (e.key === "ArrowUp") { e.preventDefault(); move(-1); }
    else if (e.key === "Enter") { e.preventDefault(); pick(active >= 0 ? active : 0); }
    else if (e.key === "Escape") { hide(); reset(); }
  });
  list.addEventListener("mousedown", e => e.preventDefault());  // keep focus in the box while clicking an option
  list.addEventListener("click", e => { const li = e.target.closest('[role="option"]'); if (li) pick(+li.dataset.i); });
  input.addEventListener("blur", () => setTimeout(() => { if (!busy) { hide(); reset(); } }, 120));
  reset();
  return { reset, pick: t => { const x = { ticker: t, name: t }; items = [x]; pick(0); } };
};
