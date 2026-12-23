import csv
import json
import unittest
from pathlib import Path

from outbound_qa.check import check_rows, clean_email, pick_mix
from outbound_qa.templates import render, validate

EX = Path(__file__).resolve().parent.parent / "examples"
CONFIG = json.loads((EX / "config.json").read_text())
with open(EX / "leads.csv", newline="") as fh:
    LEADS = list(csv.DictReader(fh))


class QATest(unittest.TestCase):
    def setUp(self):
        self.kept, self.dropped, _ = check_rows(LEADS, CONFIG, {"eli.stone@quarry.example.com"})

    def test_every_row_is_kept_or_dropped_with_a_reason(self):
        self.assertEqual(len(self.kept) + len(self.dropped), len(LEADS))
        self.assertTrue(all(r["drop_reason"] for r in self.dropped))

    def test_expected_people_survive(self):
        self.assertEqual({r["first_name"] for r in self.kept}, {"Maya", "Tomas", "Priya", "Rosa"})

    def test_suppressed_person_is_dropped(self):
        reasons = {r["email"]: r["drop_reason"] for r in self.dropped}
        self.assertEqual(reasons["eli.stone@quarry.example.com"], "on the suppression list")

    def test_glued_label_is_removed_only_when_the_name_remains(self):
        self.assertEqual(clean_email("emailtomas@x.example.com", "Tomas"), "tomas@x.example.com")
        self.assertEqual(clean_email("emailer@x.example.com", "Tomas"), "emailer@x.example.com")

    def test_accented_names_are_accepted(self):
        row = {**LEADS[0], "first_name": "Zoë", "last_name": "Lind", "email": "zlind@a.example.com"}
        self.assertEqual(len(check_rows([row], CONFIG)[0]), 1)

    def test_input_is_not_changed(self):
        self.assertEqual(LEADS[2]["first_name"], "there")

    def test_batch_has_no_repeats(self):
        batch = pick_mix(self.kept, 3, CONFIG["campaign_mix"])
        self.assertEqual(len({r["email"] for r in batch}), 3)

    def test_missing_variable_stops_the_run(self):
        with self.assertRaises(ValueError):
            render({**self.kept[0], "observation": ""}, CONFIG["sequences"], "x")

    def test_sequence_without_opt_out_is_refused(self):
        with self.assertRaises(ValueError):
            validate({"a": [{"subject": "s", "body": "hello"}]})


if __name__ == "__main__":
    unittest.main()
