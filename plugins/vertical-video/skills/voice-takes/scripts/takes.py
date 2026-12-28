"""Cut every take of every sentence of a voice recording and let the author compare them (skill `voice-takes`).

  uv run --with faster-whisper --with numpy python -I takes.py split D [--raw a.wav …] [--lang fr] [--model large-v3-turbo]
  python3 -I takes.py page D             (takes.json changed: write the page again)
  python3 -I takes.py apply D -          (the text the page copied, on stdin)
  uv run --with numpy python -I takes.py montage D [--gap 0.8]
  uv run --with faster-whisper --with numpy python -I takes.py cues D voix.fr.wav

split    transcribes each recording locally, WITHOUT the script as a prompt (a prompt hides slips), finds every attempt
         at every line of D/narration.md, in any order and in any file, cuts it on the measured silences, transcribes the
         cut alone, measures it, and writes D/takes.json, D/.check/takes/*.wav and the page D/.check/takes/index.html.
         A take added by hand (its « wav » is not named like a cut, 03-2.wav) is kept, with its clip and the choice of it.
apply    puts the author's choices and remarks in takes.json.
montage  joins the chosen takes, levels matched, room tone between them, into D/voix.choix.wav: the raw file to give to
         the voice preparation. The recordings are only read.
cues     looks for « je reprends », « pardon »… left in a prepared voice, in short windows.
"""
import argparse
import difflib
import hashlib
import json
import pathlib
import platform
import re
import subprocess
import sys
import unicodedata

HERE = pathlib.Path(__file__).resolve().parent
SR = 48000
RAW_EXT = {".wav", ".m4a", ".mp3", ".flac", ".aif", ".aiff"}
MADE = ("voix.", "voice.")                       # files the voice preparation writes, never a recording
CUT = re.compile(r"\d{2,}-\d+\.wav")             # the names split gives its cuts; a take with any other name was added by hand
FR = dict(zip(map(str, range(21)), "zéro un deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize dix-sept "
                                   "dix-huit dix-neuf vingt".split()))


def norm(t, lang):
    if lang == "fr":
        t = re.sub(r"\d+", lambda m: FR.get(m[0], m[0]), t)
    t = re.sub(r"(?<=\w)\.(?=\w)", {"fr": " point "}.get(lang, " dot "), t)   # an address is written with dots, said in words
    return "".join(c for c in unicodedata.normalize("NFKD", t.lower()) if c.isalnum())


def narration_lines(d):   # as the teleprompter and the voice preparation read it
    return [l.strip() for l in (d / "narration.md").read_text(encoding="utf-8").splitlines()
            if l.strip() and not l.startswith(("#", ">", "À lire", "Les lignes"))]


def ff(*a, **k):
    return subprocess.run(["ffmpeg", "-hide_banner", "-nostats", *map(str, a)], check=True, capture_output=True, **k)


def load(f, sr=SR, af="anull"):
    import numpy as np
    return np.frombuffer(ff("-v", "error", "-i", f, "-af", af, "-ar", sr, "-ac", 1, "-f", "f32le", "-").stdout, dtype=np.float32)


def recordings(d, raw):
    if raw:
        fs = [pathlib.Path(r).resolve() for r in raw]
    else:
        fs = [f for p in (d, d / "audio") if p.is_dir() for f in sorted(p.iterdir())
              if f.suffix.lower() in RAW_EXT and not f.name.lower().startswith(MADE)]
    seen, out = {}, []
    for f in fs:   # some recorders write the same take twice (« _orig » and « _edit »)
        h = hashlib.md5(ff("-v", "error", "-i", f, "-f", "s24le", "-").stdout).hexdigest()
        if h in seen:
            print(f"{f.name}: same sound as {seen[h]}, ignored")
            continue
        seen[h] = f.name
        out.append(f)
    if not out:
        sys.exit(f"no recording in {d} or {d / 'audio'}: give them with --raw")
    return out


def labels(files):
    short = [(re.search(r"(MIC\d+|DJI_\d+)", f.stem) or [f.stem])[0] for f in files]
    return [s if short.count(s) == 1 else f.stem for s, f in zip(short, files)]


