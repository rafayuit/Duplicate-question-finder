"""Optional older Streamlit UI (the main app is server.py).  Run:  streamlit run streamlit_app.py

  🔎 Finder   – search the corpus for duplicates, or compare two questions
  📊 Insights – dataset import report, evaluation results, saved history
"""
import html
import json
import os

import pandas as pd
import streamlit as st

from dqf import storage
from dqf.evaluation import default_paths
from dqf.finder import DEFAULT_THRESHOLD, DuplicateFinder, InvalidInput, is_built
import ui_style as ui

st.set_page_config(page_title="Duplicate Question Finder", page_icon="🔎", layout="wide")
ui.inject()

if not is_built():
    ui.hero(0, 0)
    st.error("No dataset imported yet. Download the Kaggle CSV and run:\n\n"
             "`python scripts/import_data.py data/raw/questions.csv`\n\nSee README.md.")
    st.stop()


@st.cache_resource(show_spinner="Loading saved index from disk ...")
def load_finder():
    return DuplicateFinder()


finder = load_finder()

# ------------------------------------------------------------ shared sidebar
with st.sidebar:
    st.header("⚙️ Settings")
    analyzer = st.radio("TF-IDF terms", ["word", "char"], key="analyzer", horizontal=True,
                        help="word = stemmed words without stop-words; char = character trigrams")
    threshold = st.slider("Duplicate threshold (cosine)", 0.05, 0.95, DEFAULT_THRESHOLD, 0.01,
                          key="threshold")
    top_n = st.slider("Results to show", 3, 30, 10, key="top_n")
    finder.analyzer = analyzer
    st.divider()
    st.metric("Indexed questions", f"{len(finder.qids):,}")
    st.metric("Distinct trigrams", f"{len(finder.index.vocab):,}")


def show_terms(shared, label_a="w(query)", label_b="w(doc)"):
    if not shared:
        st.info("No shared TF-IDF terms → cosine is 0.")
        return
    df = pd.DataFrame(shared).rename(columns={"w_query": label_a, "w_doc": label_b})
    st.dataframe(df, hide_index=True, width="stretch")


def esc(x):
    return html.escape(str(x))


# =================================================================== PAGE 1
FIND_EXAMPLES = ["How do I reset my password?", "How can I learn Python fast?",
                 "What is the best way to lose weight?", "How do I reset my passwrd?"]
CMP_EXAMPLES = {
    "reset vs change password": ("How do I reset my password?", "How can I change my password?"),
    "reset password vs router": ("How do I reset my password?", "How do I reset my router?"),
    "Facebook vs Instagram": ("How do I delete my Facebook account?", "How do I delete my Instagram account?"),
}


def _set_query(q):
    st.session_state["q"] = q
    st.session_state["run_find"] = True


def _set_pair(a, b):
    st.session_state["qa"], st.session_state["qb"] = a, b
    st.session_state["run_cmp"] = True


def run_find():
    try:
        with st.spinner("Looking up trigrams and ranking candidates ..."):
            res = finder.find(st.session_state.get("q", ""), top_n=top_n, threshold=threshold)
        n_dup = sum(r["crosses_threshold"] for r in res["results"])
        st.toast(f"{n_dup} likely duplicate(s) among {res['n_candidates']} candidates",
                 icon="✅" if n_dup else "🔍")
        st.session_state["find_res"] = res
    except InvalidInput as e:
        st.warning(f"⚠️ {e}")
        st.session_state.pop("find_res", None)


def run_compare():
    try:
        st.session_state["cmp_res"] = finder.compare(st.session_state.get("qa", ""),
                                                     st.session_state.get("qb", ""), threshold=threshold)
    except InvalidInput as e:
        st.warning(f"⚠️ {e}")
        st.session_state.pop("cmp_res", None)


