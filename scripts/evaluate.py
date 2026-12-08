"""Run TF-IDF methods and the exact-match baseline on the 40 unseen cases.

Usage: python scripts/evaluate.py [--data-dir DIR] [--dev-pairs 3000]
Writes results/evaluation.json and results/evaluation.md
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dqf.evaluation import default_paths, run  # noqa: E402
from dqf.finder import DuplicateFinder  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data-dir", default=None)
    ap.add_argument("--dev-pairs", type=int, default=3000)
    args = ap.parse_args(argv)
    cases, out_dir = default_paths()
    rep = run(DuplicateFinder(args.data_dir), cases, out_dir, args.dev_pairs)
    print(f"{'method':<24}{'thr':>6}{'P':>8}{'R':>8}{'F1':>8}")
    for name, m in rep["methods"].items():
        print(f"{name:<24}{str(m['threshold']):>6}{m['precision']:>8}{m['recall']:>8}{m['f1']:>8}")
    print(f"Report written to {os.path.join(out_dir, 'evaluation.md')}")


if __name__ == "__main__":
    main()
