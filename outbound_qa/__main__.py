import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

from .check import check_rows, pick_mix
from .templates import render, validate


def read_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def write_csv(path, rows):
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main():
    p = argparse.ArgumentParser(prog="outbound_qa", description="Check a send list. Sends nothing.")
    p.add_argument("leads")
    p.add_argument("--config", required=True)
    p.add_argument("--suppress", action="append", default=[], help="CSV with an email column; repeatable")
    p.add_argument("--size", type=int, help="batch size for today")
    p.add_argument("--out", default="output")
    a = p.parse_args()

    config = json.loads(Path(a.config).read_text(encoding="utf-8"))
    rows = read_csv(a.leads)
    if not rows:
        sys.exit("The lead file is empty. Nothing was written.")
    sequences = config.get("sequences")
    if sequences:
        validate(sequences)
    # A suppression file that cannot be read stops the run on purpose.
    suppressed = {r["email"].strip().lower() for path in a.suppress for r in read_csv(path)}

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
