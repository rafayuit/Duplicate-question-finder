/* Duplicate Question Finder – frontend (vanilla JS, no build step).
   Every piece of user / corpus text goes through esc() before it touches innerHTML. */
(() => {
  "use strict";

  // ------------------------------------------------------------ helpers
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const fmt = (n) => Number(n).toLocaleString();
  const f3 = (n) => Number(n).toFixed(3);

  const settings = {
    analyzer: localStorage.getItem("dqf.analyzer") || "word",
    threshold: parseFloat(localStorage.getItem("dqf.thr") || "0.45"),
    top_n: parseInt(localStorage.getItem("dqf.top") || "10", 10),
  };
  const state = { mode: "search", lastFind: null, lastCompare: null, insTab: "dataset" };

  async function api(path, body) {
    const opts = body ? { method: "POST", headers: { "Content-Type": "application/json" },
                          body: JSON.stringify({ ...settings, ...body }) } : {};
    let res;
    try {
      res = await fetch(path, opts);
    } catch {
      throw new Error("Can't reach the server. Start it again with run.bat (or python server.py) and keep that window open.");
    }
    const data = await res.json().catch(() => ({ error: "Server returned an invalid response." }));
    if (!res.ok) throw new Error(data.error || `Request failed (${res.status})`);
    return data;
  }

  function toast(msg) {
    const t = document.createElement("div");
    t.className = "toast";
    t.textContent = msg;
    $("#toasts").appendChild(t);
    setTimeout(() => { t.style.transition = "opacity .3s"; t.style.opacity = "0"; }, 2600);
    setTimeout(() => t.remove(), 3000);
  }

  function showError(msg) {
    const e = $("#formError");
    e.textContent = "⚠️ " + msg;
    e.hidden = false;
  }
  const clearError = () => { $("#formError").hidden = true; };

  // ------------------------------------------------------- small widgets
  function ring(score, size, stroke, ok) {
    const r = (size - stroke) / 2, full = 2 * Math.PI * r;
    const off = full * (1 - Math.max(0, Math.min(score, 1)));
    const id = "g" + Math.random().toString(36).slice(2, 8);
    const [c1, c2] = ok ? ["#22c55e", "#06b6d4"] : ["#6d4aff", "#06b6d4"];
    return `<svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}">
      <defs><linearGradient id="${id}" x1="0" x2="1"><stop offset="0" stop-color="${c1}"/><stop offset="1" stop-color="${c2}"/></linearGradient></defs>
      <circle cx="${size / 2}" cy="${size / 2}" r="${r}" fill="none" stroke="var(--surface-2)" stroke-width="${stroke}"/>
      <circle class="ring-prog" cx="${size / 2}" cy="${size / 2}" r="${r}" fill="none" stroke="url(#${id})" stroke-width="${stroke}"
        stroke-linecap="round" stroke-dasharray="${full.toFixed(1)}" stroke-dashoffset="${off.toFixed(1)}" style="--full:${full.toFixed(1)}"/></svg>`;
  }

  function bars(items, key = "contribution", prefix = "+") {
    if (!items.length) return `<p class="muted small">No shared terms, so the cosine is 0.</p>`;
    const max = Math.max(...items.map((i) => i[key])) || 1;
    return `<div class="bars">${items.map((i, n) => `
      <div class="row"><span class="t" title="${esc(i.term)}">${esc(i.term)}</span>
        <div class="track"><div class="fill" style="width:${(100 * i[key] / max).toFixed(1)}%;animation-delay:${n * 70}ms"></div></div>
        <span class="n">${prefix}${f3(i[key])}</span></div>`).join("")}</div>`;
  }

  const tchips = (list, cls = "", quote = true, limit = 60) => list.length
    ? `<div class="tchips">${list.slice(0, limit).map((t, i) =>
        `<span class="tchip ${cls}" style="animation-delay:${i * 12}ms">${esc(quote ? `'${t}'` : t)}</span>`).join("")}
       ${list.length > limit ? `<span class="tchip">+${list.length - limit}</span>` : ""}</div>`
    : `<span class="muted small">—</span>`;

  // ------------------------------------------------------------ routing
  function route() {
    const page = (location.hash.replace("#/", "") || "finder").split("?")[0];
    const target = page === "insights" ? "insights" : "finder";
    $$(".page").forEach((p) => (p.hidden = p.id !== "page-" + target));
    $$(".links a").forEach((a) => a.classList.toggle("active", a.dataset.route === target));
    if (target === "insights") renderInsights();
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  // ---------------------------------------------------------- settings UI
  function initSettings() {
    const pop = $("#settings");
    $("#settingsBtn").onclick = (e) => { e.stopPropagation(); pop.hidden = !pop.hidden; };
    document.addEventListener("click", (e) => { if (!pop.contains(e.target)) pop.hidden = true; });
    $$("#analyzerSeg button").forEach((b) => {
      b.classList.toggle("on", b.dataset.v === settings.analyzer);
      b.onclick = () => {
        settings.analyzer = b.dataset.v;
        localStorage.setItem("dqf.analyzer", settings.analyzer);
        $$("#analyzerSeg button").forEach((x) => x.classList.toggle("on", x === b));
        rerun();
      };
    });
    const thr = $("#thr"), top = $("#topN");
    thr.value = settings.threshold; top.value = settings.top_n;
    $("#thrVal").textContent = settings.threshold.toFixed(2); $("#topVal").textContent = settings.top_n;
    thr.oninput = () => { $("#thrVal").textContent = Number(thr.value).toFixed(2); };
    top.oninput = () => { $("#topVal").textContent = top.value; };
    thr.onchange = () => { settings.threshold = Number(thr.value); localStorage.setItem("dqf.thr", thr.value); rerun(); };
    top.onchange = () => { settings.top_n = Number(top.value); localStorage.setItem("dqf.top", top.value); rerun(); };

    const theme = localStorage.getItem("dqf.theme") || "light";
    document.documentElement.dataset.theme = theme;
    $("#themeBtn").textContent = theme === "dark" ? "☀️" : "🌙";
    $("#themeBtn").onclick = () => {
      const t = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
      document.documentElement.dataset.theme = t;
      localStorage.setItem("dqf.theme", t);
      $("#themeBtn").textContent = t === "dark" ? "☀️" : "🌙";
    };
  }

  function rerun() {
    if (state.mode === "search" && state.lastFind) doFind(state.lastFind.query, true);
    if (state.mode === "compare" && state.lastCompare) doCompare(state.lastCompare.a, state.lastCompare.b, true);
  }

  // ============================================================== FINDER
  const FIND_EXAMPLES = ["How do I reset my password?", "How can I learn Python fast?",
                         "What is the best way to lose weight?", "How do I reset my passwrd?"];
  const CMP_EXAMPLES = [
    ["Password: reset vs change", "How do I reset my password?", "How can I change my password?"],
    ["Reset password vs router", "How do I reset my password?", "How do I reset my router?"],
    ["Facebook vs Instagram", "How do I delete my Facebook account?", "How do I delete my Instagram account?"],
  ];

  function setMode(mode) {
    state.mode = mode;
    $(".mode-toggle").classList.toggle("compare", mode === "compare");
    $$(".mode-toggle button").forEach((b) => b.classList.toggle("on", b.dataset.mode === mode));
    $("#searchForm").hidden = $("#findExamples").hidden = mode !== "search";
    $("#compareForm").hidden = $("#cmpExamples").hidden = mode !== "compare";
    clearError();
    if (mode === "search") state.lastFind ? renderFind(state.lastFind) : renderHow();
    else state.lastCompare ? renderCompare(state.lastCompare) : ($("#finderBody").innerHTML = "");
  }

  function renderHow() {
    const items = [
      ["✍️", "Ask anything", "Type a question the way you would on a forum. Typos and new words are fine."],
      ["🔤", "Trigram index finds candidates", "Every question is cut into 3-letter pieces. Questions sharing many pieces become candidates."],
      ["📐", "TF-IDF ranks them", "Cosine similarity scores each candidate. Above your threshold means duplicate, with the evidence shown."],
    ];
    $("#finderBody").innerHTML = `<div class="how">${items.map(([i, t, d], n) =>
      `<div class="how-card" style="animation-delay:${n * 110}ms"><div class="ic">${i}</div><h3>${t}</h3><p>${d}</p></div>`).join("")}</div>`;
  }

  function setBusy(form, busy, label) {
    const b = $("button[type=submit]", form);
    b.disabled = busy;
    b.innerHTML = busy ? `<span class="spinner"></span>Working…` : label;
  }

  async function doFind(query, quiet = false) {
    clearError();
    const form = $("#searchForm");
    setBusy(form, true);
    $("#finderBody").innerHTML = `<div class="layout"><div>${'<div class="skel"></div>'.repeat(4)}</div><div></div></div>`;
    try {
      const res = await api("/api/find", { query });
      state.lastFind = res;
      renderFind(res);
      const n = res.results.filter((r) => r.crosses_threshold).length;
      if (!quiet) toast(n ? `✅ ${n} likely duplicate${n > 1 ? "s" : ""} found` : "🔍 No duplicate above the threshold");
    } catch (e) {
      showError(e.message);
      state.lastFind = null;
      renderHow();
    } finally {
      setBusy(form, false, "Search");
    }
  }

  function renderFind(res) {
    const ev = res.trigram_evidence;
    const nDup = res.results.filter((r) => r.crosses_threshold).length;
    const kpis = [
      ["Query trigrams", ev.query_trigrams.length], ["Used for lookup", Object.keys(ev.used).length],
      ["Candidates found", res.n_candidates], ["Duplicates", nDup],
    ];
    const cards = res.results.map((r, i) => {
      const text = (r.segments || [[r.text, false]]).map(([p, hit]) => hit ? `<mark>${esc(p)}</mark>` : esc(p)).join("");
      return `<article class="rcard" style="animation-delay:${i * 60}ms">
        <div class="rhead" tabindex="0">
          <div class="mini-ring">${ring(r.cosine, 54, 6, r.crosses_threshold)}<b>${Math.round(r.cosine * 100)}</b></div>
          <div class="rbody"><div class="rtext">${text}</div>
            <div class="rmeta"><span>cosine ${f3(r.cosine)}</span><span>trigram Jaccard ${f3(r.trigram_jaccard)}</span>
              <span>${r.shared_trigrams.length} shared trigrams</span><span>qid ${esc(r.qid)}</span></div></div>
          <span class="pill ${r.crosses_threshold ? "yes" : "no"}">${r.crosses_threshold ? "✓ Duplicate" : "Not duplicate"}</span>
          <span class="chev">›</span>
        </div>
        <div class="rdetail"><div><div class="rdetail-inner">
          <div><p class="sub-h">Why this score — term contributions</p>${bars(r.shared_terms)}
               <p class="muted small">The bars add up to the cosine ${f3(r.cosine)}.</p></div>
          <div><p class="sub-h">Shared trigrams (${r.shared_trigrams.length})</p>${tchips(r.shared_trigrams, "hit")}
               <div class="two" style="margin-top:12px">
                 <div><p class="sub-h">Only in your question</p>${tchips(r.only_query, "word", false)}</div>
                 <div><p class="sub-h">Only in this one</p>${tchips(r.only_doc, "word", false)}</div></div></div>
        </div></div></div></article>`;
    }).join("");

    const weights = Object.entries(res.query_weights).slice(0, 10).map(([term, w]) => ({ term, w }));
    $("#finderBody").innerHTML = `
      <div class="summary">${kpis.map(([l, v], i) =>
        `<div class="kpi ${i === 3 && v ? "accent" : ""}" style="animation-delay:${i * 60}ms"><div class="l">${l}</div><div class="v">${fmt(v)}</div></div>`).join("")}</div>
      <div class="layout">
        <div>
          <div class="section-title"><h3>Results for “${esc(res.query)}”</h3><span>click a result to see the evidence</span></div>
          ${cards || `<div class="card empty">No question shares enough trigrams with this one.</div>`}
        </div>
        <aside class="aside">
          <div class="card"><h4>🧾 Query breakdown</h4>
            <div class="kv"><span>Normalised</span><code>${esc(res.normalized)}</code></div>
            <div class="kv"><span>Terms</span><code>${esc(res.terms.join(" · ")) || "—"}</code></div>
            <div class="kv"><span>Mode</span><code>${esc(res.analyzer)} · thr ${Number(res.threshold).toFixed(2)}</code></div>
          </div>
          ${res.baseline_exact_qid !== null ? `<div class="note ok">Exact-match baseline also finds qid ${esc(res.baseline_exact_qid)}.</div>`
                                           : `<div class="note">Exact-match baseline: no identical question in the corpus.</div>`}
          ${res.unfamiliar.length ? `<div class="note">🆕 Unfamiliar terms: <b>${esc(res.unfamiliar.join(", "))}</b> — not in the corpus, so they get the highest IDF but match nothing.</div>` : ""}
          <div class="card"><h4>⚖️ Query TF-IDF weights</h4>${bars(weights, "w", "")}</div>
          <div class="card"><h4>🔤 Trigram lookup</h4>
            <p class="sub-h">Used (${Object.keys(ev.used).length})</p>${tchips(Object.keys(ev.used), "hit", true, 40)}
            ${Object.keys(ev.skipped_common).length ? `<p class="sub-h" style="margin-top:12px">Skipped – too common</p>${tchips(Object.keys(ev.skipped_common))}` : ""}
            ${ev.unknown.length ? `<p class="sub-h" style="margin-top:12px">Not in index</p>${tchips(ev.unknown)}` : ""}
          </div>
        </aside>
      </div>`;
    $$(".rcard .rhead").forEach((h) => {
      const toggle = () => h.parentElement.classList.toggle("open");
      h.onclick = toggle;
      h.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); toggle(); } };
    });
  }

  // --------------------------------------------------------- compare
  async function doCompare(a, b, quiet = false) {
    clearError();
    const form = $("#compareForm");
    setBusy(form, true);
    try {
      const res = await api("/api/compare", { a, b });
      state.lastCompare = res;
      renderCompare(res);
      if (!quiet) toast(res.crosses_threshold ? "✅ Pair crosses the threshold" : "Pair stays below the threshold");
    } catch (e) {
      showError(e.message);
    } finally {
      setBusy(form, false, "Compare");
    }
  }

  function renderCompare(r) {
    const verdict = (l, yes, d) => `<div class="verdict ${yes ? "yes" : "no"}" style="animation-delay:${d}ms">
        <div class="l">${l}</div><div class="v">${yes ? "✓ Duplicate" : "✗ Not duplicate"}</div></div>`;
    $("#finderBody").innerHTML = `
      <div class="cmp-result">
        <div class="card gauge-card"><h4>TF-IDF cosine</h4>
          <div class="gauge">${ring(r.cosine, 190, 16, r.crosses_threshold)}
            <div class="val"><b>${f3(r.cosine)}</b><small>threshold ${Number(r.threshold).toFixed(2)}</small></div></div>
          <p class="muted small">Trigram Jaccard ${f3(r.trigram_jaccard)} · ${esc(r.analyzer)} terms</p>
        </div>
        <div class="card">
          <div class="verdicts">${verdict("Our method (TF-IDF cosine)", r.crosses_threshold, 100)}
                                ${verdict("Baseline (exact match)", r.baseline_exact_match, 220)}</div>
          <p class="sub-h">How each shared term adds up to the cosine</p>${bars(r.shared_terms)}
          ${r.unfamiliar.length ? `<div class="note" style="margin-top:12px">🆕 Unfamiliar terms: <b>${esc(r.unfamiliar.join(", "))}</b></div>` : ""}
        </div>
      </div>
      <div class="two" style="margin-bottom:14px">
        <div class="card"><h4>Only in A</h4>${tchips(r.only_a, "word", false)}</div>
        <div class="card"><h4>Only in B</h4>${tchips(r.only_b, "word", false)}</div>
      </div>
      <div class="card" style="margin-bottom:14px"><h4>Shared trigrams (${r.shared_trigrams.length})</h4>${tchips(r.shared_trigrams, "hit")}</div>
      ${batchBox()}`;
    bindBatch();
  }

  function batchBox() {
    return `<details class="batch"><summary>🧪 Threshold check across many pairs</summary>
      <p class="muted small">One pair per line, separated by <code>|</code>.</p>
      <textarea id="batchText" rows="4">How do I reset my password? | How can I change my password?
How do I reset my password? | How do I reset my router?</textarea>
      <button class="btn ghost" id="batchBtn">Check pairs</button><div id="batchOut" style="margin-top:12px"></div></details>`;
  }

  function bindBatch() {
    $("#batchBtn").onclick = async () => {
      const pairs = $("#batchText").value.split("\n").filter((l) => l.includes("|")).map((l) => l.split("|", 2));
      try {
        const { rows } = await api("/api/compare_batch", { pairs });
        $("#batchOut").innerHTML = `<div class="table-wrap"><table><tr><th>A</th><th>B</th><th>Cosine</th><th>Duplicate?</th><th>Exact match</th></tr>
          ${rows.map((x) => `<tr><td>${esc(x.a)}</td><td>${esc(x.b)}</td>${x.error ? `<td colspan="3">⚠️ ${esc(x.error)}</td>`
            : `<td>${f3(x.cosine)}</td><td>${x.crosses_threshold ? "✅ yes" : "no"}</td><td>${x.exact_match ? "yes" : "no"}</td>`}</tr>`).join("")}</table></div>`;
      } catch (e) { toast("⚠️ " + e.message); }
    };
  }

  function initFinder() {
    $$(".mode-toggle button").forEach((b) => (b.onclick = () => setMode(b.dataset.mode)));
    $("#searchForm").onsubmit = (e) => { e.preventDefault(); doFind($("#q").value); };
    $("#compareForm").onsubmit = (e) => { e.preventDefault(); doCompare($("#qa").value, $("#qb").value); };
    $("#swapBtn").onclick = () => { const a = $("#qa").value; $("#qa").value = $("#qb").value; $("#qb").value = a; };
    $("#findExamples").innerHTML = `<span class="muted small" style="align-self:center">Try:</span>` +
      FIND_EXAMPLES.map((q) => `<button class="chip-btn" data-q="${esc(q)}">${esc(q)}</button>`).join("");
    $$("#findExamples .chip-btn").forEach((b) => (b.onclick = () => { $("#q").value = b.dataset.q; doFind(b.dataset.q); }));
    $("#cmpExamples").innerHTML = CMP_EXAMPLES.map(([l, a, b], i) =>
      `<button class="chip-btn" data-i="${i}">${esc(l)}</button>`).join("");
    $$("#cmpExamples .chip-btn").forEach((btn) => (btn.onclick = () => {
      const [, a, b] = CMP_EXAMPLES[btn.dataset.i];
      $("#qa").value = a; $("#qb").value = b; doCompare(a, b);
    }));
    $$("#compareForm textarea").forEach((t) => t.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); $("#compareForm").requestSubmit(); }
    }));
    renderHow();
  }

  // ============================================================ INSIGHTS
  function initInsights() {
    $$("#insTabs button").forEach((b) => (b.onclick = () => {
      state.insTab = b.dataset.tab;
      $$("#insTabs button").forEach((x) => x.classList.toggle("on", x === b));
      renderInsights();
    }));
  }

  async function renderInsights() {
    const body = $("#insBody");
    body.innerHTML = `<div class="stats">${'<div class="skel" style="height:96px"></div>'.repeat(4)}</div>`;
    try {
      if (state.insTab === "dataset") await renderDataset(body);
      else if (state.insTab === "evaluation") await renderEvaluation(body);
      else await renderHistory(body);
    } catch (e) {
      body.innerHTML = `<div class="card empty">⚠️ ${esc(e.message)}</div>`;
    }
  }

  const stat = (l, v, s, best, i) => `<div class="stat ${best ? "best" : ""}" style="animation-delay:${i * 70}ms">
      <div class="l">${esc(l)}</div><div class="v">${esc(v)}</div><div class="s">${esc(s)}</div></div>`;

  async function renderDataset(body) {
    const [st, qs] = await Promise.all([api("/api/stats"), api("/api/questions")]);
    const g = st.import_log || {};
    body.innerHTML = `
      <div class="stats">
        ${stat("Rows read (pairs)", fmt(g.rows_read || 0), "from the Kaggle CSV", false, 0)}
        ${stat("Accepted questions", fmt(g.accepted || 0), "unique · IDs + original text kept", true, 1)}
        ${stat("Skipped blank", fmt(g.skipped_blank || 0), "empty or symbols only", false, 2)}
        ${stat("Skipped duplicates", fmt(g.skipped_duplicate || 0), "same text, other qid", false, 3)}
        ${stat("Skipped bad rows", fmt(g.skipped_bad_row || 0), "missing id / label", false, 4)}
        ${stat("Distinct trigrams", fmt(st.trigrams), "in the inverted index", false, 5)}
      </div>
      <div class="toolbar"><input class="input" id="qidIn" placeholder="Look up a qid, e.g. 1" inputmode="numeric">
        <button class="btn ghost" id="qidBtn">Look up</button>
        <span class="muted small">Imported from <code>${esc(g.source_file || "?")}</code> · ${esc(g.ts || "")}</span></div>
      <div id="qidOut"></div>
      <div class="table-wrap" style="max-height:460px"><table><tr><th>qid</th><th>Original text</th><th>Normalised</th></tr>
        ${qs.rows.map((r) => `<tr><td>${esc(r.qid)}</td><td>${esc(r.original_text)}</td><td class="muted">${esc(r.norm_text)}</td></tr>`).join("")}
      </table></div><div style="height:48px"></div>`;
    const look = async () => {
      try {
        const { rows } = await api("/api/questions?qid=" + encodeURIComponent($("#qidIn").value.trim()));
        $("#qidOut").innerHTML = `<div class="note ${rows.length ? "ok" : ""}" style="margin-bottom:14px">${rows.length
          ? `qid ${esc(rows[0].qid)}: <b>${esc(rows[0].original_text)}</b>` : "No question with that qid (it may have been skipped as a duplicate)."}</div>`;
      } catch (e) { $("#qidOut").innerHTML = `<div class="form-error" style="margin:0 0 14px">⚠️ ${esc(e.message)}</div>`; }
    };
    $("#qidBtn").onclick = look;
    $("#qidIn").onkeydown = (e) => { if (e.key === "Enter") look(); };
  }

  async function renderEvaluation(body) {
    const rep = await api("/api/evaluation");
    const names = { tfidf_word: "TF-IDF · word terms", tfidf_char: "TF-IDF · char trigrams", exact_match_baseline: "Exact match (baseline)" };
    const keys = Object.keys(rep.methods);
    const best = keys.reduce((a, b) => (rep.methods[b].f1 > rep.methods[a].f1 ? b : a));
    let sel = best;
    const draw = () => {
      const wrong = rep.cases.filter((c) => c[sel] !== c.expected);
      $("#mist").innerHTML = `<p class="muted small">${wrong.length} mistakes out of ${rep.n_cases}</p>` + wrong.map((c, i) =>
        `<div class="mistake" style="animation-delay:${i * 30}ms"><div class="q">“${esc(c.question1)}” ⟷ “${esc(c.question2)}”</div>
          <div class="m">case ${esc(c.case_id)} · expected <b>${c.expected}</b> · predicted <b>${c[sel]}</b>
          ${c[sel + "_score"] !== undefined ? ` · score ${f3(c[sel + "_score"])}` : ""} · ${esc(c.note)}</div></div>`).join("");
      $$("#methodTabs button").forEach((b) => b.classList.toggle("on", b.dataset.k === sel));
    };
    body.innerHTML = `
      <p class="muted">${rep.n_cases} unseen hand-written cases · threshold tuned on ${fmt(rep.n_dev_pairs)} Kaggle dev pairs</p>
      <div class="stats">${keys.map((k, i) => {
        const m = rep.methods[k];
        return stat(names[k] || k, "F1 " + f3(m.f1), `P ${m.precision.toFixed(2)} · R ${m.recall.toFixed(2)} · thr ${m.threshold ?? "—"}`, k === best, i);
      }).join("")}</div>
      <div class="toolbar"><span class="sub-h" style="margin:0">Mistakes of</span>
        <div class="tabs" id="methodTabs">${keys.map((k) => `<button data-k="${k}">${esc(names[k] || k)}</button>`).join("")}</div></div>
      <div id="mist"></div><div style="height:48px"></div>`;
    $$("#methodTabs button").forEach((b) => (b.onclick = () => { sel = b.dataset.k; draw(); }));
    draw();
  }

  async function renderHistory(body) {
    const { items } = await api("/api/history");
    if (!items.length) { body.innerHTML = `<div class="card empty">No searches yet — try the Finder.</div>`; return; }
    body.innerHTML = `<p class="muted small">Saved in data/dqf.sqlite — still here after a restart.</p>
      <div class="timeline">${items.map((h, i) => h.kind === "find"
        ? `<div class="item" style="animation-delay:${i * 30}ms"><div class="ico">🔎</div><div>
            <div class="ttl">${esc(h.query)}</div>
            <div class="meta">${esc(h.ts)} · ${esc(h.analyzer)} · thr ${Number(h.threshold).toFixed(2)} · ${h.n_dup} duplicate(s)</div>
            ${h.top.length ? `<div class="muted small" style="margin-top:6px">Top match: ${esc(h.top[0].text)} (${f3(h.top[0].cosine)})</div>` : ""}</div></div>`
        : `<div class="item" style="animation-delay:${i * 30}ms"><div class="ico">⚖️</div><div>
            <div class="ttl">${esc(h.query)} ⟷ ${esc(h.query2)}</div>
            <div class="meta">${esc(h.ts)} · cosine ${f3(h.cosine)} · ${h.crosses_threshold ? "✓ duplicate" : "not duplicate"}</div></div></div>`
      ).join("")}</div><div style="height:48px"></div>`;
  }

  // ---------------------------------------------------------------- boot
  async function boot() {
    initSettings();
    initFinder();
    initInsights();
    window.addEventListener("hashchange", route);
    route();
    try {
      const st = await api("/api/stats");
      $("#corpusPill").textContent = `${fmt(st.questions)} questions indexed`;
      $("#heroSub").textContent = `Search ${fmt(st.questions)} real Quora questions for ones that mean the same thing.`;
    } catch (e) {
      $("#corpusPill").textContent = "No data";
      showError(e.message);
    }
  }
  boot();
})();
