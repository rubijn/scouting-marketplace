"""Storyboard of a vertical video: reading time fixed before the voice, kept after it.

The rules are in the plugin's references/reading-time.md and references/boards.md.

  python3 -I storyboard.py init  <episode-dir>          # merge video/board.json into storyboard.json, compute times
  python3 -I storyboard.py shots <episode-dir>          # one still per screen, final state -> planches/<id>.jpg
  python3 -I storyboard.py html  <episode-dir>          # storyboard.html (offline page the author reviews)
  python3 -I storyboard.py apply <episode-dir> <file|-> # apply the JSON the page copied (« Copier mes corrections »)
  python3 -I storyboard.py calibrate <episode-dir>      # fit the reading constants on the author's chrono measures
  python3 -I storyboard.py validate <episode-dir>       # the author validated it: freeze it (refused under a floor)
  python3 -I storyboard.py check <episode-dir>          # rendered composition vs validated times; exit 1 on a breach
  python3 -I storyboard.py master <episode-dir> <mp4>   # after the review decisions: write master.json

Inputs. The episode's composition script (gen.py) exports video/board.json on every run:
  {"total": s, "screens": [{"id", "tableau"?, "start", "dur", "lines": [i…], "head": [l1, l2],
     "elements": [{"id", "label", "text", "relations", "appear", "default"}],   # appear = absolute time it is fully in
     "captions": [{"s", "n", "text"}]}]}                                           # caption groups of the screen
and timing lines (draft or voice) give the voice span of each screen.

The rule (owned here, every other skill points to it):
  reading time of an element  = characters / cps + relations × relation
  elements are read in the order they come in, starting after the entrance + one orientation (repère):
      r = entrance + repère ; for each mandatory element by appear: r = max(r, appear_rel) + reading
  floor of a screen           = max(r, every caption group's floor: s_rel + 0.5 + 0.3 × words)
  voice of a screen           = lead + voice span + gap      (the voice is never sped up)
  duration of a screen        = max(voice, entrance + validated viewing time, floor)
  The hook screen (first) has no reading floor: < 2 s, 1 to 3 words to read.
Only the spoken text (captions) and the central visual count; the headline and the channel layer do not.

Boards (thresholds are starting values: they warn, they never fail). A screen may carry a
`tableau` (board id, from gen.py's board.json). Consecutive screens of one board share their reading: r runs on
from screen to screen (each element still read in its order of arrival, its appear shifted by where its screen
starts in the board) and only the board's LAST screen must reach r; the other screens keep their caption floor.
This assumes a mandatory element stays on the board until the board ends (the board rule: add, never replace).
A screen without `tableau` is a board of its own: the floor is then exactly the per-screen floor above, so a
storyboard without boards computes, validates and checks with the per-screen rule.
Alerts (warnings, never a failure of init or check), thresholds in storyboard.json → `seuils` (defaults SEUILS):
more boards than tableaux_max; more than mots_max readable words in a screen's element texts (the labels; the
headline is counted apart, captions never; the OCR count of video-review is the measure); a hold beyond its
scripted breath over tenue_max_s inside a board (a hold at a board change is allowed); holds beyond the breaths
over tenue_part_max of the total. A hold = silence after a screen's
last word; its scripted breath = `respiration` of that line in prompteur.json, else `seuils.respirations` by the
line's final mark (defaults: 1.0 s after « ? », 0.6 s after « . », 0.35 s at « , » and « : »).
"""
import datetime
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

LEAD, GAP, TAIL = 0.12, 0.35, 0.6   # first word 0.12 s after the cut (gen.py START = word - 0.12); breath after a screen; loop tail
CONST = {"repere": 0.5, "cps": 15.0, "relation": 0.8, "entree": 0.7,
         "source": "valeurs de départ, à calibrer au chrono (cps sous les 17 car./s du guide de sous-titrage Netflix)"}
