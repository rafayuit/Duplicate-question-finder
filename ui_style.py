"""Look & feel for the Streamlit app: CSS animations and small HTML helpers.

Only presentation lives here; no NLP logic. All user/corpus text is escaped
with html.escape before it is put into HTML.
"""
import html
import re

import streamlit as st

from dqf.text import normalize, stem

CSS = """
<style>
@keyframes fadeUp   { from {opacity:0; transform:translateY(14px);} to {opacity:1; transform:none;} }
@keyframes shimmer  { 0% {background-position:0% 50%;} 100% {background-position:200% 50%;} }
@keyframes growBar  { from {width:0;} }
@keyframes floatY   { 0%,100% {transform:translateY(0);} 50% {transform:translateY(-8px);} }
@keyframes pulse    { 0% {box-shadow:0 0 0 0 rgba(34,197,94,.55);} 70% {box-shadow:0 0 0 10px rgba(34,197,94,0);} 100% {box-shadow:0 0 0 0 rgba(34,197,94,0);} }
@keyframes ring     { from {stroke-dashoffset: var(--full);} }
@keyframes popIn    { 0% {transform:scale(.6); opacity:0;} 80% {transform:scale(1.06);} 100% {transform:scale(1); opacity:1;} }

.block-container { padding-top: 1.6rem; }

/* ---------- hero ---------- */
.hero { position:relative; overflow:hidden; border-radius:22px; padding:28px 32px 24px;
        background: radial-gradient(1200px 300px at 10% -20%, rgba(139,92,246,.35), transparent 60%),
                    radial-gradient(800px 300px at 100% 120%, rgba(6,182,212,.30), transparent 60%),
                    linear-gradient(135deg,#121833,#0d1226);
        border:1px solid rgba(139,92,246,.25); animation: fadeUp .7s ease both; margin-bottom: 18px; }
.hero h1 { font-size: 2.5rem; font-weight: 800; margin: 0 0 6px; line-height:1.1;
           background: linear-gradient(90deg,#a78bfa,#22d3ee,#f472b6,#a78bfa); background-size:200% auto;
           -webkit-background-clip:text; background-clip:text; color:transparent; animation: shimmer 6s linear infinite; }
.hero p  { color:#aab1cf; margin:0; font-size:1.02rem; }
.hero .pipeline { display:flex; gap:10px; flex-wrap:wrap; margin-top:14px; align-items:center; }
.hero .step { background:rgba(255,255,255,.06); border:1px solid rgba(255,255,255,.12); border-radius:999px;
              padding:5px 12px; font-size:.85rem; color:#dfe3f7; animation: fadeUp .6s ease both; }
.hero .arrow { color:#7c83a8; }
.floaters { position:absolute; right:26px; top:18px; display:flex; gap:8px; opacity:.9; }
.floaters span { font-family: ui-monospace, monospace; font-size:.8rem; padding:4px 8px; border-radius:8px;
                 background:rgba(139,92,246,.18); border:1px solid rgba(139,92,246,.4); color:#c4b5fd;
                 animation: floatY 3.2s ease-in-out infinite; }
.floaters span:nth-child(2){animation-delay:.4s; background:rgba(6,182,212,.16); border-color:rgba(6,182,212,.4); color:#67e8f9;}
.floaters span:nth-child(3){animation-delay:.8s; background:rgba(244,114,182,.16); border-color:rgba(244,114,182,.4); color:#f9a8d4;}
.floaters span:nth-child(4){animation-delay:1.2s;}
@media (max-width: 900px){ .floaters{display:none;} .hero h1{font-size:1.9rem;} }

/* ---------- streamlit widgets ---------- */
div[data-testid="stMetric"] { background: linear-gradient(160deg, rgba(139,92,246,.12), rgba(6,182,212,.06));
    border:1px solid rgba(139,92,246,.25); border-radius:16px; padding:14px 16px;
    transition: transform .2s ease, box-shadow .2s ease; animation: fadeUp .5s ease both; }
div[data-testid="stMetric"]:hover { transform: translateY(-3px); box-shadow: 0 10px 24px rgba(139,92,246,.18); }
div[data-testid="stMetricValue"] { font-weight: 800; }

.stButton > button { border-radius: 12px; font-weight: 600; transition: all .2s ease; }
.stButton > button[kind="primary"] { background: linear-gradient(90deg,#8b5cf6,#06b6d4); border:none; }
.stButton > button:hover { transform: translateY(-2px); box-shadow: 0 8px 20px rgba(139,92,246,.35); }

.stTextInput input, .stTextArea textarea { border-radius: 12px !important; }
button[data-baseweb="tab"] { font-weight: 600; transition: color .2s; }
div[data-testid="stExpander"] { border-radius: 14px; animation: fadeUp .4s ease both; }
div[data-testid="stAlert"] { border-radius: 14px; animation: fadeUp .4s ease both; }
section[data-testid="stSidebar"] { background: linear-gradient(180deg,#11162b,#0b1020); }

/* ---------- result cards ---------- */
.rcard { position:relative; border-radius:16px; padding:14px 18px 12px; margin:10px 0;
         background:#121831; border:1px solid rgba(255,255,255,.08);
         animation: fadeUp .5s ease both; transition: transform .2s ease, border-color .2s ease, box-shadow .2s; }
.rcard:hover { transform: translateY(-2px) scale(1.005); border-color: rgba(139,92,246,.5);
               box-shadow: 0 10px 26px rgba(0,0,0,.35); }
.rcard.dup { border-left: 4px solid #22c55e; }
.rcard.nodup { border-left: 4px solid #475069; }
.rcard .top { display:flex; justify-content:space-between; align-items:center; gap:12px; }
.rcard .rank { font-weight:800; color:#8b93b8; margin-right:10px; }
.rcard .text { font-size:1.05rem; color:#eef0fa; }
.rcard mark { background: rgba(250,204,21,.22); color:#fde68a; padding:0 3px; border-radius:4px; }
.rcard .meta { color:#8b93b8; font-size:.8rem; margin-top:6px; }
.badge { white-space:nowrap; font-size:.75rem; font-weight:700; padding:4px 10px; border-radius:999px; }
.badge.yes { background:rgba(34,197,94,.18); color:#4ade80; border:1px solid rgba(34,197,94,.5); animation: pulse 2s infinite; }
.badge.no  { background:rgba(148,163,184,.12); color:#94a3b8; border:1px solid rgba(148,163,184,.3); }
.bar { position:relative; height:8px; border-radius:999px; background:rgba(255,255,255,.07); margin-top:10px; overflow:visible; }
.bar .fill { height:100%; border-radius:999px; background: linear-gradient(90deg,#8b5cf6,#06b6d4);
             animation: growBar 1s cubic-bezier(.2,.8,.2,1) both; }
.bar .fill.yes { background: linear-gradient(90deg,#22c55e,#06b6d4); }
.bar .thr { position:absolute; top:-4px; width:2px; height:16px; background:#f472b6; border-radius:2px; }
.bar .thr::after { content:'threshold'; position:absolute; top:-16px; left:-22px; font-size:.62rem; color:#f9a8d4; }

/* ---------- compare gauge ---------- */
.gauge-wrap { display:flex; gap:22px; align-items:center; flex-wrap:wrap; animation: fadeUp .5s ease both; }
.gauge { position:relative; width:170px; height:170px; }
.gauge svg { transform: rotate(-90deg); }
.gauge .val { position:absolute; inset:0; display:flex; flex-direction:column; align-items:center; justify-content:center; }
.gauge .val b { font-size:2rem; font-weight:800; color:#eef0fa; }
.gauge .val small { color:#8b93b8; }
.gauge circle.prog { animation: ring 1.2s cubic-bezier(.2,.8,.2,1) both; }
.verdicts { display:flex; gap:14px; flex-wrap:wrap; }
.verdict { min-width:210px; border-radius:16px; padding:14px 18px; background:#121831;
           border:1px solid rgba(255,255,255,.08); animation: popIn .5s ease both; }
.verdict .lbl { color:#8b93b8; font-size:.8rem; }
.verdict .v { font-size:1.35rem; font-weight:800; margin-top:4px; }
.verdict.yes .v { color:#4ade80; } .verdict.no .v { color:#94a3b8; }
.chips { display:flex; flex-wrap:wrap; gap:6px; margin:6px 0 2px; }
.chip { font-family: ui-monospace, monospace; font-size:.8rem; padding:3px 8px; border-radius:8px;
        background:rgba(6,182,212,.12); border:1px solid rgba(6,182,212,.35); color:#a5f3fc; animation: popIn .35s ease both; }
.chip.shared { background:rgba(139,92,246,.18); border-color:rgba(139,92,246,.45); color:#ddd6fe; }
.contrib { margin:4px 0; }
.contrib .row { display:grid; grid-template-columns: 110px 1fr 60px; gap:10px; align-items:center; font-size:.88rem; margin:6px 0; }
.contrib .row .t { font-family: ui-monospace, monospace; color:#ddd6fe; }
.contrib .row .n { text-align:right; color:#aab1cf; }

/* ---------- page header (insights) ---------- */
.phead { border-radius:20px; padding:20px 26px; margin-bottom:14px; animation: fadeUp .6s ease both;
         background: linear-gradient(135deg, rgba(6,182,212,.18), rgba(139,92,246,.14)); border:1px solid rgba(6,182,212,.25); }
.phead h2 { margin:0; font-weight:800; font-size:1.8rem; }
.phead p { margin:4px 0 0; color:#aab1cf; }

/* ---------- empty state steps ---------- */
.steps { display:grid; grid-template-columns: repeat(3, 1fr); gap:14px; margin-top:10px; }
.stepc { border-radius:16px; padding:18px; background:#121831; border:1px solid rgba(255,255,255,.08);
         animation: fadeUp .6s ease both; transition: transform .2s, border-color .2s; }
.stepc:hover { transform: translateY(-3px); border-color: rgba(139,92,246,.45); }
.stepc .n { width:30px; height:30px; border-radius:50%; display:flex; align-items:center; justify-content:center; font-weight:800;
            background: linear-gradient(135deg,#8b5cf6,#06b6d4); color:white; margin-bottom:10px; }
.stepc b { display:block; margin-bottom:4px; color:#eef0fa; }
.stepc span { color:#9aa2c4; font-size:.9rem; }
@media (max-width: 900px){ .steps{grid-template-columns:1fr;} }

/* ---------- side panel & stat cards ---------- */
.panel { border-radius:16px; padding:16px 18px; background:#10162c; border:1px solid rgba(139,92,246,.22);
         animation: fadeUp .5s ease both; margin-bottom:12px; }
.panel h4 { margin:0 0 8px; font-size:1rem; color:#c4b5fd; }
.panel .kv { color:#aab1cf; font-size:.88rem; margin:4px 0; }
.panel .kv code { color:#e6e8f2; }
.stats { display:grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap:14px; margin:6px 0 14px; }
.stat { border-radius:18px; padding:16px 18px; background:#121831; border:1px solid rgba(255,255,255,.08); animation: popIn .5s ease both; }
.stat.best { border-color: rgba(34,197,94,.5); box-shadow: 0 0 0 1px rgba(34,197,94,.15) inset; }
.stat .lbl { color:#8b93b8; font-size:.82rem; }
.stat .big { font-size:2.1rem; font-weight:800; margin:2px 0;
             background: linear-gradient(90deg,#a78bfa,#22d3ee); -webkit-background-clip:text; background-clip:text; color:transparent; }
.stat .sub { color:#9aa2c4; font-size:.8rem; }
.case { border-radius:14px; padding:10px 14px; margin:8px 0; background:#121831; border-left:4px solid #f472b6;
        animation: fadeUp .4s ease both; font-size:.92rem; }
.case .q { color:#eef0fa; } .case .m { color:#8b93b8; font-size:.8rem; margin-top:4px; }
div[data-testid="stSegmentedControl"] button, div[data-testid="stButtonGroup"] button { border-radius: 12px !important; }
</style>
"""


