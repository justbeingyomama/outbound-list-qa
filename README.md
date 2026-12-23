# Outbound List QA

Catch the bad rows in a cold email list before they reach a real inbox.

Scraped lead lists contain shared inboxes, wrong-person emails, broken names, and people who already opted out. This tool checks every row, fixes what it safely can, and gives a reason for every row it drops. Then it balances the day's batch across campaigns and fills in the emails.

This is a generic version of checks I built for an in-house outbound program. All sample data is made up.

## What it does

- Repairs scraping damage, such as `emailtomas@...` for Tomas
- Drops shared inboxes, CRM relay addresses, duplicates, and suppressed contacts
- Drops emails that do not match the person's name, unless the source is trusted
- Checks your coverage area and required fields
- Picks a daily batch by campaign share, newest signal first
- Fills multi-step sequences and refuses to leave a blank

**It never sends anything.** You review the files and upload them yourself.

## Try it

You need Python 3.10 or later and nothing else.

```bash
python3 -m outbound_qa examples/leads.csv --config examples/config.json \
  --suppress examples/suppression.csv --size 3
```

```
read 12 | ready 3 | held 1 | dropped 8 | repairs 2
```

You get three files in `output/`: `ready.csv`, `held.csv` for another day, and `dropped.csv` with a reason on each row.

## Use it for your business

Edit `examples/config.json` to set required fields, blocked domains, coverage, campaign shares, and your email sequences.

## Choices I made

- **Opt-outs are strict.** A missing suppression file stops the run. A sequence with no opt-out line is refused.
- **First emails stay short.** The limit is 90 words.
- **Your original list is never changed.**
- **A dropped row is a finding.** The reasons show which lead source needs fixing.

## Limits

- It checks how an address looks. It does not confirm that the mailbox exists, so use an email verification service too.
- Name matching can drop people who use a nickname. Check `dropped.csv`.
- You are responsible for following email law where you send.

## Tests

```bash
python3 -m unittest discover -s tests
```