ALERT_TOTAL = 120.0  # a total over this asks for an explicit validation (storyboard.json → alerte_total_s)
# Board thresholds (starting values, they only warn). Not part of the validation hash.
SEUILS = {"tableaux_max": 4, "mots_max": 8, "tenue_max_s": 1.0, "tenue_part_max": 0.10,
          "respirations": {"?": 1.0, ".": 0.6, ":": 0.35, ",": 0.35},
          "source": "seuils de départ (references/boards.md) ; respirations : 1 s après une question, "
                    "0,6 s entre phrases, 0,35 s aux virgules ; une respiration plus longue (phrase-clé) "
                    "se note `respiration` dans prompteur.json"}
# HyperFrames, always pinned and without telemetry. HYPERFRAMES_LAUNCHER = path of a launcher script that takes
# `--cli-version V <command>` (the hyperframes skill ships scripts/plugin-cli.mjs); else the project's copy of
# that skill; else `npx hyperframes@V`. HYPERFRAMES_VERSION overrides the pinned version.
HF_VERSION = os.environ.get("HYPERFRAMES_VERSION", "0.9.102")


def hyperframes_cmd(*args):
    launcher = os.environ.get("HYPERFRAMES_LAUNCHER")
    local = pathlib.Path.cwd() / ".claude/skills/hyperframes/scripts/plugin-cli.mjs"
    if launcher or local.exists():
        return ["node", launcher or str(local), "--cli-version", HF_VERSION, *args]
    return ["npx", "--yes", f"hyperframes@{HF_VERSION}", *args]


def load(p, default=None):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


def save(p, data):
    p.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def reading(el, c):
    return len(el["text"]) / c["cps"] + el["relations"] * c["relation"]


def floor_of(sc, c, first):
    """Reading floor of a screen, relative to its start (the hook screen has none)."""
    if first:
        return 0.0, []
    mandatory = sorted((e for e in sc["elements"] if e["obligatoire"]), key=lambda e: e["apparait"])
    r, order = (c["entree"] + c["repere"] if mandatory else 0.0), []
    for el in mandatory:
        r = max(r, el["apparait"]) + reading(el, c)
        order.append((el["id"], round(r, 2)))
    caps = max([g["s"] + 0.5 + 0.3 * g["n"] for g in sc.get("captions", [])] or [0.0])
    return round(max(r, caps), 2), order


def seuils_of(sb):
    """Board thresholds: storyboard.json → seuils over the defaults (a missing key keeps its default)."""
    s = {**SEUILS, **(sb.get("seuils") or {})}
    s["respirations"] = {**SEUILS["respirations"], **((sb.get("seuils") or {}).get("respirations") or {})}
    return s


def board_key(sc, k):
    """Board of a screen: its `tableau`, else a board of its own (storyboards without boards)."""
    return sc.get("tableau") or f"#{k}"


def floor_key(sc, k):
    """Board for the reading floor: the hook (no floor) always stands alone."""
    return "#0" if k == 0 else board_key(sc, k)


def last_flags(ecrans, key):
    """For each screen: is it the last one of its board?"""
    return [k == len(ecrans) - 1 or key(ecrans[k + 1], k + 1) != key(sc, k) for k, sc in enumerate(ecrans)]


def floor_step(st, sc, c, k, last, off):
    """Reading floor of screen k relative to its start, the reading carried in `st` along a board.

    st = {} at the first screen, then passed along; off = start of this screen within its board. Elements are read
    in their order of arrival (apparait + off); only the last screen of a board must reach the carried r. With one
    screen per board this is floor_of() exactly."""
    if k == 0:
        st.clear()
        return 0.0
    key = floor_key(sc, k)
    if st.get("key") != key:
        st.update(key=key, r=None)
    for el in sorted((e for e in sc["elements"] if e["obligatoire"]), key=lambda e: e["apparait"]):
        r = c["entree"] + c["repere"] if st["r"] is None else st["r"]
        st["r"] = max(r, off + el["apparait"]) + reading(el, c)
    caps = max([g["s"] + 0.5 + 0.3 * g["n"] for g in sc.get("captions", [])] or [0.0])
    carried = st["r"] - off if last and st["r"] is not None else 0.0
    return round(max(carried, caps), 2)


