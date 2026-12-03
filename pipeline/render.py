"""Render one day: validate -> voice -> mix audio -> draw frames -> mp4 (+ srt + report)."""
import json
import os
import subprocess
import tempfile

from .data import (ValidationError, build_stats, load_config, load_days, pick_hook,
                   script_lines, validate_script)
from .draw import FPS, H, W
from .scenes import Context, draw_frame
from .tts import mix_audio, synth_lines


def _srt_time(sec):
    ms = int(round(sec * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def render(base, date, outdir):
    cfg = load_config(base)
    days = load_days(base)
    st = build_stats(days, date)
    spath = os.path.join(base, "scripts", f"{date}.json")
    if not os.path.exists(spath):
        raise ValidationError(f"no script for {date}: expected scripts/{date}.json "
                              f"(create one with: python run.py make-script {date}, or ask Muse to write it)")
    with open(spath, encoding="utf-8") as f:
        script = json.load(f)
    warnings = validate_script(script, st["today"], st, cfg) + st["warnings"]
    lines = script_lines(script)
    hook_type = script.get("hook_type") or pick_hook(cfg, st)

    work = tempfile.mkdtemp(prefix="lf_")
    voice = synth_lines(lines, cfg, work)
    ctx = Context(cfg, st, lines, voice, hook_type, base)

    audio = os.path.join(work, "mix.wav")
    mix_audio([(l["start"], v["wav"]) for l, v in zip(ctx.tl, voice) if v["wav"]],
              ctx.ding_times(), ctx.total, audio)

    os.makedirs(outdir, exist_ok=True)
    mp4 = os.path.join(outdir, f"{date}.mp4")
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-i", audio, "-c:v", "libx264", "-pix_fmt", "yuv420p",
           "-crf", "20", "-preset", "veryfast", "-c:a", "aac", "-b:a", "128k", "-shortest", mp4]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    n = int(ctx.total * FPS) + 1
    for i in range(n):
        proc.stdin.write(draw_frame(i / FPS, ctx).tobytes())
    proc.stdin.close()
    err = proc.stderr.read().decode(errors="replace")
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed: " + err[-500:])

    with open(os.path.join(outdir, f"{date}.srt"), "w", encoding="utf-8") as f:
        for i, l in enumerate(ctx.tl, 1):
            f.write(f"{i}\n{_srt_time(l['start'])} --> {_srt_time(l['end'])}\n{l['roman']}\n\n")

    providers = sorted({v["provider"] for v in voice})
    if "silent" in providers:
        warnings.append("some or all lines have NO VOICE (TTS unavailable) - check the log, then re-run")
    if ctx.total > 45:
        warnings.append(f"video is {ctx.total:.0f} s long (target 30-40 s)")
    if cfg.get("demo"):
        warnings.append("config 'demo' is true: the video carries a DEMO tag")
    report = {"date": date, "day": ctx.day, "hook_type": hook_type, "duration_sec": round(ctx.total, 1),
              "voice_providers": providers, "running_total": st["running"], "warnings": warnings}
    with open(os.path.join(outdir, f"{date}.report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    return report
