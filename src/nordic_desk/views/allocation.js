// Allocation page, round 4: a basket of buys. Every number comes from allocation.py. This script only sends the basket to the
// desk's own server (/api/allocation), which recomputes, saves it and rewrites the page; then it reloads the page.
(function () {
  const D = JSON.parse(document.getElementById("al-data").textContent);
  const $ = id => document.getElementById(id);
  const basket = Object.assign({}, D.basket);  // insertion order is the order on the page
  const st = {busy: false, next: null};
  const say = (t, err) => { const s = $("al-srv"); s.textContent = t; s.classList.toggle("err", !!err); };
  const controls = () => document.querySelectorAll("#al-pick button, #al-pick input, #al-basket button, #al-basket input");
  function send(b) {
    if (st.busy) { st.next = b; return; }  // one request at a time; the latest basket wins
    st.busy = true; controls().forEach(c => c.disabled = true); say("Recomputing…");
    const q = new URLSearchParams({basket: Object.entries(b).map(([t, a]) => `${t}:${a}`).join(",")});
    fetch("/api/allocation?" + q, {headers: {"X-Desk": "1"}})
      .then(r => r.json().then(j => { if (!r.ok) throw new Error(j.error || r.status); return j; }))
      .then(() => { if (st.next) { const n = st.next; st.next = null; st.busy = false; return send(n); } location.reload(); })
      .catch(err => { st.busy = false; st.next = null; controls().forEach(c => c.disabled = false);
        document.querySelectorAll(".bk[data-t] input").forEach(i => { i.value = basket[i.closest("[data-t]").dataset.t]; });  // back to the saved basket
        say(err instanceof TypeError ? "Changing the basket needs the desk’s own server: start nordic-desk serve and open the page from it."
                                     : `Could not recompute: ${err.message}`, true); });
  }
  const put = (t, a) => { const b = Object.assign({}, basket); b[t] = a; return b; };
  const without = t => { const b = Object.assign({}, basket); delete b[t]; return b; };
  $("al-pick").addEventListener("click", ev => {
    const c = ev.target.closest(".chip[data-t]"); if (!c) return;
    const t = c.dataset.t; send(t in basket ? without(t) : put(t, D.new_row));
  });
  $("al-basket").addEventListener("click", ev => {
    const b = ev.target.closest("button[data-act]"); if (!b) return;
    if (b.dataset.act === "drop") send(without(b.closest("[data-t]").dataset.t));
    else if (b.dataset.act === "clear") send({});
    else if (b.dataset.act === "fill") {
      const f = {}; (b.dataset.fill || "").split(",").filter(Boolean).forEach(x => { const [t, a] = x.split(":"); f[t] = +a; });
      send(f);
    }
  });
  $("al-basket").addEventListener("change", ev => {
    const inp = ev.target.closest(".bk input"); if (!inp) return;
    const t = inp.closest("[data-t]").dataset.t, v = Math.round(+inp.value);
    if (!(v >= 1 && v <= 1000000)) { inp.value = basket[t]; say("Type a whole number of euros, 1 to 1 000 000.", true); return; }
    send(put(t, v));
  });
  $("al-addf").addEventListener("submit", ev => {
    ev.preventDefault(); const t = $("al-add").value.trim().toUpperCase(); if (!t) return;
    if (!/^[A-Z0-9.^=-]{1,15}$/.test(t)) { say("Type a ticker, for example XLV.", true); return; }
    send(t in basket ? Object.assign({}, basket) : put(t, D.new_row));
  });
  let lookup;  // suggestions from the US symbol list (nordic-desk universe)
  $("al-add").addEventListener("input", () => { clearTimeout(lookup); const q = $("al-add").value.trim(); if (q.length < 2) return;
    lookup = setTimeout(() => fetch("/api/universe?" + new URLSearchParams({q, kind: "all"}), {headers: {"X-Desk": "1"}}).then(r => r.ok ? r.json() : [])
      .then(items => $("al-addl").replaceChildren(...items.slice(0, 12).map(i => { const o = document.createElement("option"); o.value = i.symbol; o.label = i.name; return o; })))
      .catch(() => {}), 250); });
})();