def words(text):
    """Readable words of an on-screen text: « 2,1 » is one, « → » none."""
    return len([w for w in text.replace("’", "'").split() if any(ch.isalnum() for ch in w)])


def compute(sb):
    c, total, s = sb["constantes"], 0.0, seuils_of(sb)
    ecr = sb["ecrans"]
    last = last_flags(ecr, floor_key)
    st, off = {}, 0.0
    for k, sc in enumerate(ecr):
        for el in sc["elements"]:
            el["lecture_s"] = round(reading(el, c), 2)
        if k == 0 or floor_key(sc, k) != floor_key(ecr[k - 1], k - 1):
            off = 0.0
        sc["plancher_s"] = floor_step(st, sc, c, k, last[k], off)
        voice = sc["voix_s"]
        floor_view = max(0.0, sc["plancher_s"] - c["entree"])
        sc["visionnage_propose"] = round(max(floor_view, voice - c["entree"]), 2)
        view = sc["visionnage_valide"] if sc.get("visionnage_valide") is not None else sc["visionnage_propose"]
        sc["duree_s"] = round(max(voice, c["entree"] + view, sc["plancher_s"]), 2)
        sc["sous_plancher"] = k > 0 and c["entree"] + view < sc["plancher_s"] - 0.01
        # board measures (not hashed, never a failure): words outside captions, hold after the last word
        sc["mots"] = sum(words(e["text"]) for e in sc["elements"])     # labels of the screen (estimate; OCR in video-review)
        sc["mots_titre"] = words(" ".join(sc.get("titre") or []))
        breath = sc.get("respiration_s", TAIL if k == len(ecr) - 1 else GAP)
        sc["tenue_s"] = round(sc["duree_s"] - voice + breath, 2)              # silence after the screen's last word
        sc["tenue_hors_respiration_s"] = round(max(0.0, sc["duree_s"] - voice), 2)
        off += sc["duree_s"]
        total += sc["duree_s"]
    sb["total_s"] = round(total, 2)
    sb["alerte_duree"] = total > sb.get("alerte_total_s", ALERT_TOTAL)
    sb["tableaux"] = len(dict.fromkeys(board_key(sc, k) for k, sc in enumerate(ecr)))
    sb["tenue_totale_s"] = round(sum(sc["tenue_s"] for sc in ecr), 2)
    sb["tenue_hors_respiration_s"] = round(sum(sc["tenue_hors_respiration_s"] for sc in ecr), 2)
    sb["alertes"] = alerts(sb, s)
    return sb


def alerts(sb, s):
    """Board warnings (starting thresholds: they inform the author's validation, they never block)."""
    ecr, total, al = sb["ecrans"], sb["total_s"], []
    blast = last_flags(ecr, board_key)
    if sb["tableaux"] > s["tableaux_max"]:
        al.append(f'{sb["tableaux"]} tableaux, au-delà de {s["tableaux_max"]} (boards.md § 1)')
    for k, sc in enumerate(ecr):
        if sc["mots"] > s["mots_max"]:
            al.append(f'{sc["id"]} : {sc["mots"]} mots dans ses éléments (hors titre de {sc["mots_titre"]} mots et '
                      f'sous-titres), au-delà de {s["mots_max"]} (§ 2)')
        if not blast[k] and sc["tenue_hors_respiration_s"] > s["tenue_max_s"]:
            al.append(f'{sc["id"]} : tenue de {sc["tenue_hors_respiration_s"]} s au-delà de sa respiration, dans un tableau '
                      f'(> {s["tenue_max_s"]} s, § 4) : révéler au fil de la voix, ou garder l\'élément sur l\'écran suivant')
    if total and sb["tenue_hors_respiration_s"] / total > s["tenue_part_max"]:
        al.append(f'tenue hors respirations {sb["tenue_hors_respiration_s"]} s = '
                  f'{100 * sb["tenue_hors_respiration_s"] / total:.0f} % du total, au-delà de {100 * s["tenue_part_max"]:.0f} % (§ 4)')
    return al


