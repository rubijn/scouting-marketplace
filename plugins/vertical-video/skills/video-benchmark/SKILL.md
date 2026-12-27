---
name: video-benchmark
description: Benchmark the openings of short videos on public accounts — lists each account's videos with their public counters, samples the most and least seen of the same account under blind codes, cuts a strip of the first three seconds of each, has fresh subagents note observable traits without seeing any counter, then tests each trait inside each account and writes what holds, what does not and the limits. Use when the user wants to know what works on a subject or why some videos of an account do better, has a list of accounts or links to compare ("benchmark these channels", "what do the most seen have that the others lack", "compare les débuts de ces chaînes", "qu'est-ce qui marche sur ce sujet"), or before writing hooks from references/hooks.md. It studies mechanisms, never a gag to copy; it does not review the author's own video (video-review).
argument-hint: "[file of account links | account links] [run folder]"
---

# video-benchmark

Accounts go in; a table of traits comes out, each with its difference, its test and the number
of accounts it was counted on. The method is one comparison, repeated: **inside one account**,
the videos that did well against those that did not. Across accounts, fame, subject and
audience size explain the views; inside one, they are held still.

Three words used below: a **strip** is one row of frames of a video's first three seconds; a
**trait** is a yes-or-no fact a stranger can check on a strip; a reading is **blind** when the
reader has the strips and nothing else.

```bash
B="${CLAUDE_PLUGIN_ROOT}/skills/video-benchmark/scripts/benchmark.py"   # needs yt-dlp and ffmpeg
```

The run folder holds other people's videos: it stays on the machine, outside any repository
and any backup that leaves it. Only the tables and the conclusions are quoted elsewhere.

## 1. Agree on the question and the accounts

- **The question**, in the user's words: what could make an opening hold (a face, a hidden
  cause, text on screen, an action already under way…). It becomes the traits of § 3.
- **The accounts**: links from the user, or the `accounts-{engine}.md` and `links-{engine}.txt`
  of a `/scouting:search-links` run when that plugin is there. Five to ten accounts; small ones
  teach more than famous ones.

```bash
python3 -I "$B" accounts "$RUN" LINK... [--from accounts.txt] [--last 40] [--tab videos]
```

It writes `accounts.md`: followers, median views, best video, how many reach five times the
median. Keep an account when it has ten videos or more of one kind and a real spread between
them. Leave out, and say why: an account whose best videos ride a famous name, one with a
single format change in the period, one whose counters are a few days old. Done when the user
has agreed to the list.

## 2. Sample and fetch

```bash
python3 -I "$B" sample "$RUN" [--most 5 --least 5 | --all --max 40] [--before YYYYMMDD]
python3 -I "$B" fetch "$RUN"
```

`--most 5 --least 5` is the default; `--all` suits an account whose videos share one format.
Videos of the last three days are left out, their counters still move. `sample` writes
`key.json` (code, account, counters); `fetch` writes `strips/V001.jpg…` (frames at 0, 0.5, 1,
1.5, 2 and 3 s) and `measures.json` (motion in the first second, cuts before 3 s, sound level).

## 3. Write the traits before anyone reads

Write `$RUN/instruction.md` from [`references/blind-reading.md`](references/blind-reading.md):
four to eight traits, each tied to a time on the strip and worded so that two strangers give
the same answer. Take them from the user's question first. A trait you thought of while looking
at the most seen strips of one account is tested on the other accounts only: say so in the
report.

## 4. Two blind readings

Dispatch **two fresh subagents**, forty strips each at most per dispatch. Each gets the
`strips/` folder and `instruction.md`, and writes `reading-1.json` or `reading-2.json`. Their
prompt names those two paths and nothing about the project, the accounts or the counters;
`key.json`, `accounts.md` and this conversation stay out of it. Done when both files load and
hold every code.

## 5. Compare

```bash
python3 -I "$B" curves "$RUN"                                         # YouTube only
python3 -I "$B" compare "$RUN" "$RUN/reading-1.json" "$RUN/reading-2.json"
```

`compare` keeps, per trait, the videos on which both readers agree, then takes inside each
account the mean rank of the videos with the trait minus the mean rank of those without, and
averages across the accounts that have two videos or more on each side. `p` is the share of
random reshuffles inside the accounts that do as well. Two measured traits join the readers'
ones, `cut_before_3s` and `moves_before_half_second`. With eight curves or more, the same
table is written for the attention held at 3 s, read from YouTube's "most replayed" graph.

A trait **holds** when it is counted on three accounts or more, with `p` at 0.05 or under and
readers agreeing on nine videos in ten. Anything else is **not shown**, and is reported with
the same care: it spares the next run the same test.

## 6. Report

Give the user `compare.md` in their language, then in plain words: the traits that hold, the
traits not shown, and for each account the two or three strips that illustrate it. Every
report states these limits:

- views are not retention: a video can win by its subject, its ending or luck;
- the "most replayed" graph counts replays too, and exists only for videos seen enough, so the
  real failures are missing from it;
- with several traits tested, one low `p` is expected by chance;
- the counters are those of the day of the run.

What is taken from a benchmark is a mechanism to try, measured afterwards on the author's own
retention curve. A gag, a character or a line of another account is never reused.
