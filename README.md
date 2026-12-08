---
title: Duplicate Question Finder
emoji: 🔎
colorFrom: indigo
colorTo: blue
sdk: docker
app_port: 7860
pinned: false
short_description: Trigram index + TF-IDF cosine duplicate question search
---

# Duplicate Question Finder — CIC-401 NLP Assignment (Option 2)

Type a new question and the app finds questions already asked that mean the same thing.

1. **Candidate search — character-trigram inverted index** (`dqf/trigram_index.py`).
   Every question is split into three-character sequences (`" re"`, `"res"`, `"ese"` …). The index maps each trigram
   to the list of questions containing it. A query's posting lists are merged to count shared trigrams, and the top
   200 by Jaccard overlap become candidates. Typos like *passwrd* still share most trigrams.
2. **Ranking — TF-IDF cosine similarity** (`dqf/tfidf.py`). Candidates are re-ranked by cosine similarity of TF-IDF
   vectors. The app shows how much each shared term adds to the score, and whether the pair crosses the threshold.
3. **Baseline — exact matching** (`dqf/finder.py: exact_match`): a pair counts as duplicate only if the normalised
   texts are identical. Both are compared with F1.

Both methods are written from scratch with Python, `re`, `math` and `numpy`. No scikit-learn vectorizer, search
engine, pretrained model or AI API is used for them.

---

## Team and contributions

| Member | Roll no. | Owns (code) | Demo feature |
|---|---|---|---|
| Abdul Rafay | 23SP-098-CS | `dqf/importer.py`, `dqf/storage.py`, `scripts/import_data.py`, Insights → Dataset & History | Import + cleaning counts, IDs, persistence after restart |
| Sufyan Ahmed | 23SP-090-CS | `dqf/trigram_index.py`, `dqf/text.py` (`char_trigrams`), Finder → "Trigram lookup" panel | Trigram candidate search, skipped/unknown trigrams |
| Ali Abid | 23SP-075-CS | `dqf/tfidf.py`, `dqf/evaluation.py`, `scripts/evaluate.py`, Finder → Compare, Insights → Evaluation | TF-IDF contributions, threshold, F1 vs baseline |

The web layer – `server.py` (Flask JSON API) and
`web/` (HTML, CSS, JavaScript) – only calls the `dqf` package and contains no NLP logic.

---

## Dataset