def find_attempts(words, lines, lang):
    """Best set of non-overlapping word spans that each look like one line: [(i, j, line, ratio)]. Any order, any
    number of attempts per line; what matches nothing (a restart cue, a comment) stays outside."""
    ws = [norm(w["w"], lang) for w in words]
    ls = [norm(l, lang) for l in lines]
    n, ends = len(ws), {}
    for li, l in enumerate(ls):
        sm = difflib.SequenceMatcher(autojunk=False)
        sm.set_seq2(l)
        for i in range(n):
            s = ""
            for j in range(i, n):
                s += ws[j]
                if len(s) > 1.5 * len(l) + 4:
                    break
                if len(s) < 0.6 * len(l):
                    continue
                sm.set_seq1(s)
                if sm.real_quick_ratio() < 0.62 or sm.quick_ratio() < 0.62:
                    continue
                r = sm.ratio()
                if r >= 0.62:
                    ends.setdefault(j + 1, []).append((i, li, r, (r - 0.55) * len(l)))
    best = [(0.0, None)] * (n + 1)
    for e in range(1, n + 1):
        best[e] = (best[e - 1][0], None)
        for i, li, r, w in ends.get(e, []):
            if best[i][0] + w > best[e][0]:
                best[e] = (best[i][0] + w, (i, li, r))
    out, e = [], n
    while e > 0:
        if best[e][1] is None:
            e -= 1
        else:
            i, li, r = best[e][1]
            out.append((i, e, li, r))
            e = i
    return out[::-1]


def envelope(x, h=480):
    import numpy as np
    n = len(x) // h
    return 20 * np.log10(np.sqrt((x[:n * h].reshape(n, h).astype(float) ** 2).mean(1)) + 1e-9)


def bounds(env, words, i, j):
    """Start and end of the voice of words[i:j], in seconds, measured on the sound: transcription times are off by up
    to half a second at the edges of a sentence."""
    import numpy as np
    th = max(np.percentile(env, 5) + 15, -60)
    mid = lambda w: (w["s"] + w["e"]) / 2

    def quietest(a, b, wider=None):   # middle of the longest silence, else the same between wider bounds (a word heard on the
        # wrong side of the silence), else the quietest 80 ms
        a, b = int(a * 100), max(int(b * 100), int(a * 100) + 9)
        best, k = (0, 0), a
        while k < min(b, len(env)):
            e = k
            while e < min(b, len(env)) and env[e] <= th:
                e += 1
            best = max(best, (e - k, k))
            k = e + 1
        if best[0] >= 8:
            return best[1] + best[0] // 2
        if wider:
            return quietest(*wider)
        s = np.convolve(env[a:b], np.ones(8) / 8, "valid")
        return a + int(s.argmin()) + 4
    lo = quietest(mid(words[i - 1]), mid(words[i]), (mid(words[i - 1]), mid(words[min(i + 1, j - 1)]))) if i else 0
    hi = quietest(mid(words[j - 1]), mid(words[j]), (mid(words[j - 1]), mid(words[min(j + 1, len(words) - 1)]))) if j < len(words) else len(env)

    def walk(p, step, stop):   # to the first 0.2 s without voice
        quiet, last = 0, p
        while p != stop and quiet < 20:
            if 0 <= p < len(env) and env[p] > th:
                quiet, last = 0, p
            else:
                quiet += 1
            p += step
        return last
    a = walk(max(lo, int(mid(words[i]) * 100)), -1, lo - 1)
    b = walk(min(hi - 1, int(mid(words[j - 1]) * 100)), 1, hi)
    a, b = max(a, lo), min(b, hi - 1) + 1
    loud = env[a:b] > th
    runs, k = [], 0
    while k < len(loud):   # voiced runs separated by 0.2 s or more without voice
        if loud[k]:
            e, q = k, 0
            while e < len(loud) and q < 20:
                q = 0 if loud[e] else q + 1
                e += 1
            runs.append((k, e - q))
            k = e
        else:
            k += 1
    top = env[a:b].max()
    faint = lambda r: r[1] - r[0] < 35 and env[a + r[0]:a + r[1]].max() < top - 14   # short and far below the voice
    while len(runs) > 1 and faint(runs[0]):
        runs.pop(0)
    while len(runs) > 1 and faint(runs[-1]):
        runs.pop()
    return ((a + runs[0][0]) / 100, (a + runs[-1][1]) / 100) if runs else (a / 100, b / 100)


