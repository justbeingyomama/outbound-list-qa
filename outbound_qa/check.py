"""Row checks. Each row is kept, repaired, or dropped with a written reason."""
import re

EMAIL_OK = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._%+'-]*@(?:[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?\.)+[A-Za-z]{2,}$")
FILE_NAME = re.compile(r"\.(png|jpe?g|gif|webp|svg|css|js)$", re.I)
NAME_OK = re.compile(r"^[^\W\d_][^\W\d_.'’-]*(?:[.'’-][^\W\d_]*)*$")
JUNK_NAMES = {"there", "hi", "hey", "hello", "na", "n/a", "team", "the", "null", "none", "test"}
ROLE_INBOXES = {"info", "contact", "team", "office", "admin", "sales", "hello", "help", "support",
                "mail", "marketing", "leads", "service", "billing", "noreply", "no-reply"}
FREE_MAIL = {"gmail.com", "yahoo.com", "outlook.com", "hotmail.com", "icloud.com", "aol.com"}


def letters(text):
    return "".join(c for c in (text or "").lower() if c.isalpha())


def clean_email(raw, first="", last=""):
    """Undo the damage web scraping does to addresses."""
    email = (raw or "").strip().strip(".,;<>()")
    email = re.sub(r"^(?:%20|%22|%3a)+", "", email, flags=re.I)
    email = re.sub(r"^mailto:", "", email, flags=re.I)
    local, at, domain = email.partition("@")
    for label in ("email", "null"):
        rest = local[len(label):].lstrip(".:_-")
        # Strip a glued-on label only when what remains still carries the person's name.
        if at and local.lower().startswith(label) and any(
                n and n in letters(rest) for n in (letters(first), letters(last))):
            return f"{rest}@{domain}"
    return email


def belongs_to(email, first, last):
    """Does the address plausibly belong to this person?"""
    local = letters(email.split("@")[0])
    first, last = letters(first), letters(last)
    keys = [first[:3] if len(first) >= 3 else "", last[:4] if len(last) >= 3 else "",
            first[:1] + last[:3] if first and len(last) >= 3 else ""]
    return any(k and k in local for k in keys)


def looks_like_machine(email):
    """CRM relays use long number-heavy addresses. Mailing one files a fake lead."""
    local, _, domain = email.lower().partition("@")
    digits = sum(c.isdigit() for c in local)
    return domain not in FREE_MAIL and (digits >= 6 or digits / max(1, len(local)) > 0.4)


def check_rows(rows, config, suppressed=frozenset()):
    """Returns (kept, dropped, repairs). Input rows are not changed."""
    blocked = {d.lower() for d in config.get("blocked_domains", [])}
    trusted = {s.lower() for s in config.get("trusted_email_sources", [])}
    coverage = config.get("coverage") or {}
    kept, dropped, repairs, seen = [], [], 0, set()

    for original in rows:
        row = dict(original)
        first, last = (row.get("first_name") or "").strip(), (row.get("last_name") or "").strip()
        email = clean_email(row.get("email"), first, last)
        if email != (row.get("email") or ""):
            repairs += 1
        row["email"], key = email, email.lower()
        domain = key.rpartition("@")[2]
        reason = None

        if len(email) > 254 or ".." in email or not EMAIL_OK.match(email):
            reason = "invalid email"
        elif FILE_NAME.search(email):
            reason = "file name scraped as an email"
        elif key in suppressed:
            reason = "on the suppression list"
        elif any(domain == d or domain.endswith("." + d) for d in blocked):
            reason = "blocked domain"
        elif key.split("@")[0] in ROLE_INBOXES:
            reason = "shared inbox, not a person"
        elif looks_like_machine(email):
            reason = "looks like a CRM relay"
        elif key in seen:
            reason = "duplicate email"

        if not reason and (not NAME_OK.match(first) or len(first) < 2 or first.lower() in JUNK_NAMES):
            candidate = ((row.get("full_name") or "").split() or [""])[0]
            if NAME_OK.match(candidate) and len(candidate) > 1 and candidate.lower() not in JUNK_NAMES:
                row["first_name"] = first = candidate
                repairs += 1
            else:
                reason = "no usable first name"
        source = (row.get("email_source") or "").lower()
        if not reason and source not in trusted and not belongs_to(email, first, last):
            reason = "email does not match the person"
        if not reason and coverage:
            if (row.get(coverage["field"]) or "").strip() not in coverage["allowed"]:
                reason = f"outside coverage ({coverage['field']})"
        if not reason:
            exempt = config.get("optional_fields_by_campaign", {}).get(row.get("campaign"), [])
            missing = [f for f in config["required_fields"]
                       if f not in exempt and not (row.get(f) or "").strip()]
            if missing:
                reason = "missing " + ", ".join(missing)
        if not reason and any(re.search(r"\b(TODO|VERIFY|FIXME|XXX)\b|\{\{", str(v or "")) for v in row.values()):
            reason = "leftover instruction text"
        if not reason and any(str(v or "").startswith(("=", "@")) for v in row.values()):
            reason = "a cell looks like a spreadsheet formula"

        if reason:
            dropped.append({**row, "drop_reason": reason})
        else:
            seen.add(key)
            kept.append(row)
    return kept, dropped, repairs


def pick_mix(rows, size, mix):
    """Choose today's batch by campaign share, freshest first, then top up."""
    if abs(sum(mix.values()) - 1) > 0.001:
        raise ValueError("campaign_mix must add up to 1")
    ordered = sorted(rows, key=lambda r: r.get("signal_date") or "", reverse=True)
    picked = []
    for campaign, share in mix.items():
        picked += [r for r in ordered if r.get("campaign") == campaign][:round(size * share)]
    chosen = {r["email"].lower() for r in picked}
    picked += [r for r in ordered if r["email"].lower() not in chosen][:max(0, size - len(picked))]
    return picked[:size]