def search_view():
    with st.form("find_form", border=False):
        c1, c2 = st.columns([6, 1], vertical_alignment="bottom")
        c1.text_input("Type a new question", key="q", placeholder="e.g. How do I reset my password?")
        submitted = c2.form_submit_button("🔎 Search", type="primary", width="stretch")
    st.caption("Try one:")
    cols = st.columns(len(FIND_EXAMPLES))
    for col, ex in zip(cols, FIND_EXAMPLES):
        col.button(ex, on_click=_set_query, args=(ex,), width="stretch", key=f"ex_{ex}")

    if submitted or st.session_state.pop("run_find", False):
        run_find()

    res = st.session_state.get("find_res")
    if not res:
        ui.empty_steps()
        return

    ev = res["trigram_evidence"]
    n_dup = sum(r["crosses_threshold"] for r in res["results"])
    c = st.columns(4)
    c[0].metric("Query trigrams", len(ev["query_trigrams"]))
    c[1].metric("Used in index lookup", len(ev["used"]))
    c[2].metric("Candidates from index", res["n_candidates"])
    c[3].metric("Above threshold", n_dup)

    left, right = st.columns([2.3, 1], gap="large")
    with right:
        exact = (f'<b style="color:#4ade80">yes – qid {res["baseline_exact_qid"]}</b>'
                 if res["baseline_exact_qid"] is not None else "no identical question")
        ui.panel("🧾 Query breakdown", [
            ("Normalised", f"<code>{esc(res['normalized'])}</code>"),
            ("TF-IDF terms", " ".join(f"<code>{esc(t)}</code>" for t in res["terms"]) or "—"),
            ("Mode", f"<code>{esc(res['analyzer'])}</code> · threshold <code>{res['threshold']:.2f}</code>"),
            ("Exact-match baseline", exact),
        ])
        if res["unfamiliar"]:
            st.info("Unfamiliar terms (not in corpus): " + ", ".join(res["unfamiliar"]))
        st.markdown("**Query TF-IDF weights** (tf × idf)")
        ui.contributions([{"term": t, "contribution": w}
                          for t, w in list(res["query_weights"].items())[:12]], prefix="")
        st.markdown(f"**Trigrams used in lookup** ({len(ev['used'])})")
        ui.chips(list(ev["used"]), shared=True, limit=40)
        if ev["skipped_common"]:
            st.markdown(f"**Skipped as too common** ({len(ev['skipped_common'])})")
            ui.chips(list(ev["skipped_common"]), limit=40)
        if ev["unknown"]:
            st.markdown(f"**Not in index** ({len(ev['unknown'])})")
            ui.chips(ev["unknown"], limit=40)

    with left:
        st.markdown(f"#### Results for “{res['query']}”")
        st.caption("Highlighted words = shared TF-IDF terms · bar = cosine · pink line = threshold")
        if not res["results"]:
            st.warning("No candidate shares enough trigrams with this question.")
        for i, r in enumerate(res["results"]):
            ui.result_card(i + 1, r, res["threshold"], res["analyzer"])
            with st.expander(f"Evidence for #{i + 1}  (qid {r['qid']})"):
                st.write("**How each shared term adds up to the cosine:**")
                ui.contributions(r["shared_terms"])
                show_terms(r["shared_terms"])
                st.write(f"**{len(r['shared_trigrams'])} shared trigrams:**")
                ui.chips(r["shared_trigrams"], shared=True)
                ui.only_terms("Only in query", r["only_query"], "Only in candidate", r["only_doc"])
        if res["results"]:
            with st.expander("📋 Table view"):
                st.dataframe(pd.DataFrame([{
                    "rank": i + 1, "qid": r["qid"], "question (original text)": r["text"],
                    "cosine": r["cosine"], "duplicate?": "✅ yes" if r["crosses_threshold"] else "no",
                    "trigram Jaccard": r["trigram_jaccard"],
                } for i, r in enumerate(res["results"])]), hide_index=True, width="stretch")


def compare_view():
    st.caption("Acceptance examples:")
    cols = st.columns(len(CMP_EXAMPLES))
    for col, (name, (a, b)) in zip(cols, CMP_EXAMPLES.items()):
        col.button(name, on_click=_set_pair, args=(a, b), width="stretch", key=f"cmp_{name}")
    with st.form("cmp_form", border=False):
        a, b = st.columns(2)
        a.text_input("Question A", key="qa", placeholder="How do I reset my password?")
        b.text_input("Question B", key="qb", placeholder="How can I change my password?")
        submitted = st.form_submit_button("⚖️ Compare", type="primary")
    if submitted or st.session_state.pop("run_cmp", False):
        run_compare()

    r = st.session_state.get("cmp_res")
    if r:
        g, v = st.columns([1, 2.4], gap="large")
        with g:
            ui.gauge(r["cosine"], r["threshold"])
        with v:
            ui.verdicts(r["crosses_threshold"], r["baseline_exact_match"])
            st.write("")
            st.write("**How each shared term adds up to the cosine:**")
            ui.contributions(r["shared_terms"])
            if not r["shared_terms"]:
                st.info("No shared TF-IDF terms → cosine is 0.")
        ui.only_terms("Only in A", r["only_a"], "Only in B", r["only_b"])
        if r["unfamiliar"]:
            st.info(f"Unfamiliar terms: {', '.join(r['unfamiliar'])}")
        st.write(f"**Trigram Jaccard {r['trigram_jaccard']}** – {len(r['shared_trigrams'])} shared trigrams:")
        ui.chips(r["shared_trigrams"], shared=True)
        with st.expander("Term weights table"):
            show_terms(r["shared_terms"], "w(A)", "w(B)")

    with st.expander("🧪 Threshold check across several pairs"):
        st.caption("One pair per line, separated by `|`")
        batch = st.text_area("Pairs", "How do I reset my password? | How can I change my password?\n"
                             "How do I reset my password? | How do I reset my router?",
                             label_visibility="collapsed")
        if st.button("Check pairs"):
            rows = []
            for line in batch.splitlines():
                if "|" not in line:
                    continue
                qa, qb = line.split("|", 1)
                try:
                    c = finder.compare(qa, qb, threshold=threshold, save=False)
                    rows.append({"A": qa.strip(), "B": qb.strip(), "cosine": c["cosine"],
                                 "crosses threshold": "✅ yes" if c["crosses_threshold"] else "no",
                                 "exact match": c["baseline_exact_match"]})
                except InvalidInput as e:
                    rows.append({"A": qa.strip(), "B": qb.strip(), "cosine": None,
                                 "crosses threshold": f"⚠️ {e}", "exact match": None})
            st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")