def breaths(d, texts, sb=None):
    """Scripted breath after each narration line, in seconds, or None: `respiration` of the line in prompteur.json,
    else (only for a storyboard that has `seuils`) seuils.respirations by the line's final mark. A storyboard
    without `seuils` has neither: its layout does not change."""
    pj = d / "prompteur.json"
    explicit = {}
    if pj.exists():
        explicit = {l["text"]: l["respiration"] for l in load(pj).get("lines", []) if l.get("respiration") is not None}
    rules = seuils_of(sb)["respirations"] if sb and sb.get("seuils") else {}
    out = []
    for t in texts:
        mark = t.rstrip(" »”").strip()[-1:] if t.strip() else ""
        out.append(float(explicit[t]) if t in explicit else rules.get(mark))
    return out


def screens_hash(sb):
    keep = [{k: sc[k] for k in ("id", "dit", "visionnage_valide")} |
            {"elements": [{k: e[k] for k in ("id", "text", "obligatoire")} for e in sc["elements"]]} for sc in sb["ecrans"]]
    return hashlib.sha256(json.dumps([keep, sb["constantes"]], sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def sha_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


# ---------------------------------------------------------------- init
def cmd_init(d):
    board = load(d / "video" / "board.json")
    if not board:
        sys.exit("no video/board.json: run the episode's gen.py first (it exports the screens and their elements)")
    timing = load(d / "timing.final.json") or load(d / "timing.draft.json") or load(d / "timing.json")
    lines = timing["lines"]
    old = load(d / "storyboard.json", {})
    prev = {sc["id"]: sc for sc in old.get("ecrans", [])}
    # a new storyboard gets the board thresholds; an existing one without them keeps none, so its times do not move
    seuils = old.get("seuils", None if old else {k: v for k, v in SEUILS.items()})
    resp = breaths(d, [l["text"] for l in lines], {"seuils": seuils})
    out = []
    for k, sc in enumerate(board["screens"]):
        p = prev.get(sc["id"], {})
        pel = {e["id"]: e for e in p.get("elements", [])}
        a, b = sc["lines"][0], sc["lines"][-1]
        # breath after the screen's last word: the loop tail at the end, else the gap or the scripted breath
        breath = TAIL if k == len(board["screens"]) - 1 else max(GAP, resp[b] or 0.0)
        span = lines[b]["words"][-1][2] - lines[a]["words"][0][1]
        els = [{"id": e["id"], "label": e["label"], "text": e["text"], "relations": e["relations"],
                "apparait": round(e["appear"] - sc["start"], 2),
                "obligatoire": (pel[e["id"]]["obligatoire"] if pel.get(e["id"], {}).get("choix_proprietaire")
                                else e.get("default", True)),
                "choix_proprietaire": pel.get(e["id"], {}).get("choix_proprietaire", False)} for e in sc["elements"]]
        row = {"id": sc["id"]} | ({"tableau": sc["tableau"]} if sc.get("tableau") else {})
        out.append(row | {"titre": sc["head"], "lignes": sc["lines"],
                    "dit": " ".join(lines[i]["text"] for i in sc["lines"]),
                    "voix_s": round(LEAD + span + breath, 2), "respiration_s": breath,
                    "captions": [{"s": round(g["s"] - sc["start"], 2), "n": g["n"]} for g in sc.get("captions", [])],
                    "elements": els,
                    "visionnage_valide": p.get("visionnage_valide"), "note": p.get("note", "")})
    sb = {"episode": d.name, "constantes": old.get("constantes", dict(CONST)),
          "alerte_total_s": old.get("alerte_total_s", ALERT_TOTAL)} | ({"seuils": seuils} if seuils else {}) | {
          "chrono": old.get("chrono", {}), "ecrans": out, "validation": old.get("validation")}
    compute(sb)
    if sb["validation"] and not validated(sb):   # new timings only move `apparait`: the validation holds unless content changed
        print("note: the content changed since the validation: the author must validate again")
        sb["validation"] = None
    save(d / "storyboard.json", sb)
    report(sb)


# ---------------------------------------------------------------- layout (used by prompteur: draft_timing.py, fit_voice.py)
def layout(lines, sb, pre=0.08, post=0.25):
    """Place the lines of each screen at its start; the extra time of a screen is a hold (silence) at its end.

    lines: [{"text", "words": [[w, s, e], …]}] in natural time (estimated, or the cut recording).
    Returns (new_lines, total, segments) where segments = [(src_start, src_end, dst_start)] to rebuild the voice.
    A screen lasts max(voice, entrance + validated viewing time (else proposed), reading floor); the voice is
    never stretched or sped up.
    """
    c, t, new, segs = sb["constantes"], 0.0, [None] * len(lines), []
    for k, sc in enumerate(sb["ecrans"]):
        a, b = sc["lignes"][0], sc["lignes"][-1]
        first, last = lines[a]["words"][0][1], lines[b]["words"][-1][2]
        tail = sc.get("respiration_s", TAIL if k == len(sb["ecrans"]) - 1 else GAP)   # scripted breath, else the default gap
        view = sc["visionnage_valide"] if sc.get("visionnage_valide") is not None else sc["visionnage_propose"]
        dur = max(LEAD + last - first + tail, c["entree"] + view if k else 0, sc["plancher_s"])
        shift = t + LEAD - first
        for i in range(a, b + 1):
            new[i] = {"text": lines[i]["text"],
                      "words": [[w, round(s + shift, 3), round(e + shift, 3)] for w, s, e in lines[i]["words"]]}
        segs.append((max(0.0, first - pre), last + post, max(0.0, first - pre + shift)))
        t += dur
    if any(x is None for x in new):
        sys.exit("a narration line belongs to no screen: rerun gen.py, then storyboard.py init")
    return new, round(t, 3), segs


def report(sb):
    print("écran | tableau | voix | plancher | visionnage proposé | validé | durée | tenue (resp.) | mots | obligatoires")
    for k, sc in enumerate(sb["ecrans"]):
        ob = ", ".join(e["id"] for e in sc["elements"] if e["obligatoire"])
        flag = "  ⚠ sous le plancher" if sc["sous_plancher"] else ""
        print(f'{sc["id"]} | {sc.get("tableau", "—")} | {sc["voix_s"]} | {sc["plancher_s"]} | {sc["visionnage_propose"]} | '
              f'{sc["visionnage_valide"]} | {sc["duree_s"]} | {sc["tenue_s"]} '
              f'({sc.get("respiration_s", TAIL if k == len(sb["ecrans"]) - 1 else GAP)}) | {sc["mots"]} | {ob}{flag}')
    print(f'total {sb["total_s"]} s' + ("  ⚠ au-delà de l'alerte : validation explicite" if sb["alerte_duree"] else ""))
    longest = max(sb["ecrans"], key=lambda sc: sc["tenue_hors_respiration_s"])
    print(f'{sb["tableaux"]} tableau(x) · tenue {sb["tenue_totale_s"]} s, dont {sb["tenue_hors_respiration_s"]} s au-delà '
          f'des respirations · plus longue au-delà : {longest["tenue_hors_respiration_s"]} s ({longest["id"]})')
    for a in sb["alertes"]:
        print("⚠ " + a)
    if sb["alertes"]:
        print("(alertes des tableaux, seuils de départ : à présenter à l'auteur, elles ne bloquent rien)")


def holds_of(lines, total, sb):
    """Holds of a laid timing (timing.final.json or timing.draft.json): per screen, the silence after its last
    word, its scripted breath, what is beyond, and whether the next screen opens another board."""
    ecr, out = sb["ecrans"], []
    starts = [lines[sc["lignes"][0]]["words"][0][1] - LEAD for sc in ecr]
    blast = last_flags(ecr, board_key)
    for k, sc in enumerate(ecr):
        end = starts[k + 1] if k + 1 < len(ecr) else total
        silence = end - lines[sc["lignes"][-1]]["words"][-1][2]
        breath = sc.get("respiration_s", TAIL if k == len(ecr) - 1 else GAP)
        out.append({"id": sc["id"], "tenue": round(silence, 2), "respiration": breath,
                    "au_dela": round(max(0.0, silence - breath), 2), "changement": blast[k]})
    return out


# ---------------------------------------------------------------- shots
def cmd_shots(d):
    board = load(d / "video" / "board.json")
    # just before each cut; the last screen just before the loop frame (gen.py shows the first image in the last
    # 0.25 s), or its still is the hook
    times = [round(sc["start"] + sc["dur"] - 0.06, 3) for sc in board["screens"]]
    times[-1] = round(min(times[-1], board["total"] - 0.3), 3)
    tmp = d / "video" / ".hyperframes" / "planches"
    shutil.rmtree(tmp, ignore_errors=True)
    subprocess.run(hyperframes_cmd("snapshot", str(d / "video"), "--at", ",".join(map(str, times)),
                                   "--no-end", "--keep", "--output", str(tmp)),
                   check=True, env={**os.environ, "HYPERFRAMES_NO_TELEMETRY": "1"})
    pngs = sorted(tmp.glob("at-*.png"), key=lambda p: float(p.stem[3:-1]))
    if len(pngs) != len(times):
        sys.exit(f"expected {len(times)} stills, got {len(pngs)} in {tmp}")
    (d / "planches").mkdir(exist_ok=True)
    for sc, png in zip(board["screens"], pngs):
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(png), "-vf", "scale=540:-1", "-q:v", "4",
                        str(d / "planches" / f'{sc["id"]}.jpg')], check=True)
    print(f"{len(pngs)} planches -> {d / 'planches'}")