def show(markup):
    """Render HTML; lines are stripped so Markdown never turns indented HTML into a code block."""
    st.markdown(" ".join(line.strip() for line in markup.splitlines()), unsafe_allow_html=True)


def inject():
    st.markdown(CSS, unsafe_allow_html=True)


def hero(n_questions, n_trigrams):
    show(f"""
<div class="hero">
  <div class="floaters"><span>' re'</span><span>'res'</span><span>'ese'</span><span>'set'</span></div>
  <h1>Duplicate Question Finder</h1>
  <p>Ask anything — we search {n_questions:,} real Quora questions for ones that mean the same.</p>
  <div class="pipeline">
    <span class="step" style="animation-delay:.1s">✍️ your question</span><span class="arrow">→</span>
    <span class="step" style="animation-delay:.25s">🔤 {n_trigrams:,} trigram index</span><span class="arrow">→</span>
    <span class="step" style="animation-delay:.4s">📐 TF-IDF cosine</span><span class="arrow">→</span>
    <span class="step" style="animation-delay:.55s">✅ duplicates + evidence</span>
  </div>
</div>""")


def highlight(text, shared_terms):
    """Wrap words of `text` whose stem is a shared TF-IDF term in <mark>."""
    terms = set(shared_terms)
    out = []
    for piece in re.split(r"(\s+)", text):
        norm = normalize(piece)
        hit = norm and any(stem(w) in terms for w in norm.split())
        out.append(f"<mark>{html.escape(piece)}</mark>" if hit else html.escape(piece))
    return "".join(out)


