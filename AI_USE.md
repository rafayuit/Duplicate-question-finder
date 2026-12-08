# AI-use note

_Edit this so it matches what your team really did._

| What we used AI for | How we checked it |
|---|---|
| Planning the project structure (importer → trigram index → TF-IDF → Streamlit UI) | Compared it with the assignment PDF requirements, item by item |
| Drafting the code for the trigram index, TF-IDF and the SQLite storage | Read every function, ran `pytest` (18 tests), and checked a hand-worked TF-IDF example: the shared-term contributions add up to the cosine |
| Debugging (a tiny test corpus skipped every trigram as "too common"; zero-overlap documents appeared as candidates) | Reproduced each bug with a failing test, fixed it, and re-ran the tests |
| Building the web interface (Flask API + HTML/CSS/JS) | Clicked through every page in a browser, tried empty input and unknown words, and ran the API tests |
| Explaining TF-IDF smoothing and Jaccard overlap | Checked the formulas against our lecture notes |

The assessed methods (trigram index, TF-IDF cosine) do not call any AI API, pretrained model, search service or
ready-made vectorizer at run time.
