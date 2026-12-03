"""Loading, validation and hook logic for #LaptopFund day files.

Public day file  (data/days/YYYY-MM-DD.json)  -> donors with ONLY first_name, amount, consent.
Script file      (scripts/YYYY-MM-DD.json)    -> lines (hook/result/thanks/...) + both text versions.
Keys that start with "_" at the top level (e.g. "_note") are ignored.
"""
import glob
import json
import math
import os
import re

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ROLES = ["hook", "result", "thanks", "purpose", "goal", "ask", "teaser"]
HOOK_TYPES = {"launch", "record", "milestone", "growth", "zero", "slow", "countdown"}
DAY_KEYS = {"day", "date", "currency", "today_goal", "donors", "anonymous_count"}
DONOR_KEYS = {"first_name", "amount", "consent"}
ANON = "Anonymous"

DEFAULT_CFG = {
    "series": "#LaptopFund",
    "total_days": 60,
    "laptop_target": 120000,   # PLACEHOLDER - set your real target in data/config.json
    "currency": "PKR",
    "milestone_step": 1000,
    "cta_strip": "Rs 10 bhi bahut hain",
    "demo": True,              # shows a DEMO tag on the video; set false for real videos
    "tts": {"provider": "edge", "voice": "ur-PK-AsadNeural", "rate": "-5%"},
}


class ValidationError(Exception):
    pass


def _load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def public_keys(d):
    return {k: v for k, v in d.items() if not str(k).startswith("_")}


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def fmt_amt(x):
    x = float(x)
    return str(int(round(x))) if abs(x - round(x)) < 1e-9 else f"{x:.2f}"


def load_config(base):
    cfg = json.loads(json.dumps(DEFAULT_CFG))
    path = os.path.join(base, "data", "config.json")
    if os.path.exists(path):
        user = public_keys(_load_json(path))
        tts = user.pop("tts", {})
        cfg.update(user)
        cfg["tts"].update(tts)
    return cfg


def load_names_ur(base):
    path = os.path.join(base, "data", "names_ur.json")
    if os.path.exists(path):
        return {k.lower(): v for k, v in public_keys(_load_json(path)).items()}
    return {}


# ---------------------------------------------------------------- day files
def validate_day(raw, expect_date=None):
    d = public_keys(raw)
    errs = []
    extra = set(d) - DAY_KEYS
    if extra:
        errs.append(f"unknown fields: {sorted(extra)}")
    for k in ("day", "date", "currency", "today_goal", "donors"):
        if k not in d:
            errs.append(f"missing field: {k}")
    if errs:
        raise ValidationError("; ".join(errs))

    if not (isinstance(d["day"], int) and not isinstance(d["day"], bool) and d["day"] >= 1):
        errs.append("day must be a whole number >= 1")
    if not (isinstance(d["date"], str) and DATE_RE.match(d["date"])):
        errs.append("date must look like YYYY-MM-DD")
    elif expect_date and d["date"] != expect_date:
        errs.append(f"date {d['date']} does not match file name {expect_date}")
    if not (isinstance(d["currency"], str) and d["currency"]):
        errs.append("currency must be text")
    if not (is_num(d["today_goal"]) and d["today_goal"] > 0):
        errs.append("today_goal must be a positive number")
    if not isinstance(d["donors"], list):
        raise ValidationError("; ".join(errs + ["donors must be a list"]))

    anon_entries = 0
    for i, x in enumerate(d["donors"]):
        tag = f"donors[{i}]"
        if not isinstance(x, dict):
            errs.append(f"{tag} must be an object")
            continue
        if set(x) != DONOR_KEYS:
            errs.append(f"{tag} must have exactly first_name, amount, consent (found {sorted(x)})")
            continue
        name, amt, cons = x["first_name"], x["amount"], x["consent"]
        if not (isinstance(name, str) and name and re.fullmatch(r"\S+", name) and len(name) <= 24):
            errs.append(f"{tag}.first_name must be ONE word (no spaces), max 24 characters")
        if not (is_num(amt) and amt > 0):
            errs.append(f"{tag}.amount must be a positive number (not text)")
        if not isinstance(cons, bool):
            errs.append(f"{tag}.consent must be true or false")
            continue
        if cons is False and name != ANON:
            errs.append(f"{tag}: a donor without consent must be published as '{ANON}' (real name must never enter the public repo)")
        if name == ANON:
            anon_entries += 1
            if cons is not False:
                errs.append(f"{tag}: '{ANON}' must have consent false")
    if anon_entries > 1:
        errs.append(f"only one '{ANON}' aggregate entry is allowed per day")
    if "anonymous_count" in d:
        ac = d["anonymous_count"]
        if not (isinstance(ac, int) and not isinstance(ac, bool) and ac >= 1):
            errs.append("anonymous_count must be a whole number >= 1")
        if anon_entries == 0:
            errs.append("anonymous_count given but there is no Anonymous entry")
    if errs:
        raise ValidationError("; ".join(errs))
    return d