def measure(x):
    """Loudness, peak, intonation (spread of the pitch, semitones) and inner pauses of one take."""
    import numpy as np
    err = ff("-f", "f32le", "-ar", SR, "-ac", 1, "-i", "-", "-af", "apad=pad_dur=1,ebur128", "-f", "null", "-", input=x.tobytes()).stderr.decode()
    lufs = float(re.findall(r"I:\s+(-?[\d.]+|-inf) LUFS", err)[-1])
    env, y = envelope(x), x[::3]
    th = env.max() - 30
    pauses, c = [], 0
    for q in list(env[8:-14] < th) + [False]:
        if q:
            c += 1
        else:
            if c >= 25:
                pauses.append(round(c / 100, 2))
            c = 0
    f0 = []
    for i in range(0, len(y) - 800, 160):
        w = y[i:i + 800] * np.hanning(800)
        if 20 * np.log10(np.sqrt((w ** 2).mean()) + 1e-9) < th - 4:
            continue
        r = np.correlate(w, w, "full")[799:]
        k = 40 + int(r[40:230].argmax())
        if r[0] > 0 and r[k] / r[0] > 0.55:
            f0.append(16000 / k)
    st = 12 * np.log2(np.array(f0) / np.median(f0)) if f0 else np.zeros(1)
    st = st[abs(st) < 11]
    return {"lufs": lufs, "crete": round(float(20 * np.log10(abs(x).max() + 1e-9)), 1), "ton": round(float(np.percentile(st, 95) - np.percentile(st, 5)), 1),
            "pauses": pauses, "sature": bool((abs(x) >= 0.999).sum() > 3)}


def gaps_in_words(text, heard, lang):
    """What was heard instead of the script: [« script → entendu »]."""
    a = [w for w in re.split(r"[\s'’]+", text) if norm(w, lang)]
    b = [w for w in re.split(r"[\s'’]+", heard) if norm(w, lang)]
    sm = difflib.SequenceMatcher(None, [norm(w, lang) for w in a], [norm(w, lang) for w in b], autojunk=False)
    clean = lambda ws: " ".join(ws).strip(" ,.;:?!…«»") or "∅"
    out = [f"{clean(a[i:j])} → {clean(b[k:l])}" for op, i, j, k, l in sm.get_opcodes() if op != "equal"]
    return [o for o in out if norm(o.split(" → ")[0], lang) != norm(o.split(" → ")[1], lang)]


def open_model(name, device):
    """On an Apple chip the Metal backend gives the same text about ten times faster; elsewhere, the processor."""
    from faster_whisper import WhisperModel
    if device == "mps" or (device == "auto" and sys.platform == "darwin" and platform.machine() == "arm64"):
        try:
            return WhisperModel(name, device="mps", compute_type="float16")
        except (ValueError, RuntimeError) as e:
            print(f"Metal backend not available ({e}): processor used, slower")
    return WhisperModel(name, device="cpu", compute_type="int8")


def missed_voice(env, words):
    """Stretches of voice where the transcription wrote no word: it can skip a whole retake."""
    import numpy as np
    th = max(np.percentile(env, 5) + 15, -60) + 4
    out, k = [], 0
    while k < len(env):
        if env[k] <= th:
            k += 1
            continue
        e, q = k, 0
        while e < len(env) and q < 50:
            q = 0 if env[e] > th else q + 1
            e += 1
        out.append((k / 100, (e - q) / 100))
        k = e
    free = []
    for s, e in out:
        t = s
        for w in sorted(words, key=lambda w: w["s"]):
            if w["e"] > t and w["s"] < e:
                if w["s"] - t > 0.7:
                    free.append((t, w["s"]))
                t = max(t, w["e"])
        if e - t > 0.7:
            free.append((t, e))
    return free