# ---------------------------------------------------------------- html
def cmd_html(d):
    sb = load(d / "storyboard.json")
    page = (pathlib.Path(__file__).parent / "storyboard.template.html").read_text(encoding="utf-8")
    data = json.dumps(sb, ensure_ascii=False).replace("</", "<\\/")
    # the teleprompter of the episode (skill prompteur), one click away once the storyboard is read
    link = ('<a class="btn" id="prompteurLink" href="prompteur.html" target="_blank" rel="noopener" '
            'title="Le prompteur de l\'épisode, pour enregistrer la voix">Prompteur ↗</a>'
            if (d / "prompteur.html").is_file() else "")
    (d / "storyboard.html").write_text(page.replace("__DATA__", data).replace("__TITLE__", sb["episode"])
                                       .replace("__PROMPTEUR__", link), encoding="utf-8")
    print(f"-> {d / 'storyboard.html'}")


# ---------------------------------------------------------------- apply / calibrate / validate
def cmd_apply(d, src):
    sb = load(d / "storyboard.json")
    fix = json.loads(sys.stdin.read() if src == "-" else pathlib.Path(src).read_text(encoding="utf-8"))
    by = {sc["id"]: sc for sc in sb["ecrans"]}
    for sid, f in fix.get("ecrans", {}).items():
        sc = by[sid]
        if "visionnage" in f:
            sc["visionnage_valide"] = None if f["visionnage"] is None else round(float(f["visionnage"]), 2)
        if "note" in f:
            sc["note"] = f["note"]
        for eid, ob in f.get("elements", {}).items():
            el = next(e for e in sc["elements"] if e["id"] == eid)
            el["obligatoire"], el["choix_proprietaire"] = bool(ob), True   # kept by init; Claude's proposals are not
    sb["chrono"].update(fix.get("chrono", {}))
    sb["validation"] = None
    save(d / "storyboard.json", compute(sb))
    report(sb)