def day_received(d):
    return sum(x["amount"] for x in d["donors"])


def day_count(d):
    n = 0
    for x in d["donors"]:
        if x["first_name"] == ANON and not x["consent"]:
            n += d.get("anonymous_count", 1)
        else:
            n += 1
    return n


def load_days(base):
    days = []
    for path in sorted(glob.glob(os.path.join(base, "data", "days", "*.json"))):
        date = os.path.basename(path)[:-5]
        if not DATE_RE.match(date):
            continue
        try:
            days.append(validate_day(_load_json(path), expect_date=date))
        except ValidationError as e:
            raise ValidationError(f"{os.path.basename(path)}: {e}")
        except json.JSONDecodeError as e:
            raise ValidationError(f"{os.path.basename(path)}: not valid JSON ({e})")
    days.sort(key=lambda x: x["date"])
    return days


def latest_date(base):
    days = load_days(base)
    if not days:
        raise ValidationError("no day files found in data/days/")
    return days[-1]["date"]


def build_stats(days, date):
    idx = next((i for i, d in enumerate(days) if d["date"] == date), None)
    if idx is None:
        raise ValidationError(f"no day file for {date} (expected data/days/{date}.json)")
    today, prev = days[idx], days[:idx]
    received = day_received(today)
    prev_running = sum(day_received(d) for d in prev)
    warnings = []
    if prev and today["day"] != prev[-1]["day"] + 1:
        warnings.append(f"day number {today['day']} does not follow previous day {prev[-1]['day']}")
    return {
        "today": today,
        "prev": prev,
        "received": received,
        "count": day_count(today),
        "running": prev_running + received,
        "prev_running": prev_running,
        "prev_received": day_received(prev[-1]) if prev else 0,
        "prev_count": day_count(prev[-1]) if prev else 0,
        "best_prev": max((day_received(d) for d in prev), default=0),
        "warnings": warnings,
    }