def cmd_split(d, a):
    lines, files = narration_lines(d), recordings(d, a.raw)
    names, work = labels(files), d / ".check" / "takes"
    work.mkdir(parents=True, exist_ok=True)
    for f in work.glob("*.wav"):   # this script's own cuts, not the clips added by hand
        if CUT.fullmatch(f.name):
            f.unlink()
    cache_file, model = work / "transcriptions.json", None
    cache = json.loads(cache_file.read_text()) if cache_file.exists() else {}

    def heard(x16):   # kept by sound, model and language: adding a recording costs only its own time
        nonlocal model
        k = hashlib.md5(x16.tobytes()).hexdigest() + a.model + a.lang
        if k not in cache:
            model = model or open_model(a.model, a.device)
            cache[k] = hear(x16)
        return cache[k]

    def hear(x16):
        segs, _ = model.transcribe(x16, language=a.lang, word_timestamps=True, condition_on_previous_text=False)
        return [{"w": w.word, "s": float(w.start), "e": float(w.end)} for s in segs for w in s.words]
    found, outside = {i: [] for i in range(len(lines))}, []
    for f, name in zip(files, names):
        x, x16 = load(f), load(f, 16000, "dynaudnorm=f=500:g=31")
        env, ws, used = envelope(x), heard(x16), set()
        for s, e in missed_voice(env, ws):   # listened to again, alone
            s0 = max(0, s - 0.3)
            again = [{"w": w["w"], "s": w["s"] + s0, "e": w["e"] + s0} for w in heard(x16[int(s0 * 16000):int((e + 0.3) * 16000)])]
            again = [w for w in again if s - 0.2 <= (w["s"] + w["e"]) / 2 <= e + 0.2]
            near = [norm(w["w"], a.lang) for w in ws if w["e"] > s - 1 and w["s"] < e + 1]
            if all(norm(w["w"], a.lang) in near for w in again) or re.search(r"(?i)sous-titr|subtitle|amara", "".join(w["w"] for w in again)):
                continue   # the end of a word already heard, or what the model writes on a noise
            print(f'{name}: voice at {s:.1f}-{e:.1f} missed at first, heard « {"".join(w["w"] for w in again).strip()} »')
            ws = sorted(ws + again, key=lambda w: w["s"])
        for i, j, li, _ in find_attempts(ws, lines, a.lang):
            used.update(range(i, j))
            s, e = bounds(env, ws, i, j)
            found[li].append({"fichier": str(f.relative_to(d)) if f.is_relative_to(d) else str(f), "nom": name, "de": s, "a": e, "x": x})
        for k, w in enumerate(ws):
            if k not in used:
                if outside and outside[-1]["nom"] == name and w["s"] - outside[-1]["a"] < 1:
                    outside[-1]["a"], outside[-1]["texte"] = round(w["e"], 2), outside[-1]["texte"] + w["w"]
                else:
                    outside.append({"nom": name, "de": round(w["s"], 2), "a": round(w["e"], 2), "texte": w["w"].strip()})
    before = read(d)["lignes"] if (d / "takes.json").exists() else []
    by_hand = lambda l: [t for t in l.get("prises", []) if not CUT.fullmatch(t.get("wav", ""))]
    old, out = {l["texte"]: l for l in before}, []
    for li, text in enumerate(lines):
        ts, prev = [], old.get(text, {})
        added = by_hand(prev)
        for t in found[li]:
            x = t.pop("x")
            same = [o for o in found[li] if o["nom"] == t["nom"]]
            t["id"] = t["nom"] if len(same) == 1 else f'{t["nom"]} n°{1 + next(k for k, o in enumerate(same) if o is t)}'
            while t["id"] in [o["id"] for o in added]:   # the choice must keep naming the take added by hand
                t["id"] += " bis"
            cut = x[int(max(0, t["de"] - 0.06) * SR):int((t["a"] + 0.12) * SR)]
            t["wav"] = f"{li + 1:02d}-{len(ts) + 1}.wav"
            m = measure(cut)
            ff("-v", "error", "-y", "-f", "f32le", "-ar", SR, "-ac", 1, "-i", "-", "-af",
               f"volume={-20 - m['lufs']:.1f}dB,alimiter=limit=0.9:level=0,afade=t=in:d=0.01,afade=t=out:st={len(cut) / SR - 0.02:.3f}:d=0.02",
               "-c:a", "pcm_s16le", work / t["wav"], input=cut.tobytes())
            said = "".join(w["w"] for w in heard(load(work / t["wav"], 16000, "adelay=300,apad=pad_dur=0.4"))).strip()
            t.update(m, duree=round(t["a"] - t["de"], 2), entendu=said, ecarts=gaps_in_words(text, said, a.lang),
                     accord=round(difflib.SequenceMatcher(None, norm(said, a.lang), norm(text, a.lang), autojunk=False).ratio(), 2))
            ts.append(t)
        # a first proposal, to be reviewed: no long hole inside, closest to the text, then not saturated, then the last take
        best = max(range(len(ts)), key=lambda k: (max(ts[k]["pauses"], default=0) < 1.6, round(ts[k]["accord"] * 25), not ts[k]["sature"], k), default=None)
        decided = prev.get("pourquoi") or prev.get("remarque") or prev.get("refaire")   # a bare proposal is computed again
        # split never proposes a take added by hand: when one is chosen, somebody chose it
        keep = prev.get("choix") if any(t["id"] == prev.get("choix") for t in (ts if decided else []) + added) else None
        out.append({"n": li + 1, "texte": text, "choix": keep or (ts[best]["id"] if ts else None), "pourquoi": prev.get("pourquoi", "") if keep else "",
                    "refaire": bool(keep and prev.get("refaire")) or not (keep or ts), "remarque": prev.get("remarque", "") if keep else "",
                    "prises": [{k: v for k, v in t.items() if k != "nom"} for t in ts] + added})
    for l in before:
        for t in by_hand(l):
            if not any(t is o for new in out for o in new["prises"]):
                print(f'take added by hand NOT kept, no line reads « {l["texte"]} » any more: {json.dumps(t, ensure_ascii=False)}')
    cache_file.write_text(json.dumps(cache, ensure_ascii=False))
    save(d, {"langue": a.lang, "modele": a.model, "lignes": out, "hors_texte": outside})
    report(d)
    cmd_page(d, a)