def cmd_calibrate(d):
    """Least squares on t = repère + chars/cps + relations × relation, over the screens the author timed (a still, all at once)."""
    sb = load(d / "storyboard.json")
    rows = []
    for sc in sb["ecrans"]:
        if sc["id"] in sb["chrono"]:
            ob = [e for e in sc["elements"] if e["obligatoire"]]
            rows.append((1.0, sum(len(e["text"]) for e in ob), sum(e["relations"] for e in ob), float(sb["chrono"][sc["id"]])))
    if len(rows) < 5:
        sys.exit(f"{len(rows)} chrono measures: at least 5 needed (mode chrono of storyboard.html)")
    A = [[sum(r[i] * r[j] for r in rows) for j in range(3)] for i in range(3)]
    y = [sum(r[i] * r[3] for r in rows) for i in range(3)]

    def det(m):
        return (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
                + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))
    D = det(A)
    if abs(D) < 1e-9:
        sys.exit("measures too alike to separate the three constants: time screens with more and fewer relations")
    sol = []
    for k in range(3):
        m = [row[:] for row in A]
        for i in range(3):
            m[i][k] = y[i]
        sol.append(det(m) / D)
    rep, per_char, rel = sol
    if per_char <= 0 or rep < 0 or rel < 0:
        sys.exit(f"fit out of range (repère {rep:.2f}, s/car {per_char:.3f}, relation {rel:.2f}): more measures needed")
    c = sb["constantes"]
    c.update({"repere": round(rep, 2), "cps": round(1 / per_char, 1), "relation": round(rel, 2),
              "source": f"chrono de l'auteur, {len(rows)} planches, {datetime.date.today()}"})
    sb["validation"] = None
    save(d / "storyboard.json", compute(sb))
    print(json.dumps(c, ensure_ascii=False))


