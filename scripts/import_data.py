"""Import the Kaggle CSV into data/dqf.sqlite and build the saved indexes.

Usage:
    python scripts/import_data.py path/to/questions.csv [--max-rows N] [--data-dir DIR]
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dqf import storage  # noqa: E402
from dqf.finder import build  # noqa: E402
from dqf.importer import import_csv  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("csv_path")
    ap.add_argument("--max-rows", type=int, default=None, help="read only the first N pairs")
    ap.add_argument("--data-dir", default=None)
    args = ap.parse_args(argv)

    con = storage.connect(args.data_dir)
    stats = import_csv(args.csv_path, con, max_rows=args.max_rows)
    con.close()
    print("Import summary")
    for k, v in stats.items():
        print(f"  {k:<18} {v:>10,}")
    if stats["accepted"] < 20000:
        print("WARNING: fewer than 20,000 usable questions - the assignment needs at least 20,000.")
    build(args.data_dir)


if __name__ == "__main__":
    main()