def score_bar(score, threshold, yes):
    pct = max(0.0, min(score, 1.0)) * 100
    return (f'<div class="bar"><div class="fill {"yes" if yes else ""}" style="width:{pct:.1f}%"></div>'
            f'<div class="thr" style="left:{threshold * 100:.1f}%"></div></div>')


def result_card(rank, r, threshold, analyzer):
    yes = r["crosses_threshold"]
    terms = [s["term"] for s in r["shared_terms"]] if analyzer == "word" else []
    text = highlight(r["text"], terms) if terms else html.escape(r["text"])
    badge = '<span class="badge yes">✓ DUPLICATE</span>' if yes else '<span class="badge no">not duplicate</span>'
    show(f"""
<div class="rcard {'dup' if yes else 'nodup'}" style="animation-delay:{0.06 * rank:.2f}s">
  <div class="top"><div><span class="rank">#{rank}</span><span class="text">{text}</span></div>{badge}</div>
  {score_bar(r['cosine'], threshold, yes)}
  <div class="meta">cosine <b>{r['cosine']:.3f}</b> · trigram Jaccard {r['trigram_jaccard']:.3f} ·
       {len(r['shared_trigrams'])} shared trigrams · qid {r['qid']}</div>
</div>""")


def gauge(score, threshold):
    r, stroke = 70, 14
    full = 2 * 3.14159 * r
    off = full * (1 - max(0.0, min(score, 1.0)))
    color = "url(#gy)" if score >= threshold else "url(#gp)"
    show(f"""
<div class="gauge"><svg width="170" height="170" viewBox="0 0 170 170">
  <defs><linearGradient id="gp" x1="0" x2="1"><stop offset="0" stop-color="#8b5cf6"/><stop offset="1" stop-color="#06b6d4"/></linearGradient>
        <linearGradient id="gy" x1="0" x2="1"><stop offset="0" stop-color="#22c55e"/><stop offset="1" stop-color="#06b6d4"/></linearGradient></defs>
  <circle cx="85" cy="85" r="{r}" fill="none" stroke="rgba(255,255,255,.08)" stroke-width="{stroke}"/>
  <circle class="prog" cx="85" cy="85" r="{r}" fill="none" stroke="{color}" stroke-width="{stroke}" stroke-linecap="round"
          stroke-dasharray="{full:.1f}" stroke-dashoffset="{off:.1f}" style="--full:{full:.1f}"/>
</svg><div class="val"><b>{score:.3f}</b><small>cosine · thr {threshold:.2f}</small></div></div>""")