def cmd_validate(d):
    sb = compute(load(d / "storyboard.json"))
    bad = [sc["id"] for sc in sb["ecrans"] if sc["sous_plancher"]]
    if bad:
        sys.exit(f"refused: viewing time under the reading floor on {', '.join(bad)}")
    for sc in sb["ecrans"]:
        if sc["visionnage_valide"] is None:
            sc["visionnage_valide"] = sc["visionnage_propose"]
    sb = compute(sb)
    sb["validation"] = {"date": datetime.datetime.now().isoformat(timespec="minutes"), "par": "auteur",
                        "total_s": sb["total_s"], "sha256": screens_hash(sb)}
    save(d / "storyboard.json", sb)
    print(f'validated: {len(sb["ecrans"])} screens, total {sb["total_s"]} s')


def validated(sb):
    v = sb.get("validation")
    return bool(v) and v["sha256"] == screens_hash(sb)


# ---------------------------------------------------------------- check / master
def cmd_check(d):
    """The composition as built now (video/board.json) against the validated storyboard."""
    sb, board = load(d / "storyboard.json"), load(d / "video" / "board.json")
    errs = [] if validated(sb) else ["storyboard not validated (or changed since its validation)"]
    c, by = sb["constantes"], {sc["id"]: sc for sc in sb["ecrans"]}
    # boards come from the validated storyboard (`tableau`); without it, one board per screen = the floor as before
    keyed = [{"tableau": (by.get(sc["id"]) or {}).get("tableau")} for sc in board["screens"]]
    last, st, bstart = last_flags(keyed, floor_key), {}, 0.0
    for k, sc in enumerate(board["screens"]):
        ref = by.get(sc["id"])
        if k == 0 or floor_key(keyed[k], k) != floor_key(keyed[k - 1], k - 1):
            bstart = sc["start"]
        if not ref:
            errs.append(f'{sc["id"]}: not in the storyboard')
            continue
        now = {"elements": [{"id": e["id"], "text": e["text"], "relations": e["relations"],
                             "apparait": e["appear"] - sc["start"],
                             "obligatoire": next((r["obligatoire"] for r in ref["elements"] if r["id"] == e["id"]), True)}
                            for e in sc["elements"]],
               "captions": [{"s": g["s"] - sc["start"], "n": g["n"]} for g in sc.get("captions", [])]}
        fl = floor_step(st, now, c, k, last[k], sc["start"] - bstart)
        need = max(fl, c["entree"] + (ref["visionnage_valide"] or 0) if k else 0)
        if sc["dur"] + 0.02 < need:
            errs.append(f'{sc["id"]}: lasts {sc["dur"]:.2f} s, needs {need:.2f} s (floor {fl:.2f}, validated viewing '
                        f'{ref["visionnage_valide"]})')
    print("\n".join(errs) or f"ok: {len(board['screens'])} screens keep their reading time")
    if any(sc.get("tableau") for sc in sb["ecrans"]):
        for w in board_warnings(d, sb):
            print("avertissement (tableaux, seuil de départ) : " + w)
    return not errs