| | |
|---|---|
| Name | Quora Question Pairs |
| URL | https://www.kaggle.com/datasets/quora/question-pairs-dataset |
| File | `questions.csv` (the competition file `train.csv` from https://www.kaggle.com/c/quora-question-pairs has the same columns and also works) |
| Version | Version 2 (last updated 2 Feb 2017), downloaded 8 Dec 2026 |
| License | "Other (specified in description)": *the data is subject to Quora's Terms of Service, allowing for non-commercial use* |
| Fields | `id` (pair id), `qid1`, `qid2` (question ids), `question1`, `question2` (original text), `is_duplicate` (0/1) |
| Size | 404,351 pairs, 60.7 MB; 525,791 usable unique questions after cleaning (minimum required: 20,000) |

### Import command

```powershell
# Option 1 – no Kaggle account needed (public dataset):
curl.exe -L -o data/raw/qpd.zip https://www.kaggle.com/api/v1/datasets/download/quora/question-pairs-dataset
tar -xf data/raw/qpd.zip -C data/raw
# Option 2 – Kaggle CLI (needs kaggle.json in %USERPROFILE%\.kaggle\):
kaggle datasets download -d quora/question-pairs-dataset -p data/raw --unzip

python scripts/import_data.py data/raw/questions.csv
```

The import prints and saves (table `import_log`, shown on **Insights → Dataset**):

* `rows_read` – pairs read from the CSV
* `accepted` – unique questions stored, with their **original qid and original text**
* `skipped_blank` – empty or symbol-only questions
* `skipped_duplicate` – exact duplicate text under another qid (pairs that used it are re-mapped to the kept qid)
* `skipped_bad_row` – rows with a missing or non-numeric id or label

Our import summary (8 Dec 2026, about 38 s including the index build):

| rows_read | question_slots | accepted | skipped_blank | skipped_duplicate | skipped_bad_row | pairs_kept |
|---|---|---|---|---|---|---|
| 404,351 | 808,702 | **525,791** | 23 | 263,987 | 0 | 404,328 |

`question_slots` = 2 questions per pair. In this version of the file the same question text often appears under
different qids, so those count as exact duplicates. The first qid is kept, and pairs that used the other qids are
re-mapped to it, so no labelled pair is lost. Only the 23 pairs with a blank question are dropped.

---

## Setup and run (fresh Windows machine)

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
curl.exe -L -o data/raw/qpd.zip https://www.kaggle.com/api/v1/datasets/download/quora/question-pairs-dataset
tar -xf data/raw/qpd.zip -C data/raw
python scripts/import_data.py data/raw/questions.csv
python scripts/evaluate.py
python server.py
```

Or just double-click **`run.bat`** (it starts the server and opens the browser).

Then open **http://localhost:5000** in a browser (`python server.py --port 8000` to use another port).
The app has two pages in the top bar: **Finder** (search the corpus, or compare two questions) and **Insights**
(dataset report, evaluation, history). Settings (word/char terms, threshold, number of results) and dark mode
are in the top-right corner. An older Streamlit version of the UI is kept in `streamlit_app.py`
(`streamlit run streamlit_app.py`), but `server.py` is the main app.

On macOS/Linux use `source .venv/bin/activate`. Use `--max-rows 30000` on the import for a quicker build while
developing (30k pairs still gives over 20k questions).

Everything is saved in `data/`: `dqf.sqlite` (questions, pairs, import log, every search/compare result),
`trigram_index.npz` + `trigram_index.vocab.json` (the index) and `tfidf_word.json` / `tfidf_char.json` (document
frequencies). After a restart the app loads these files and **Insights → History** still shows earlier results.

---

## Deployment (Hugging Face Spaces, free)

The repo contains a `Dockerfile`. When the image is built it downloads the public Kaggle dataset
(`scripts/download_data.py`), imports it and builds the index. The container then serves the app with gunicorn
on port 7860 and uses about 320 MB of RAM. The YAML block at the top of this README is the Space configuration.

1. Create a free account at https://huggingface.co and click **New Space**.
2. Space name `duplicate-question-finder`, SDK **Docker**, template **Blank**, hardware **CPU basic (free)**,
   visibility **Public**. Click **Create Space**.
3. Create a token with **write** access at https://huggingface.co/settings/tokens.
4. Push this repository to the Space (use the token as the password when asked):

```powershell
git remote add space https://huggingface.co/spaces/<hf-username>/duplicate-question-finder
git push space main
```

The first build takes about 3–5 minutes. The app is then live at
`https://<hf-username>-duplicate-question-finder.hf.space`. After later changes, `git push space main` again.

Note: the Space's disk resets when it restarts, so the History there starts empty. Persistence across restarts
is shown on a local run, where `data/dqf.sqlite` is kept.

To run the same container locally: `docker build -t dqf .` then `docker run -p 7860:7860 dqf`.

---

## How a query becomes a result

```
"How do I reset my passwrd?"
  │ validate()          empty / symbols only / >500 chars  → friendly warning, no crash
  │ normalize()         "how do i reset my passwrd"
  │ char_trigrams()     {" ho","how","ow "," do",…," pa","pas","ass","ssw","swr","wrd","rd "}
  │ TrigramIndex.candidates()
  │     posting lists merged with numpy.bincount → shared trigram count per question
  │     very common trigrams (df > 5% of corpus) skipped, unknown trigrams reported
  │     Jaccard overlap → top 200 candidates
  │ TfidfModel.explain()  for each candidate
  │     w(t) = (1 + ln tf) · (ln((1+N)/(1+df)) + 1)
  │     contribution(t) = w_q(t) · w_d(t) / (|q| · |d|)      (contributions add up to the cosine)
  ▼ sort by cosine, mark cosine ≥ threshold as duplicate, save result to SQLite
```

Two term types can be chosen in Settings (⚙️, top right):

* **word** – stemmed words with stop-words removed (`how`, `reset`, `password`)
* **char** – character trigrams; tolerant of typos and word forms, but gives weight to sub-word overlap

### Edge cases handled

* Empty input, whitespace only, symbols only, over-long input → clear warning (`InvalidInput`).
* Unfamiliar words (not in the corpus) → highest IDF, listed as "unfamiliar" in the UI; trigrams never seen are
  listed as "not in index". Nothing crashes.
* Queries made only of very common trigrams → the "skip common trigrams" rule switches off so there is still a search.
* Blank and exact-duplicate rows in the CSV → skipped and counted.

### Acceptance check

On **Finder**, switch to **Compare two** and click the example chips:

* "How do I reset my password?" vs "How can I change my password?" — shared evidence: `password`, `how`
* "How do I reset my password?" vs "How do I reset my router?" — shared evidence: `reset`, `how`

The app shows each shared term's weight and contribution and whether each pair crosses the threshold. The
**Threshold check across many pairs** box tests many pairs at once.

---

## Testing and evaluation

### Automated tests (18)

```powershell
python -m pytest -v
```

They cover normalisation and trigrams, the stemmer, trigram candidate search with a typo and unknown trigrams, an
empty query, TF-IDF cosine properties (identical = 1, disjoint = 0, contributions add up), unfamiliar words, import
counts with ID and original-text preservation, end-to-end search, invalid input messages, the acceptance example
plus the exact-match baseline, **persistence after a restart**, and the F1 function (`tests/test_dqf.py`, 12 tests).
`tests/test_api.py` (6 tests) checks the web API: ranked results with highlights, a 400 error with a message for
empty input, the char analyzer, saved history, qid validation and the highlight helper.

### Baseline comparison on 40 unseen cases

`eval/eval_cases.csv` holds 40 hand-written question pairs (20 duplicates, 20 non-duplicates). They were written
**before any tuning** and are not taken from the dataset. Protocol (`dqf/evaluation.py`):

1. The cosine threshold is tuned only on 3,000 labelled Kaggle pairs (dev set, fixed random seed).
2. TF-IDF (word), TF-IDF (char) and exact matching then run once on the same 40 cases.
3. Precision, recall and F1 for the "duplicate" class go to `results/evaluation.md` and **Insights → Evaluation**.

```powershell
python scripts/evaluate.py
```

Results (full list of mistakes in [results/evaluation.md](results/evaluation.md)):

| Method | Threshold (tuned on 3,000 Kaggle dev pairs) | Dev F1 | Precision | Recall | **F1 on 40 unseen cases** | Accuracy |
|---|---|---|---|---|---|---|
| TF-IDF cosine, word terms | 0.45 | 0.656 | 0.500 | 0.850 | **0.630** | 0.500 |
| TF-IDF cosine, char trigrams | 0.44 | 0.670 | 0.424 | 0.700 | **0.528** | 0.375 |
| Exact match (baseline) | – | 0.012 | 0.000 | 0.000 | **0.000** | 0.500 |

Exact matching finds none of the 20 duplicates, because no paraphrase is word-for-word identical. TF-IDF finds 17
of 20 (word terms), but it also marks many "one word changed" pairs as duplicates. Our test set was built to
include these near-misses on purpose, so precision is only 0.5.

Acceptance check on the real corpus (threshold 0.45, word terms):

| Pair | Cosine | Shared evidence (contribution) | Crosses threshold? |
|---|---|---|---|
| "reset my password" vs "change my password" | 0.539 | password 0.487, how 0.052 | yes |
| "reset my password" vs "reset my router" | 0.542 | reset 0.500, how 0.042 | yes (wrong) |

With word terms the router question scores slightly higher, because "reset" is rarer than "password" in Quora and
gets a higher IDF. With char trigrams the order is correct: change-password 0.622 vs router 0.544, because the long
word "password" shares many trigrams.

**Two mistakes (TF-IDF, word terms):**

* **Case 10, false positive.** "How do I delete my Facebook account?" vs "How do I delete my Instagram account?":
  cosine 0.702 > 0.45. `delete` and `account` are shared and carry most of the weight. The one word that changes the
  meaning (Facebook vs Instagram) only lowers the score a little, because cosine rewards overlap and barely
  penalises a single mismatch.
* **Case 23, false negative.** "How do I get rid of acne?" vs "What is the best way to remove pimples?": cosine 0.
  After stop-words are removed, the two questions share no term (acne/pimples, get rid/remove are synonyms), so
  TF-IDF has no evidence. Exact matching fails too.

**One improvement: a mismatch penalty for high-IDF words.** Most false positives (cases 4, 10, 18, 20, 32, 34)
have the same shape: everything matches except one rare content word on each side (Python/Java, GRE/GMAT,
Facebook/Instagram). `compare()` already returns the unshared terms (`only_a`, `only_b`), and `TfidfModel.idf()` gives their weight. Rule: if
both sides have an unshared term with idf above a cut-off (for example 7, a rare word), multiply the cosine by a
penalty factor. Both the cut-off and the factor would be tuned on the Kaggle dev pairs only, then measured once on
the 40 cases, so the test set stays unseen. Case 29 shows a second, smaller fix: the stemmer does not reduce
"procrastination" and "procrastinating" to the same stem, so a rule for `-ion`/`-ation` would help there.


---

## AI-use note

See [AI_USE.md](AI_USE.md).