def save(d, data):
    (d / "takes.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def read(d):
    if not (d / "takes.json").exists():
        sys.exit("no takes.json: run split first")
    return json.loads((d / "takes.json").read_text(encoding="utf-8"))


def report(d):
    data = read(d)
    for l in data["lignes"]:
        print(f'{l["n"]:2d} {l["texte"]}' + ("" if l["prises"] else "   !! NO TAKE FOUND"))
        for t in l["prises"]:
            print(f'   {"*" if t["id"] == l["choix"] else " "} {t["id"]:<14} {t["de"]:7.2f}-{t["a"]:<7.2f} {t["duree"]:.2f}s  {t["lufs"]} LUFS  ton {t["ton"]}  '
                  f'accord {t["accord"]}' + (f'  pauses {t["pauses"]}' if t["pauses"] else "") + ("  SATURE" if t["sature"] else "")
                  + (f'  | {" ; ".join(t["ecarts"])}' if t["ecarts"] else ""))
    for o in data["hors_texte"]:
        print(f'  outside the text: {o["nom"]} {o["de"]}-{o["a"]} « {o["texte"]} »')
    ch = [t for l in data["lignes"] for t in l["prises"] if t["id"] == l["choix"]]
    print(f'{len(data["lignes"])} lines, chosen voice {sum(t["duree"] for t in ch):.1f} s without the breaths between the sentences')


def cmd_page(d, a):
    data = read(d)
    title = next((l[2:].strip() for l in (d / "narration.md").read_text(encoding="utf-8").splitlines() if l.startswith("# ")), d.name)
    page = (HERE / "takes.template.html").read_text(encoding="utf-8")
    payload = json.dumps({"titre": title, "slug": d.name, **data}, ensure_ascii=False).replace("</", "<\\/")
    out = d / ".check" / "takes" / "index.html"
    out.write_text(page.replace("/*DATA*/null", payload), encoding="utf-8")
    print("->", out)


def cmd_apply(d, a):
    data, seen = read(d), 0
    by = {l["n"]: l for l in data["lignes"]}
    for row in sys.stdin.read().splitlines():
        m = re.match(r"\s*(\d+)\s*:\s*([^·|]+?)\s*(?:[·|]\s*(.*))?$", row)
        if not m:
            if row.strip():
                print("ignored:", row)
            continue
        l, who, rest = by.get(int(m[1])), m[2], [p.strip() for p in re.split(r"[·|]", m[3] or "") if p.strip()]
        if not l or who not in [t["id"] for t in l["prises"]] + ["aucune"]:
            sys.exit(f"unknown line or take: {row}")
        new = None if who == "aucune" else who
        if new != l["choix"]:
            print(f'{l["n"]}: {l["choix"]} -> {new}')
            l["pourquoi"] = "choix de l'auteur"
        l["choix"], l["refaire"] = new, "à refaire" in rest
        l["remarque"] = " · ".join(p for p in rest if p != "à refaire")
        seen += 1
    save(d, data)
    print(f"{seen} lines read;", "to record again:", [l["n"] for l in data["lignes"] if l["refaire"]] or "none")
    for l in data["lignes"]:
        if l["remarque"]:
            print(f'  {l["n"]}: {l["remarque"]}')
    cmd_page(d, a)


def cmd_montage(d, a):
    import numpy as np
    data, cache, parts = read(d), {}, []
    missing = [l["n"] for l in data["lignes"] if not l["choix"]]
    if missing:
        sys.exit(f"no take chosen for lines {missing}")
    ch = [next(t for t in l["prises"] if t["id"] == l["choix"]) for l in data["lignes"]]
    ref = float(np.median([t["lufs"] for t in ch]))
    for t in ch:
        f = pathlib.Path(t["fichier"])
        cache.setdefault(t["fichier"], load(f if f.is_absolute() else d / f))
    x0 = cache[ch[0]["fichier"]]
    env = envelope(x0)   # room tone: the quietest 0.4 s of the first recording that is not digital silence
    s = np.convolve(env, np.ones(40) / 40, "valid")
    s[s < -95] = 0
    k = int(s.argmin()) * 480
    tone = x0[k:k + 40 * 480]
    room = np.concatenate([tone, tone[::-1]])
    fade = int(0.02 * SR)
    ramp = np.linspace(0, 1, fade, dtype=np.float32)
    bed = lambda n: np.resize(room, n).astype(np.float32)
    for t in ch:
        x = cache[t["fichier"]][int(max(0, t["de"] - 0.06) * SR):int((t["a"] + 0.12) * SR)].copy()
        x *= 10 ** (max(-6, min(6, ref - t["lufs"])) / 20)
        x[:fade] *= ramp
        x[-fade:] *= ramp[::-1]
        parts += [bed(int(a.gap * SR)), x]
    y = np.concatenate(parts + [bed(int(a.gap * SR))])
    out = d / "voix.choix.wav"
    ff("-v", "error", "-y", "-f", "f32le", "-ar", SR, "-ac", 1, "-i", "-", "-c:a", "pcm_s24le", out, input=y.tobytes())
    print(f"-> {out} ({len(y) / SR:.1f} s, {len(ch)} takes)")
    redo = [l["n"] for l in data["lignes"] if l["refaire"]]
    if redo:
        print("still marked to record again:", redo)


CUES = r"(?i)\b(je )?(reprend|recommenc|repris|pardon|attend|on refait|again|sorry|start over)\w*"


def cmd_cues(d, a):
    """Restart cues left in a prepared voice: a whole-file transcription merges them into the sentence, windows of 3 s do not."""
    f = d / (a.stdin or "voix.choix.wav")
    x, model, hits = load(f, 16000, "volume=12dB"), open_model(a.model, a.device), 0
    env = envelope(load(f))
    if env[:20].max() > env[20:60].max() + 6:
        print("the first 0.2 s is louder than what follows: a recorder click?")
    for width, step in ((3, 1), (30, 30)):   # short windows find what the long ones merge, and the other way round
        for k in range(0, max(1, len(x) - 8000), step * 16000):
            segs, _ = model.transcribe(x[k:k + width * 16000], language=a.lang, condition_on_previous_text=False)
            for s in segs:
                if re.search(CUES, s.text):
                    hits += 1
                    print(f"around {k / 16000 + s.start:.0f} s « {s.text.strip()} »")
    print(f"{f.name}: {hits} passage(s) with a restart cue" + (" : listen to them" if hits else ""))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("cmd", choices=["split", "page", "apply", "montage", "cues", "report"])
    p.add_argument("dir", type=pathlib.Path)
    p.add_argument("stdin", nargs="?", help="- for apply, a voice file of D for cues")
    p.add_argument("--raw", nargs="+")
    p.add_argument("--lang", default="fr")
    p.add_argument("--model", default="large-v3-turbo")
    p.add_argument("--device", default="auto", choices=["auto", "cpu", "mps"])
    p.add_argument("--gap", type=float, default=0.8)
    a = p.parse_args()
    d = a.dir.resolve()
    if not (d / "narration.md").exists():
        sys.exit(f"{d}: no narration.md")
    {"split": cmd_split, "page": cmd_page, "apply": cmd_apply, "montage": cmd_montage, "cues": cmd_cues, "report": lambda d, a: report(d)}[a.cmd](d, a)


if __name__ == "__main__":
    main()