def board_warnings(d, sb):
    """Board warnings on the laid timing: holds beyond their breath inside a board, share of the holds, words.
    Printed by check for a storyboard with boards; they never change its exit code (thresholds under revision)."""
    s, sb = seuils_of(sb), compute(json.loads(json.dumps(sb)))
    timing = load(d / "timing.final.json") or load(d / "timing.draft.json")
    out = [a for a in sb["alertes"] if "mots dans ses éléments" in a or "tableaux," in a]
    if timing:
        hs = holds_of(timing["lines"], timing["total"], sb)
        out += [f'{h["id"]} : tenue {h["tenue"]} s, {h["au_dela"]} s au-delà de sa respiration ({h["respiration"]} s), '
                f'sans changement de tableau (> {s["tenue_max_s"]} s)'
                for h in hs if not h["changement"] and h["au_dela"] > s["tenue_max_s"]]
        beyond = sum(h["au_dela"] for h in hs)
        if timing["total"] and beyond / timing["total"] > s["tenue_part_max"]:
            out.append(f'tenue au-delà des respirations {beyond:.2f} s = {100 * beyond / timing["total"]:.0f} % de {timing["total"]} s '
                       f'(> {100 * s["tenue_part_max"]:.0f} %)')
    return out


def cmd_master(d, mp4):
    mp4 = pathlib.Path(mp4).resolve()
    if not re.search(r"\.[a-z]{2}\.mp4$", mp4.name):
        sys.exit("the master is the *.<lang>.mp4 file (e.g. *.fr.mp4): a draft never has that name")
    if not cmd_check(d):
        sys.exit("refused: fix the breaches above first")
    review = d / "review.md"
    text = review.read_text(encoding="utf-8") if review.exists() else ""
    if not re.search(r"Décision (de l'auteur|du propriétaire)|Author's decision", text):
        sys.exit("refused: review.md has no « Propositions à trancher » table (skill video-review)")
    rows = [r.strip().strip("|").split("|") for r in text.splitlines() if r.startswith("| P")]
    open_ = [r[0].strip() for r in rows if not r[-1].strip()]
    if not rows or open_:
        sys.exit(f"refused: proposals without the author's decision: {', '.join(open_) or 'none listed'}")
    m = {"episode": d.name, "date": datetime.datetime.now().isoformat(timespec="minutes"),
         "storyboard_sha256": load(d / "storyboard.json")["validation"]["sha256"],
         "voix_sha256": sha_file(d / "voix.final.wav") if (d / "voix.final.wav").exists() else None,
         "review_sha256": sha_file(review), "mp4": mp4.name, "mp4_sha256": sha_file(mp4)}
    save(d / "master.json", m)
    print(f"master.json: {mp4.name} {m['mp4_sha256'][:12]}…")


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    cmd, d = sys.argv[1], pathlib.Path(sys.argv[2]).resolve()
    if cmd == "init":
        cmd_init(d)
    elif cmd == "shots":
        cmd_shots(d)
    elif cmd == "html":
        cmd_html(d)
    elif cmd == "apply":
        cmd_apply(d, sys.argv[3] if len(sys.argv) > 3 else "-")
    elif cmd == "calibrate":
        cmd_calibrate(d)
    elif cmd == "validate":
        cmd_validate(d)
    elif cmd == "check":
        sys.exit(0 if cmd_check(d) else 1)
    elif cmd == "master":
        cmd_master(d, sys.argv[3])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
