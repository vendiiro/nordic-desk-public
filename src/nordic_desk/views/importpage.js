(() => {
  const $ = id => document.getElementById(id);
  const EUR = new Intl.NumberFormat("en-GB", { maximumFractionDigits: 0 });
  let files = [], state = null;
  const api = (path, body) => fetch(path, { method: "POST", headers: { "X-Desk": "1", "Content-Type": "application/json" }, body: JSON.stringify(body) })
    .then(r => r.json().then(j => { if (!r.ok) throw new Error(j.error || r.status); return j; }));
  const b64 = f => new Promise((ok, no) => { const r = new FileReader(); r.onload = () => ok(r.result.split(",")[1]); r.onerror = no; r.readAsDataURL(f); });
  const el = (t, props = {}, ...kids) => { const n = Object.assign(document.createElement(t), props); kids.forEach(k => n.append(k)); return n; };
  const say = (id, text, cls) => { const n = $(id); n.textContent = text; n.className = "imp-msg " + (cls || ""); };

  async function load(list) {
    files = [...list];
    say("msg", "Reading…");
    try {
      const body = { profile: $("profile").value.trim() || "my-portfolio", files: await Promise.all(files.map(async f => ({ name: f.name, data: await b64(f) }))) };
      state = await api("/api/import", body);
    } catch (e) { say("msg", e.message, "err"); return; }
    say("msg", "");
    show();
  }

  function show() {
    const kinds = { report_pdf: "Portfolio report", holdings_csv: "Holdings CSV", development_csv: "Daily development" };
    $("files").replaceChildren(...state.files.map(f => el("li", {}, el("span", {}, `${f.name} · ${kinds[f.kind] || f.kind} · ${f.rows} rows`), el("span", { className: "tag good" }, "Read"))));
    const t = state.tiles;
    $("tiles").replaceChildren(...[["Positions", t.positions], ["Value", EUR.format(t.value_eur) + " €"], ["Cash", EUR.format(t.cash_eur) + " €"], ["History", t.history_weeks ? t.history_weeks + " wk" : "none"]]
      .map(([k, v]) => el("div", {}, el("span", { className: "sub" }, k), el("b", {}, String(v)))));
    const n = state.unresolved.length;
    $("s2note").textContent = n ? `${t.positions - n} of ${t.positions} positions matched a ticker. Pick one for the rest, or leave them out of the analysis.` : "Every position matched a ticker.";
    $("rows").replaceChildren(...state.rows.map(r => {
      let cell;
      if (r.ticker) cell = el("span", { className: "tk" }, r.ticker);
      else {
        const sel = el("select", { ariaLabel: "Ticker for " + r.name }, el("option", { value: "" }, "Not tracked"), ...r.suggestions.map(s => el("option", { value: s.symbol }, `${s.symbol} · ${s.name}`)));
        sel.dataset.name = r.name;
        const own = el("input", { type: "text", placeholder: "or type a ticker", size: 14 }); own.dataset.name = r.name;
        cell = el("span", { className: "imp-row" }, sel, own);
      }
      return el("tr", {}, el("th", { scope: "row" }, r.name), el("td", {}, cell), el("td", { className: "r num" }, String(r.quantity)), el("td", { className: "r num" }, EUR.format(r.value_eur)));
    }));
    $("s2").hidden = $("s3").hidden = false;
  }

  async function save() {
    const choices = {};
    document.querySelectorAll("#rows select").forEach(s => { choices[s.dataset.name] = s.value || null; });
    document.querySelectorAll("#rows input").forEach(i => { if (i.value.trim()) choices[i.dataset.name] = i.value.trim().toUpperCase(); });
    try {
      await api("/api/import/confirm", { profile: $("profile").value.trim(), choices });
      say("msg3", "Saved. Next: run nordic-desk update, build and site with this profile.", "ok");
    } catch (e) { say("msg3", e.message, "err"); }
  }

  $("pick").onclick = () => $("file").click();
  $("file").onchange = e => load(e.target.files);
  const drop = $("drop");
  ["dragenter", "dragover"].forEach(t => drop.addEventListener(t, e => { e.preventDefault(); drop.classList.add("over"); }));
  ["dragleave", "drop"].forEach(t => drop.addEventListener(t, e => { e.preventDefault(); drop.classList.remove("over"); }));
  drop.addEventListener("drop", e => load(e.dataTransfer.files));
  $("save").onclick = save;
  $("reset").onclick = () => { files = []; state = null; $("file").value = ""; $("files").replaceChildren(); $("s2").hidden = $("s3").hidden = true; say("msg", ""); say("msg3", ""); };
})();
