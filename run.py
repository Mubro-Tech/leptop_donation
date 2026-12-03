#!/usr/bin/env python3
"""#LaptopFund pipeline CLI.

  python run.py privacy                  scan public files for private data
  python run.py latest                   print the newest day-file date
  python run.py validate DATE            validate day file + script
  python run.py make-script DATE         write a template script (you approve / edit it)
  python run.py render DATE [--out out]  validate, make voice, render mp4
Use --base DIR to point at another data root (default: current folder).
"""
import argparse
import json
import os
import re
import sys

from pipeline.data import (DATE_RE, ValidationError, build_stats, check_privacy, latest_date,
                           load_config, load_days, validate_script)
from pipeline.templates import write_script


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default=".")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("privacy")
    sub.add_parser("latest")
    for name in ("validate", "make-script", "render"):
        p = sub.add_parser(name)
        p.add_argument("date")
        if name == "make-script":
            p.add_argument("--force", action="store_true")
        if name == "render":
            p.add_argument("--out", default="out")
    a = ap.parse_args()

    try:
        if a.cmd == "privacy":
            problems = check_privacy(a.base)
            for p in problems:
                print("PRIVACY PROBLEM:", p)
            print("privacy check:", "FAILED" if problems else "ok")
            return 1 if problems else 0
        if a.cmd == "latest":
            print(latest_date(a.base))
            return 0
        if not DATE_RE.match(a.date):
            print("date must look like YYYY-MM-DD")
            return 2
        if a.cmd == "make-script":
            path, s = write_script(a.base, a.date, a.force)
            print(f"wrote {path} (hook: {s['hook_type']}). Read it, edit if you like, then commit.")
            return 0
        if a.cmd == "validate":
            cfg, days = load_config(a.base), load_days(a.base)
            st = build_stats(days, a.date)
            spath = os.path.join(a.base, "scripts", f"{a.date}.json")
            if not os.path.exists(spath):
                print(f"no script yet: scripts/{a.date}.json")
                return 1
            with open(spath, encoding="utf-8") as f:
                warns = validate_script(json.load(f), st["today"], st, cfg) + st["warnings"]
            for w in warns:
                print("warning:", w)
            print("validation ok")
            return 0
        if a.cmd == "render":
            from pipeline.render import render
            report = render(a.base, a.date, a.out)
            print(json.dumps(report, indent=2))
            return 0
    except ValidationError as e:
        print("VALIDATION ERROR:", e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