def verdicts(ours, baseline):
    def card(label, yes, delay):
        return (f'<div class="verdict {"yes" if yes else "no"}" style="animation-delay:{delay}s">'
                f'<div class="lbl">{label}</div><div class="v">{"✓ DUPLICATE" if yes else "✗ not duplicate"}</div></div>')
    show('<div class="verdicts">' + card("Our method (TF-IDF cosine)", ours, .15)
                + card("Baseline (exact match)", baseline, .3) + "</div>")


def contributions(shared, prefix="+"):
    """Animated horizontal bars, one per shared term; bars add up to the cosine."""
    if not shared:
        return
    top = max(s["contribution"] for s in shared) or 1
    rows = "".join(
        f'<div class="row"><span class="t">{html.escape(s["term"])}</span>'
        f'<div class="bar" style="margin:0"><div class="fill" style="width:{100 * s["contribution"] / top:.1f}%;'
        f'animation-delay:{0.08 * i:.2f}s"></div></div><span class="n">{prefix}{s["contribution"]:.3f}</span></div>'
        for i, s in enumerate(shared))
    show(f'<div class="contrib">{rows}</div>')


def chips(items, shared=False, limit=80, quote=True):
    items = list(items)[:limit]
    if not items:
        return
    cls = "chip shared" if shared else "chip"
    show('<div class="chips">' + "".join(
        f'<span class="{cls}" style="animation-delay:{0.01 * i:.2f}s">{html.escape(repr(t) if quote else str(t))}</span>'
        for i, t in enumerate(items)) + "</div>")


