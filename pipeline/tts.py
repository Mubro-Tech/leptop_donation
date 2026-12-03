"""Text-to-speech per line, plus audio mixing.

Providers (config data/config.json -> tts.provider, or env LF_TTS):
  edge  - Microsoft Edge neural voices via the edge-tts package (default, Urdu voices exist). Unofficial; can break.
  gtts  - Google Translate TTS via gTTS (fallback; robotic).
  none  - no voice: silent track with estimated timing (video still renders with subtitles).
If a provider fails for a line, the next one is tried; if all fail the line is silent and the report says so.
"""
import array
import asyncio
import math
import os
import subprocess
import wave

RATE = 44100


def _run(cmd):
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def est_duration(text):
    return max(1.8, len(text.split()) / 2.3)


def _edge(text, out, voice, rate):
    import edge_tts

    async def go():
        await asyncio.wait_for(edge_tts.Communicate(text, voice, rate=rate).save(out), timeout=60)

    asyncio.run(go())


def _gtts(text, out):
    from gtts import gTTS
    gTTS(text=text, lang="ur").save(out)


def _to_wav(src, dst):
    _run(["ffmpeg", "-y", "-v", "error", "-i", src, "-ar", str(RATE), "-ac", "1", "-sample_fmt", "s16", dst])


def _wav_duration(path):
    with wave.open(path) as w:
        return w.getnframes() / w.getframerate()


def synth_lines(lines, cfg, workdir):
    """Returns a list of dicts: {wav, dur, provider} (wav is None when silent)."""
    wanted = os.environ.get("LF_TTS", cfg["tts"]["provider"])
    order = {"edge": ["edge", "gtts"], "gtts": ["gtts"], "none": []}.get(wanted, [])
    voice, rate = cfg["tts"]["voice"], cfg["tts"]["rate"]
    results = []
    for i, ln in enumerate(lines):
        res = {"wav": None, "dur": est_duration(ln["roman"]), "provider": "silent"}
        mp3 = os.path.join(workdir, f"line{i}.mp3")
        wav = os.path.join(workdir, f"line{i}.wav")
        for p in order:
            try:
                last = None
                for _ in range(2):
                    try:
                        _edge(ln["urdu"], mp3, voice, rate) if p == "edge" else _gtts(ln["urdu"], mp3)
                        last = None
                        break
                    except Exception as e:  # retry once
                        last = e
                if last:
                    raise last
                _to_wav(mp3, wav)
                dur = _wav_duration(wav)
                if dur > 0.3:
                    res = {"wav": wav, "dur": dur, "provider": p}
                    break
            except Exception as e:
                print(f"[tts] {p} failed for line {i}: {str(e)[:120]}")
        results.append(res)
    return results


def mix_audio(placements, dings, total_dur, out_wav):
    """placements: [(start_sec, wav_path)], dings: [sec]. Writes a mono 16-bit wav."""
    n = int(total_dur * RATE) + 1
    buf = array.array("h", [0]) * n
    for start, path in placements:
        with wave.open(path) as w:
            data = array.array("h")
            data.frombytes(w.readframes(w.getnframes()))
        off = int(start * RATE)
        for i, s in enumerate(data):
            j = off + i
            if j >= n:
                break
            v = buf[j] + s
            buf[j] = max(-32768, min(32767, v))
    ding_len = int(0.22 * RATE)
    for t in dings:
        off = int(t * RATE)
        for i in range(ding_len):
            j = off + i
            if j >= n:
                break
            env = math.exp(-i / (0.06 * RATE))
            v = buf[j] + int(0.22 * 32767 * env * math.sin(2 * math.pi * 1320 * i / RATE))
            buf[j] = max(-32768, min(32767, v))
    with wave.open(out_wav, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(buf.tobytes())
