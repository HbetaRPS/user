"""Compare an original SQLite database with a migrated copy, using read-only connections."""
import argparse
import sqlite3
from contextlib import closing
from pathlib import Path


def connect(path):
    return sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("original")
    parser.add_argument("migrated")
    args = parser.parse_args()
    with closing(connect(args.original)) as original, closing(connect(args.migrated)) as migrated:
        tables = [r[0] for r in original.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND name!='schema_migrations'")]
        failed = False
        for table in tables:
            safe = '"' + table.replace('"','""') + '"'
            columns = [r[1] for r in original.execute("PRAGMA table_info("+safe+")")]
            cols = ",".join('"'+c.replace('"','""')+'"' for c in columns)
            sql = "SELECT "+cols+" FROM "+safe+" ORDER BY rowid"
            a,b = original.execute(sql).fetchall(),migrated.execute(sql).fetchall()
            same = a==b
            print(table,len(a),len(b),"PASS" if same else "FAIL")
            failed |= not same
        integrity = migrated.execute("PRAGMA integrity_check").fetchone()[0]
        foreign = migrated.execute("PRAGMA foreign_key_check").fetchall()
        print("integrity:",integrity,"foreign key errors:",len(foreign))
        return int(failed or integrity!="ok" or bool(foreign))


if __name__=="__main__":
    raise SystemExit(main())
