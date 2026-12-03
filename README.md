# #LaptopFund video pipeline

Turns one small JSON file per day into a 30-40 second vertical video (animation + Roman Urdu subtitles + Urdu voice).
A **commit** to this public repo starts GitHub Actions, which renders the video. Nothing in the render step is AI.

## How a day works
1. A payment arrives (later: a separate Gmail alert). You check your real wallet/bank balance.
2. Only **confirmed** payments go into `data/days/YYYY-MM-DD.json` (first name, amount, consent).
3. A script goes into `scripts/YYYY-MM-DD.json`. Muse can write it, or create a template:
   `python run.py make-script YYYY-MM-DD`
   Read it, edit the wording if you like.
4. Commit both files -> Actions renders -> download the video from the run's **Artifacts** (mp4 + srt + report).
5. Look at the video, then upload it yourself (start with one platform).

## Files
```
data/config.json        series settings (SET laptop_target, then demo -> false)
data/names_ur.json      optional: first name -> Urdu spelling (better voice pronunciation)
data/days/DATE.json     public day file
scripts/DATE.json       the day's script (lines per role)
assets/qr.png           optional: your real payment QR (shown in the "ask" scene)
samples/                fake data to try everything (names are Example1, Example2 ...)
```

### Day file (public repo - keep it this small)
```json
{ "day": 5, "date": "2026-12-08", "currency": "PKR", "today_goal": 1500,
  "donors": [
    { "first_name": "Ali", "amount": 200, "consent": true },
    { "first_name": "Anonymous", "amount": 60, "consent": false }
  ],
  "anonymous_count": 2 }
```
* Donor objects have exactly `first_name`, `amount`, `consent` - nothing else.
* One word per name. A donor **without consent** must appear only as the single `Anonymous` entry (amounts added together); their real name never enters the public repo.
* `anonymous_count` (optional) = how many people are inside the Anonymous entry.
* No donors that day: `"donors": []` - the video says so honestly.
* The day's total is **computed**, never typed. The running total adds all earlier day files.

### Script file
`lines` use these roles in this order: `hook, result, thanks, purpose, goal, ask, teaser`; each line has `roman` (subtitles) and `urdu` (voice, Urdu script). The file also keeps `subtitle_roman`, `voice_urdu_script`, `thanked_names`, `received_yesterday_total`, `today_goal`, `hook_type`.

**Honest hooks:** `hook_type` must be true for the data (`launch`, `record`, `milestone`, `growth`, `zero`, `slow`, `countdown`). The check refuses e.g. "record" on a day that was not a record.

## Commands
```
pip install -r requirements.txt     (needs ffmpeg installed)
python -m unittest discover -s tests
python run.py privacy
python run.py --base samples render 2026-12-07 --out out     # try the samples
python run.py make-script 2026-12-08
python run.py validate 2026-12-08
python run.py render 2026-12-08
```
`LF_TTS=none` renders without voice (silent, subtitles only).

## Voice
`data/config.json -> tts`: provider `edge` (Microsoft Edge neural voices, voice `ur-PK-AsadNeural`; women's voice `ur-PK-UzmaNeural`), fallback `gtts`, or `none`.
These are unofficial services and can break; the run report lists which voice was used and warns if a line has no voice.
**Always listen to the first video before posting.** Check how names and numbers sound; add Urdu spellings of names in `data/names_ur.json`.

## Set up on GitHub
1. Create a **public** repo, upload all these files (drag and drop works), keep the folder structure.
2. Repo -> Settings -> Actions -> allow actions.
3. Edit `data/config.json`: real `laptop_target`, then `"demo": false`. Put your QR image at `assets/qr.png`.
4. Add a day file + script, commit. Or: Actions tab -> "Render daily video" -> Run workflow.
5. Open the finished run -> Artifacts -> download.

## Safety rules (public repo)
* Never commit: full names, emails, phone numbers, account/transaction numbers, screenshots, tokens. `python run.py privacy` runs in every build and fails if it sees emails, phone-like or long numbers, or links in data/scripts.
* Keep `private/` (pending, unconfirmed payments) out of git - it is in `.gitignore`.
* Use GitHub Secrets for any key; never print them. Do not run workflows with secrets on pull requests from strangers.
* Announce only payments you confirmed in your own wallet/bank.