def only_terms(label_a, a, label_b, b):
    """Two columns of plain chips for terms that appear on one side only."""
    c1, c2 = st.columns(2)
    with c1:
        st.caption(label_a)
        chips(a, quote=False) if a else st.caption("—")
    with c2:
        st.caption(label_b)
        chips(b, quote=False) if b else st.caption("—")


def page_header(title, subtitle):
    show(f'<div class="phead"><h2>{html.escape(title)}</h2><p>{html.escape(subtitle)}</p></div>')


def empty_steps():
    steps = [("Type a question", "Anything you would ask on a Q&amp;A forum, even with typos."),
             ("Trigram index finds candidates", "Questions sharing many 3-letter pieces are pulled from 500k+ records."),
             ("TF-IDF ranks them", "Cosine similarity scores each candidate; above the threshold = duplicate.")]
    show('<div class="steps">' + "".join(
        f'<div class="stepc" style="animation-delay:{0.12 * i:.2f}s"><div class="n">{i + 1}</div><b>{t}</b><span>{d}</span></div>'
        for i, (t, d) in enumerate(steps)) + "</div>")


def panel(title, rows):
    """rows: list of (label, value-html) pairs; values must already be escaped."""
    body = "".join(f'<div class="kv">{html.escape(k)}: {v}</div>' for k, v in rows)
    show(f'<div class="panel"><h4>{html.escape(title)}</h4>{body}</div>')


def stat_cards(cards):
    """cards: list of dicts with lbl, big, sub, best(bool)."""
    show('<div class="stats">' + "".join(
        f'<div class="stat {"best" if c.get("best") else ""}" style="animation-delay:{0.1 * i:.2f}s">'
        f'<div class="lbl">{html.escape(c["lbl"])}</div><div class="big">{html.escape(str(c["big"]))}</div>'
        f'<div class="sub">{html.escape(c.get("sub", ""))}</div></div>' for i, c in enumerate(cards)) + "</div>")


def case_card(c, method):
    score = c.get(method + "_score")
    show(f'<div class="case"><div class="q">“{html.escape(c["question1"])}” ⟷ “{html.escape(c["question2"])}”</div>'
         f'<div class="m">case {html.escape(str(c["case_id"]))} · expected <b>{c["expected"]}</b> · predicted '
         f'<b>{c[method]}</b>{"" if score is None else f" · score {score:.3f}"} · {html.escape(c.get("note", ""))}</div></div>')
