"""Export the canonical sandbox JSONL to GSheet-shaped rows, and validate rows back.

The sheet is a human mirror. The canonical source is sandbox/data/sandbox.jsonl.

    python3 -m sandbox.gsheet_sync export --out sandbox/data/sheet_rows.json
    python3 -m sandbox.gsheet_sync validate --in sandbox/data/sheet_rows.json
"""
import argparse, json, os, sys

HERE = os.path.dirname(__file__)
SCHEMA = json.load(open(os.path.join(HERE, "schema.json"), encoding="utf-8"))
TABLES = SCHEMA["tables"]


def rows_by_table(path: str) -> dict:
    out = {t: [] for t in TABLES}
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            rec = json.loads(line)
            table = rec.pop("table")
            if table not in out:
                raise ValueError(f"unknown table {table!r}")
            out[table].append(rec)
    return out


def export(path: str, out_path: str) -> dict:
    data = rows_by_table(path)
    sheets = {}
    for table, rows in data.items():
        cols = TABLES[table]["columns"]
        sheets[table] = [cols] + [[str(r.get(c, "")) for c in cols] for r in rows]
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(sheets, f, indent=1, ensure_ascii=False)
    return {t: len(v) - 1 for t, v in sheets.items()}


def validate(out_path: str) -> None:
    sheets = json.load(open(out_path, encoding="utf-8"))
    problems = []
    for table, spec in TABLES.items():
        rows = sheets.get(table)
        if not rows:
            problems.append(f"{table}: missing")
            continue
        cols = spec["columns"]
        if rows[0] != cols:
            problems.append(f"{table}: header mismatch")
        for n, row in enumerate(rows[1:], start=2):
            if len(row) != len(cols):
                problems.append(f"{table}: row {n} has {len(row)} cells, expected {len(cols)}")
                continue
            rec = dict(zip(cols, row))
            if table != "change_log":
                if rec.get("synthetic", "").lower() not in ("true", "1"):
                    problems.append(f"{table}: row {n} not marked synthetic")
                key = rec.get(spec["key"], "")
                if not key.startswith("SBX-"):
                    problems.append(f"{table}: row {n} key {key!r} lacks SBX- prefix")
    if problems:
        for p in problems[:30]:
            print("FAIL", p)
        print(f"{len(problems)} problem(s)")
        sys.exit(1)
    print("OK — schema, synthetic flags and SBX- prefixes valid")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["export", "validate"])
    ap.add_argument("--src", default="sandbox/data/sandbox.jsonl")
    ap.add_argument("--out", default="sandbox/data/sheet_rows.json")
    a = ap.parse_args(argv)
    if a.action == "export":
        print(json.dumps(export(a.src, a.out), indent=2))
    else:
        validate(a.out)


if __name__ == "__main__":
    main()
