#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path
import os


def normalize_sql(sql: str) -> str:
    sql_clean = sql.strip().rstrip(";")
    if not sql_clean.lower().startswith("select"):
        raise ValueError("Only SELECT statements are allowed")
    if " limit " not in f" {sql_clean.lower()} ":
        sql_clean = f"{sql_clean} LIMIT 100"
    return sql_clean


def find_database() -> Path:
    """Find the database file by searching upward from current location."""
    # Start from the script's location
    current = Path(__file__).resolve()
    
    # Search up the directory tree (max 5 levels)
    for _ in range(5):
        db_path = current.parent / "data" / "sample.db"
        if db_path.exists():
            return db_path
        parent = current.parent
        if parent == current:
            break
        current = parent
    
    # Fallback: check common project root locations
    script_dir = Path(__file__).resolve().parent
    project_roots = [
        script_dir.parent.parent.parent,  # skills/sqlite-sample/scripts -> project root
        script_dir.parent.parent,         # Alternative path
    ]
    
    for root in project_roots:
        db_path = root / "data" / "sample.db"
        if db_path.exists():
            return db_path
    
    raise FileNotFoundError(f"Database not found. Searched from {Path(__file__).resolve()}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sql", required=True)
    args = parser.parse_args()
    sql = normalize_sql(args.sql)
    db_path = find_database()
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(sql).fetchall()
    print(json.dumps([dict(row) for row in rows], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