def finder_page():
    ui.hero(len(finder.qids), len(finder.index.vocab))
    mode = st.segmented_control("Mode", ["🔎 Search the corpus", "⚖️ Compare two questions"],
                                default="🔎 Search the corpus", key="mode",
                                label_visibility="collapsed")
    if mode == "⚖️ Compare two questions":
        compare_view()
    else:
        search_view()


# =================================================================== PAGE 2
def dataset_tab():
    log = storage.last_import(finder.con)
    if log:
        ui.stat_cards([
            {"lbl": "CSV rows (pairs) read", "big": f"{log['rows_read']:,}", "sub": "from the Kaggle file"},
            {"lbl": "Accepted questions", "big": f"{log['accepted']:,}", "sub": "unique, IDs + original text kept",
             "best": True},
            {"lbl": "Skipped blank", "big": f"{log['skipped_blank']:,}", "sub": "empty or symbols only"},
            {"lbl": "Skipped exact duplicates", "big": f"{log['skipped_duplicate']:,}",
             "sub": "same text, other qid"},
            {"lbl": "Skipped bad rows", "big": f"{log['skipped_bad_row']:,}", "sub": "missing id / label"},
        ])
        st.caption(f"Imported from `{log['source_file']}` at {log['ts']} · {log['pairs_kept']:,} labelled pairs kept")
    c1, c2 = st.columns([1, 2], vertical_alignment="bottom")
    lookup = c1.number_input("Look up a question by qid", min_value=0, step=1)
    if lookup:
        found = storage.get_questions(finder.con, [int(lookup)])
        c2.info(found.get(int(lookup), "No question with that qid (may have been skipped)."))
    sample = finder.con.execute("SELECT qid, original_text, norm_text FROM questions LIMIT 100").fetchall()
    st.dataframe(pd.DataFrame(sample, columns=["qid", "original_text", "norm_text"]),
                 hide_index=True, width="stretch")


def evaluation_tab():
    _, out_dir = default_paths()
    path = os.path.join(out_dir, "evaluation.json")
    if not os.path.exists(path):
        st.info("Run `python scripts/evaluate.py` to produce results.")
        return
    with open(path, encoding="utf-8") as f:
        rep = json.load(f)
    names = {"tfidf_word": "TF-IDF · word terms", "tfidf_char": "TF-IDF · char trigrams",
             "exact_match_baseline": "Exact match (baseline)"}
    best = max(rep["methods"], key=lambda k: rep["methods"][k]["f1"])
    st.caption(f"{rep['n_cases']} unseen hand-written cases · threshold tuned on "
               f"{rep['n_dev_pairs']:,} Kaggle dev pairs")
    ui.stat_cards([{
        "lbl": names.get(k, k), "big": f"F1 {m['f1']:.3f}",
        "sub": f"P {m['precision']:.2f} · R {m['recall']:.2f} · thr {m['threshold']}", "best": k == best}
        for k, m in rep["methods"].items()])
    method = st.segmented_control("Show mistakes of", list(rep["methods"]), default=best,
                                  format_func=lambda k: names.get(k, k), key="eval_method")
    if method:
        wrong = [c for c in rep["cases"] if c[method] != c["expected"]]
        st.markdown(f"**{len(wrong)} mistakes** out of {rep['n_cases']}")
        for c in wrong:
            ui.case_card(c, method)
    with st.expander("📋 All cases"):
        st.dataframe(pd.DataFrame(rep["cases"]), hide_index=True, width="stretch")


def history_tab():
    st.caption("Saved in data/dqf.sqlite – still here after the app restarts.")
    hist = storage.load_results(finder.con, 30)
    if not hist:
        st.info("No searches yet. Try the Finder page.")
    for h in hist:
        icon = "🔎" if h["kind"] == "find" else "⚖️"
        title = h["query"] if h["kind"] == "find" else f"{h['query']}  ⟷  {h['query2']}"
        with st.expander(f"{icon} {title}   ·   {h['ts']}"):
            res = h["result"]
            if h["kind"] == "find":
                st.dataframe(pd.DataFrame([{k: r[k] for k in ("qid", "text", "cosine", "crosses_threshold")}
                                           for r in res["results"]]), hide_index=True, width="stretch")
            else:
                st.write(f"cosine **{res['cosine']}** – duplicate: **{res['crosses_threshold']}**")


def insights_page():
    ui.page_header("📊 Insights", "Where the data came from, how well the method scores, and everything you searched.")
    t1, t2, t3 = st.tabs(["📦 Dataset", "📊 Evaluation", "🕘 History"])
    with t1:
        dataset_tab()
    with t2:
        evaluation_tab()
    with t3:
        history_tab()


pg = st.navigation([
    st.Page(finder_page, title="Finder", icon="🔎", url_path="finder", default=True),
    st.Page(insights_page, title="Insights", icon="📊", url_path="insights"),
], position="top")
pg.run()