# ---------------------------------------------------------------- hooks
def milestone_info(cfg, st):
    step = cfg["milestone_step"]
    nxt = (int(st["running"] // step) + 1) * step
    return {"milestone": nxt, "gap": nxt - st["running"], "step": step}


def eligible_hooks(cfg, st):
    """Hook types that are TRUE for this day's data, in priority order."""
    out = []
    if st["today"]["day"] == 1:
        out.append("launch")
    if st["received"] > 0 and len(st["prev"]) >= 2 and st["received"] > st["best_prev"]:
        out.append("record")
    if st["running"] > 0:
        m = milestone_info(cfg, st)
        if 0 < m["gap"] <= 0.25 * m["step"]:
            out.append("milestone")
    if st["count"] > 0 and st["prev_count"] > 0 and st["count"] > st["prev_count"]:
        out.append("growth")
    if st["count"] == 0:
        out.append("zero")
    elif st["prev_count"] >= 4 and st["count"] <= st["prev_count"] / 2:
        out.append("slow")
    out.append("countdown")
    return out


def pick_hook(cfg, st):
    return eligible_hooks(cfg, st)[0]


# ---------------------------------------------------------------- scripts
def script_lines(script):
    """Normalise a script to a list of {role, roman, urdu}. Supports the older one-blob format."""
    if "lines" in script:
        return [{"role": l["role"], "roman": l["roman"], "urdu": l["urdu"]} for l in script["lines"]]
    return [{"role": "result", "roman": script["subtitle_roman"], "urdu": script["voice_urdu_script"]}]


def consented_names(day):
    return [x["first_name"] for x in day["donors"] if x["consent"] and x["first_name"] != ANON]


def validate_script(script, day, st, cfg):
    """Raises ValidationError on problems; returns a list of warnings."""
    s = public_keys(script)
    errs, warns = [], []
    for k in ("date", "day", "subtitle_roman", "voice_urdu_script", "thanked_names"):
        if k not in s:
            errs.append(f"missing field: {k}")
    if errs:
        raise ValidationError("; ".join(errs))
    if s["date"] != day["date"]:
        errs.append("script date does not match the day file")
    if s["day"] != day["day"]:
        errs.append("script day does not match the day file")
    if "received_yesterday_total" in s and abs(s["received_yesterday_total"] - st["received"]) > 1e-6:
        errs.append(f"received_yesterday_total {s['received_yesterday_total']} differs from the donor list sum {fmt_amt(st['received'])}")
    if "today_goal" in s and s["today_goal"] != day["today_goal"]:
        errs.append("today_goal differs from the day file")
    if sorted(s["thanked_names"]) != sorted(consented_names(day)):
        errs.append("thanked_names must exactly match the consented first names in the day file")
    if not (isinstance(s["subtitle_roman"], str) and s["subtitle_roman"].strip()):
        errs.append("subtitle_roman is empty")
    if not (isinstance(s["voice_urdu_script"], str) and s["voice_urdu_script"].strip()):
        errs.append("voice_urdu_script is empty")

    hook_type = s.get("hook_type")
    if hook_type is not None:
        if hook_type not in HOOK_TYPES:
            errs.append(f"unknown hook_type '{hook_type}'")
        elif hook_type not in eligible_hooks(cfg, st):
            errs.append(f"hook_type '{hook_type}' is not true for this day's data (allowed: {eligible_hooks(cfg, st)})")

    if "lines" in s:
        seen = []
        for i, l in enumerate(s["lines"]):
            if not isinstance(l, dict) or set(l) != {"role", "roman", "urdu"}:
                errs.append(f"lines[{i}] must have exactly role, roman, urdu")
                continue
            if l["role"] not in ROLES:
                errs.append(f"lines[{i}] unknown role '{l['role']}'")
            if not (isinstance(l["roman"], str) and l["roman"].strip() and isinstance(l["urdu"], str) and l["urdu"].strip()):
                errs.append(f"lines[{i}] roman/urdu must be non-empty text")
            seen.append(l["role"])
        order = [ROLES.index(r) for r in seen if r in ROLES]
        if order != sorted(order):
            errs.append("lines must follow the order: " + ", ".join(ROLES))
        if seen and seen[0] != "hook":
            errs.append("the first line must be the hook")
        for need in ("result", "goal"):
            if need not in seen:
                errs.append(f"a '{need}' line is required")
        joined_roman = " ".join(l["roman"] for l in s["lines"] if isinstance(l, dict) and "roman" in l)
        if joined_roman.strip() != s["subtitle_roman"].strip():
            warns.append("subtitle_roman differs from the joined line texts (video uses the lines)")
    words = len(s["subtitle_roman"].split())
    if words > 110:
        warns.append(f"script has {words} words (target 75-100, about 30-40 s)")
    elif words < 40:
        warns.append(f"script has only {words} words (target 75-100)")
    if errs:
        raise ValidationError("; ".join(errs))
    return warns


# ---------------------------------------------------------------- privacy lint
PRIVACY_PATTERNS = [
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "looks like an email address"),
    (re.compile(r"\d{9,}"), "contains a long digit sequence (phone/account/transaction number?)"),
    (re.compile(r"\+92|\b03\d{2}[- ]?\d{7}\b"), "looks like a Pakistani phone number"),
    (re.compile(r"https?://|www\.", re.I), "contains a link"),
]


def check_privacy(base):
    problems = []
    files = glob.glob(os.path.join(base, "data", "**", "*.json"), recursive=True)
    files += glob.glob(os.path.join(base, "scripts", "*.json"))
    for path in files:
        if os.path.basename(path) == "config.json":
            continue
        with open(path, encoding="utf-8") as f:
            text = f.read()
        for pat, why in PRIVACY_PATTERNS:
            m = pat.search(text)
            if m:
                problems.append(f"{os.path.relpath(path, base)}: {why} ('{m.group(0)[:20]}')")
    return problems
