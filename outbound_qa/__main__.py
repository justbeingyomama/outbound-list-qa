import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

from .check import check_rows, clean_email, pick_mix
from .templates import render, validate


def read_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def read_suppressed(path):
    """Clean these the same way as leads, or 'mailto:a@b.com' would not block a@b.com."""
    rows = read_csv(path)
    if rows and "email" not in rows[0]:
        sys.exit(f"{path} has no 'email' column. Nothing was written.")
    return {clean_email(r["email"]).lower() for r in rows if (r["email"] or "").strip()}


def safe_cell(value):
    """Stop a spreadsheet from running scraped text as a formula."""
    return "'" + value if isinstance(value, str) and value.startswith(("=", "@")) else value


def write_csv(path, rows):
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows({k: safe_cell(v) for k, v in r.items()} for r in rows)


def main():
    p = argparse.ArgumentParser(prog="outbound_qa", description="Check a send list. Sends nothing.")
    p.add_argument("leads")
    p.add_argument("--config", required=True)
    p.add_argument("--suppress", action="append", default=[], help="CSV with an email column; repeatable")
    p.add_argument("--size", type=int, help="batch size for today")
    p.add_argument("--out", default="output")
    a = p.parse_args()
    if a.size is not None and a.size < 1:
        p.error("--size must be 1 or more")

    config = json.loads(Path(a.config).read_text(encoding="utf-8"))
    rows = read_csv(a.leads)
    if not rows:
        sys.exit("The lead file is empty. Nothing was written.")
    if "email" not in rows[0]:
        sys.exit("The lead file has no 'email' column. Nothing was written.")
    if any(None in r for r in rows):
        sys.exit("A lead row has more cells than the header. Fix the file first. Nothing was written.")
    sequences = config.get("sequences")
    if sequences:
        validate(sequences)
    # A suppression file that cannot be read stops the run on purpose.
    suppressed = set().union(*(read_suppressed(path) for path in a.suppress))

    kept, dropped, repairs = check_rows(rows, config, suppressed)
    batch = pick_mix(kept, a.size, config["campaign_mix"]) if a.size else kept
    if sequences:
        batch = [render(r, sequences, config["opt_out"]) for r in batch]
    picked = {r["email"].lower() for r in batch}
    held = [r for r in kept if r["email"].lower() not in picked]

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for name, data in (("ready", batch), ("held", held), ("dropped", dropped)):
        write_csv(out / f"{name}.csv", data)
    print(f"read {len(rows)} | ready {len(batch)} | held {len(held)} | dropped {len(dropped)} | repairs {repairs}")
    for reason, count in Counter(r["drop_reason"] for r in dropped).most_common():
        print(f"  {count} x {reason}")
    print("  campaigns:", dict(Counter(r.get("campaign") for r in batch)))


if __name__ == "__main__":
    main()
