import copy
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline.data import (ValidationError, build_stats, check_privacy, eligible_hooks, load_config,
                           load_days, pick_hook, validate_day, validate_script)
from pipeline.templates import build_script

BASE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "samples")
GOOD = {"day": 1, "date": "2026-12-04", "currency": "PKR", "today_goal": 1000,
        "donors": [{"first_name": "Example1", "amount": 500, "consent": True}]}


class DayRules(unittest.TestCase):
    def bad(self, mutate, expect):
        d = copy.deepcopy(GOOD)
        mutate(d)
        with self.assertRaises(ValidationError) as cm:
            validate_day(d)
        self.assertIn(expect, str(cm.exception))

    def test_good(self):
        validate_day(GOOD)

    def test_name_with_space(self):
        self.bad(lambda d: d["donors"][0].update(first_name="Ali Khan"), "ONE word")

    def test_extra_donor_field(self):
        self.bad(lambda d: d["donors"][0].update(email="a@b.com"), "exactly first_name")

    def test_amount_text(self):
        self.bad(lambda d: d["donors"][0].update(amount="500"), "positive number")

    def test_consent_missing(self):
        self.bad(lambda d: d["donors"][0].pop("consent"), "exactly first_name")

    def test_real_name_without_consent(self):
        self.bad(lambda d: d["donors"][0].update(consent=False), "Anonymous")

    def test_underscore_keys_ignored(self):
        d = copy.deepcopy(GOOD)
        d["_note"] = "x"
        validate_day(d)


class Hooks(unittest.TestCase):
    def setUp(self):
        self.cfg = load_config(BASE)
        self.days = load_days(BASE)

    def hooks(self, date):
        return eligible_hooks(self.cfg, build_stats(self.days, date))

    def test_launch(self):
        self.assertEqual(self.hooks("2026-12-04")[0], "launch")

    def test_record(self):
        self.assertEqual(self.hooks("2026-12-06")[0], "record")

    def test_milestone_and_growth(self):
        h = self.hooks("2026-12-07")
        self.assertEqual(h[0], "milestone")
        self.assertIn("growth", h)
        self.assertNotIn("record", h)

    def test_zero_day_honest(self):
        self.assertIn("zero", self.hooks("2026-12-08"))

    def test_no_fake_record_on_day_two(self):
        self.assertNotIn("record", self.hooks("2026-12-05"))


class Scripts(unittest.TestCase):
    def setUp(self):
        self.cfg = load_config(BASE)
        self.days = load_days(BASE)

    def test_template_scripts_validate_for_every_day(self):
        for d in self.days:
            st = build_stats(self.days, d["date"])
            s = build_script(BASE, d["date"])
            validate_script(s, d, st, self.cfg)

    def test_fake_hook_rejected(self):
        d = self.days[1]
        st = build_stats(self.days, d["date"])
        s = build_script(BASE, d["date"])
        s["hook_type"] = "record"
        with self.assertRaises(ValidationError):
            validate_script(s, d, st, self.cfg)

    def test_wrong_total_rejected(self):
        d = self.days[1]
        st = build_stats(self.days, d["date"])
        s = build_script(BASE, d["date"])
        s["received_yesterday_total"] = 99999
        with self.assertRaises(ValidationError):
            validate_script(s, d, st, self.cfg)

    def test_thanked_names_must_match(self):
        d = self.days[1]
        st = build_stats(self.days, d["date"])
        s = build_script(BASE, d["date"])
        s["thanked_names"] = ["Someone"]
        with self.assertRaises(ValidationError):
            validate_script(s, d, st, self.cfg)


class Privacy(unittest.TestCase):
    def test_samples_clean(self):
        self.assertEqual(check_privacy(BASE), [])

    def test_flags_email_and_phone(self):
        import tempfile, json
        t = tempfile.mkdtemp()
        os.makedirs(os.path.join(t, "data", "days"))
        with open(os.path.join(t, "data", "days", "x.json"), "w") as f:
            json.dump({"note": "mail me a@b.com or 03001234567"}, f)
        self.assertGreaterEqual(len(check_privacy(t)), 2)


if __name__ == "__main__":
    unittest.main()
