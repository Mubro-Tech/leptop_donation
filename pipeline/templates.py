"""Template script builder (fallback / starting point).

Muse (or you) can write fresher wording, but the script must keep the same JSON shape.
Every number comes from the data file; hooks are only used when they are TRUE for the data.
"""
import json
import os

from .data import (ANON, build_stats, consented_names, fmt_amt, load_config,
                   load_days, load_names_ur, milestone_info, pick_hook, ValidationError)


def _join(names, sep_last, comma):
    if len(names) <= 1:
        return "".join(names)
    return comma.join(names[:-1]) + f" {sep_last} " + names[-1]


def build_script(base, date, hook_type=None):
    cfg = load_config(base)
    days = load_days(base)
    st = build_stats(days, date)
    day = st["today"]
    names_ur = load_names_ur(base)
    v = day["day"] % 2

    hook_type = hook_type or pick_hook(cfg, st)
    received, count, running = fmt_amt(st["received"]), st["count"], fmt_amt(st["running"])
    remaining = fmt_amt(max(0, cfg["laptop_target"] - st["running"]))
    td = cfg["total_days"]

    # ---- hook
    if hook_type == "launch":
        hook = (f"Assalam o Alaikum! {td} din, ek laptop. Chalo shuru karte hain.",
                f"السلام علیکم! {td} دن، ایک لیپ ٹاپ۔ چلیں شروع کرتے ہیں۔")
    elif hook_type == "record":
        hook = (f"Kal ka din record bana: {received} rupay ek din mein!",
                f"کل کا دن ریکارڈ بنا: ایک دن میں {received} روپے!")
    elif hook_type == "milestone":
        m = milestone_info(cfg, st)
        hook = (f"Sirf {fmt_amt(m['gap'])} rupay aur, aur {m['milestone']} poore ho jayenge!",
                f"صرف {fmt_amt(m['gap'])} روپے اور، اور {m['milestone']} پورے ہو جائیں گے!")
    elif hook_type == "growth":
        hook = (f"Pehle {st['prev_count']} log the, ab {count} log. Karwan barh raha hai!",
                f"پہلے {st['prev_count']} لوگ تھے، اب {count} لوگ۔ کارواں بڑھ رہا ہے!")
    elif hook_type == "zero":
        hook = ("Kal kisi ne madad nahi ki. Koi baat nahi, aaj phir koshish karte hain.",
                "کل کسی نے مدد نہیں کی۔ کوئی بات نہیں، آج پھر کوشش کرتے ہیں۔")
    elif hook_type == "slow":
        hook = (f"Kal sirf {count} log the. Aaj aap ka saath chahiye.",
                f"کل صرف {count} لوگ تھے۔ آج آپ کا ساتھ چاہیے۔")
    else:
        hook_type = "countdown"
        hook = (f"Din {day['day']} of {td}: abhi {remaining} rupay baqi hain.",
                f"دن {day['day']}، کل {td} میں سے: ابھی {remaining} روپے باقی ہیں۔")

    # ---- result
    if count == 0:
        result = (f"Kal koi payment nahi aayi. Ab tak {running} rupay jama hain.",
                  f"کل کوئی ادائیگی نہیں آئی۔ اب تک {running} روپے جمع ہیں۔")
    elif count == 1:
        result = (f"Kal ek shakhs ne {received} rupay bheje. Ab tak {running} rupay jama hue.",
                  f"کل ایک شخص نے {received} روپے بھیجے۔ اب تک {running} روپے جمع ہوئے۔")
    else:
        result = (f"Kal {count} logon ne {received} rupay bheje. Ab tak {running} rupay jama hue.",
                  f"کل {count} لوگوں نے {received} روپے بھیجے۔ اب تک {running} روپے جمع ہوئے۔")

    # ---- thanks
    named = sorted([x for x in day["donors"] if x["consent"]], key=lambda x: (-x["amount"], x["first_name"]))
    top = [x["first_name"] for x in named[:3]]
    has_rest = len(named) > 3 or any(not x["consent"] for x in day["donors"])
    if top:
        r_names = _join(top, "aur", ", ")
        u_names = _join([names_ur.get(n.lower(), n) for n in top], "اور", "، ")
        r = f"Sab se pehle shukriya {r_names}."
        u = f"سب سے پہلے شکریہ {u_names}۔"
        if has_rest:
            r += " Aur baqi sab ka bhi dil se shukriya."
            u += " اور باقی سب کا بھی دل سے شکریہ۔"
        thanks = (r, u)
    elif count > 0:
        thanks = ("Un sab ka shukriya jinhon ne naam nahi likhwana chaha.",
                  "ان سب کا شکریہ جنہوں نے اپنا نام ظاہر نہیں کرنا چاہا۔")
    else:
        thanks = ("Aaj shukriya un sab ka jo saath hain. Aap ki dua hi bohat hai.",
                  "آج شکریہ ان سب کا جو ساتھ ہیں۔ آپ کی دعا ہی بہت ہے۔")

    purpose = [
        ("Mujhe kaam ke liye laptop chahiye, taake main online kaam shuru kar sakun.",
         "مجھے کام کے لیے لیپ ٹاپ چاہیے، تاکہ میں آن لائن کام شروع کر سکوں۔"),
        ("Ye laptop mere online kaam ki shuruaat hai.",
         "یہ لیپ ٹاپ میرے آن لائن کام کی شروعات ہے۔"),
    ][v]
    goal = (f"Aaj ka goal {fmt_amt(day['today_goal'])} rupay hai.",
            f"آج کا ہدف {fmt_amt(day['today_goal'])} روپے ہے۔")
    ask = [
        ("Rs 10 bhi bahut hain. QR scan karo.",
         "10 روپے بھی بہت ہیں۔ کیو آر اسکین کریں۔"),
        ("Jo ho sake bhej do, chahe Rs 10 hi sahi. QR scan karo.",
         "جو ہو سکے بھیج دیں، چاہے 10 روپے ہی سہی۔ کیو آر اسکین کریں۔"),
    ][v]
    teaser = [
        ("Kal phir milte hain. Aap ka naam kal ki video mein aa sakta hai.",
         "کل پھر ملتے ہیں۔ آپ کا نام کل کی ویڈیو میں آ سکتا ہے۔"),
        ("Kal dekhte hain ki aaj kitne log saath aate hain. Milte hain!",
         "کل دیکھتے ہیں کہ آج کتنے لوگ ساتھ آتے ہیں۔ ملتے ہیں!"),
    ][v]

    parts = [("hook", hook), ("result", result), ("thanks", thanks), ("purpose", purpose),
             ("goal", goal), ("ask", ask), ("teaser", teaser)]
    lines = [{"role": r, "roman": a, "urdu": b} for r, (a, b) in parts]
    return {
        "day": day["day"],
        "date": day["date"],
        "hook_type": hook_type,
        "lines": lines,
        "subtitle_roman": " ".join(l["roman"] for l in lines),
        "voice_urdu_script": " ".join(l["urdu"] for l in lines),
        "received_yesterday_total": st["received"],
        "today_goal": day["today_goal"],
        "thanked_names": consented_names(day),
    }


def write_script(base, date, force=False):
    path = os.path.join(base, "scripts", f"{date}.json")
    if os.path.exists(path) and not force:
        raise ValidationError(f"{path} already exists (use --force to overwrite)")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    script = build_script(base, date)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(script, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return path, script
