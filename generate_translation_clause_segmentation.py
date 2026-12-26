#!/usr/bin/env python3
"""
Generate clause-segmented TSV files (Option_A and Option_B) and a SQLite
`.clause` database (from Option_A) for one or more tagged Bible translations.

Usage:
  python3 generate_translation_clause_segmentation.py ABT
  python3 generate_translation_clause_segmentation.py ABT ABT-TC ABT-SC
"""

import argparse
import os
import sqlite3
import sys

from generate_clause_segmentation import (
    DEFAULT_MORPH_DB,
    DEFAULT_OUT_DIR,
    load_word_to_clause,
    process_bible,
    write_tsv,
)

DEFAULT_BIBLES_DIR = os.path.expanduser("~/biblemate/data/bibles")
DEFAULT_CLAUSES_DIR = os.path.expanduser("~/biblemate/data/clauses")
MORPH_DB_CANDIDATES = (
    DEFAULT_MORPH_DB,
    os.path.expanduser("~/biblemate/data/tagged_translations.sqlite"),
    os.path.expanduser("~/biblemate/data/morphology.sqlite"),
)


def resolve_morph_db(morph_db):
    """Resolve the morphology SQLite database path without creating an empty file."""
    if morph_db is not None:
        expanded = os.path.expanduser(morph_db)
        if os.path.isfile(expanded) and os.path.getsize(expanded) > 0:
            return expanded
        raise FileNotFoundError(f"Morphology database not found or empty: '{expanded}'")
    for candidate in MORPH_DB_CANDIDATES:
        if os.path.isfile(candidate) and os.path.getsize(candidate) > 0:
            return candidate
    raise FileNotFoundError(
        "Morphology database not found. Checked: " + ", ".join(MORPH_DB_CANDIDATES)
    )


def resolve_bible_path(translation, bibles_dir):
    """Resolve a translation name or .bible file path to an existing .bible file."""
    if os.path.isfile(translation):
        return os.path.abspath(translation)
    filename = translation if translation.endswith(".bible") else f"{translation}.bible"
    candidate = os.path.join(bibles_dir, filename)
    if os.path.isfile(candidate):
        return candidate
    raise FileNotFoundError(f"Bible file not found for '{translation}': checked '{candidate}'")


def write_clause_sqlite(db_path, rows):
    """Write Option_A clause rows to a SQLite .clause database."""
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    tmp_path = f"{db_path}.tmp"
    if os.path.exists(tmp_path):
        os.remove(tmp_path)

    conn = sqlite3.connect(tmp_path)
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE clauses (
            ClauseID INTEGER NOT NULL,
            Book INTEGER NOT NULL,
            Chapter INTEGER NOT NULL,
            Verse INTEGER NOT NULL,
            Translation TEXT NOT NULL
        )
        """
    )
    cur.executemany(
        "INSERT INTO clauses (ClauseID, Book, Chapter, Verse, Translation) VALUES (?, ?, ?, ?, ?)",
        rows,
    )
    cur.execute("CREATE INDEX idx_clauses_book_clause ON clauses (Book, ClauseID)")
    cur.execute("CREATE INDEX idx_clauses_bcv ON clauses (Book, Chapter, Verse)")
    conn.commit()
    conn.close()

    os.replace(tmp_path, db_path)


def main():
    parser = argparse.ArgumentParser(
        description="Generate Option_A/Option_B TSVs and a SQLite .clause file (Option_A) for specific translations."
    )
    parser.add_argument(
        "translations",
        nargs="+",
        help="Translation name(s) (e.g. ABT ABT-TC ABT-SC) or path(s) to .bible files",
    )
    parser.add_argument(
        "--morph-db",
        default=None,
        help="Path to tagged_translations.sqlite or morphology.sqlite (auto-detected if omitted)",
    )
    parser.add_argument(
        "--bibles-dir",
        default=DEFAULT_BIBLES_DIR,
        help="Directory containing <Translation>.bible files",
    )
    parser.add_argument("--out-dir", default=DEFAULT_OUT_DIR, help="Output directory for Option_A and Option_B TSVs")
    parser.add_argument(
        "--clauses-dir",
        default=DEFAULT_CLAUSES_DIR,
        help="Output directory for SQLite <Translation>.clause files",
    )
    args = parser.parse_args()

    try:
        morph_db_path = resolve_morph_db(args.morph_db)
        bibles_dir = os.path.expanduser(args.bibles_dir)
        out_dir = os.path.expanduser(args.out_dir)
        clauses_dir = os.path.expanduser(args.clauses_dir)
        bible_paths = [resolve_bible_path(t, bibles_dir) for t in args.translations]
    except FileNotFoundError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    ot_map, nt_map = load_word_to_clause(morph_db_path)

    for bf in bible_paths:
        name, opt_a, opt_b = process_bible(bf, ot_map, nt_map)
        opt_a_path = os.path.join(out_dir, "Option_A", f"{name}.tsv")
        opt_b_path = os.path.join(out_dir, "Option_B", f"{name}.tsv")
        clause_db_path = os.path.join(clauses_dir, f"{name}.clause")

        write_tsv(opt_a_path, opt_a)
        write_tsv(opt_b_path, opt_b)
        write_clause_sqlite(clause_db_path, opt_a)

        print(f"{name}: Option_A={len(opt_a)} rows, Option_B={len(opt_b)} rows -> {clause_db_path}")


if __name__ == "__main__":
    main()
