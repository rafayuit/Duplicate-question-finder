"""Download the public Kaggle Quora Question Pairs dataset into data/raw/.

Usage: python scripts/download_data.py
No Kaggle account is needed (the dataset is public). Works on Windows, macOS,
Linux and inside Docker; uses only the Python standard library.
"""
import os
import sys
import urllib.request
import zipfile

URL = "https://www.kaggle.com/api/v1/datasets/download/quora/question-pairs-dataset"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")


def main():
    os.makedirs(RAW, exist_ok=True)
    csv_path = os.path.join(RAW, "questions.csv")
    if os.path.exists(csv_path):
        print(f"Already downloaded: {csv_path}")
        return
    zip_path = os.path.join(RAW, "question-pairs-dataset.zip")
    print(f"Downloading {URL} ...")
    req = urllib.request.Request(URL, headers={"User-Agent": "dqf-dataset-downloader"})
    with urllib.request.urlopen(req, timeout=300) as resp, open(zip_path, "wb") as out:
        while chunk := resp.read(1 << 20):
            out.write(chunk)
    with zipfile.ZipFile(zip_path) as z:
        if "questions.csv" not in z.namelist():
            sys.exit(f"questions.csv not found in the zip: {z.namelist()}")
        z.extract("questions.csv", RAW)
    os.remove(zip_path)
    print(f"Saved {csv_path} ({os.path.getsize(csv_path) / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
