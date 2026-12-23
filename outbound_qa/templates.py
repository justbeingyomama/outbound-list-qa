"""Fill email sequences. A missing variable stops the run, never sends a blank."""
from string import Formatter

MAX_FIRST_TOUCH_WORDS = 90


def validate(sequences):
    problems = []
    for name, steps in sequences.items():
        if not steps:
            problems.append(f"{name}: no steps")
            continue
        words = len(steps[0]["body"].split())
        if words > MAX_FIRST_TOUCH_WORDS:
            problems.append(f"{name}: first email has {words} words, limit {MAX_FIRST_TOUCH_WORDS}")
        for i, step in enumerate(steps, 1):
            if "{opt_out}" not in step["body"]:
                problems.append(f"{name} step {i}: no opt-out line")
    if problems:
        raise ValueError("; ".join(problems))


def fill(template, row):
    fields = {name for _, name, _, _ in Formatter().parse(template) if name}
    missing = sorted(f for f in fields if not str(row.get(f) or "").strip())
    if missing:
        raise ValueError(f"{row.get('email')}: no value for {', '.join(missing)}")
    return template.format(**{f: row[f] for f in fields})


def render(row, sequences, opt_out):
    campaign = row.get("campaign")
    if campaign not in sequences:
        raise ValueError(f"{row.get('email')}: no sequence for campaign {campaign!r}")
    data, out = {**row, "opt_out": opt_out}, dict(row)
    for i, step in enumerate(sequences[campaign], 1):
        out[f"subject_{i}"] = fill(step["subject"], data)
        out[f"body_{i}"] = fill(step["body"], data)
    return out
