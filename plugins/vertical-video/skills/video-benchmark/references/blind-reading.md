# The blind reading

What a reader is given, how a trait is worded, and what the reader writes. A reading is worth
something only if the reader cannot guess which videos did well.

## A trait that two strangers answer alike

| Rule | Poor | Better |
| --- | --- | --- |
| A fact on the picture, not a judgement | "the opening is intriguing" | "something that causes the action is out of frame or behind an object, and the picture points at it" |
| Tied to a time on the strip | "there is a face" | "at 0 s, a face with readable eyes whose head is at least a fifth of the picture's width" |
| The edge cases decided in advance | "a character wants something" | "at 1 s at the latest, one can say what a character is trying to get; a mood alone is 0; an object with a face is a character" |
| One fact per trait | "fast and funny start" | "at 0 s a gesture is already under way; characters standing or waiting are 0" |

Four to eight traits. More than that and one of them passes the test by chance.

## `instruction.md`

```markdown
# Describe the openings of short videos

Do not judge quality and do not guess success. Each file of the folder is one video: its file
name is its code (V001…), and the picture shows six frames, at 0 s, 0.5 s, 1 s, 1.5 s, 2 s and
3 s. Answer from what is visible only. 1 = yes, 0 = no.

- `face_at_0s`: …
- `action_under_way_at_0s`: …
- `note`: twelve words at most on what the strip shows.

Same criteria from the first strip to the last. Write one JSON object to {path}:
{"V001": {"face_at_0s": 1, "action_under_way_at_0s": 0, "note": "…"}, …} with every code of the folder.
```

Trait names are lower-case words joined by `_`; `compare` reads every key but `note`.

## The prompt of a reader

Two sentences are enough: read `instruction.md` at this path and apply it to every picture of
this folder; write the answer to that path. Nothing about the project, the question, the
accounts, the platform's counters or the other reader. Give each reader the same folder; they
never see each other's file.

## After the readings

- A trait on which the readers agree on fewer than nine videos in ten is badly worded: rewrite
  it and read again, rather than keeping the half they agree on.
- A second round with new traits is a new set of tests: count it when weighing a low `p`.
- Keep the instruction, the readings and the table in the run folder, the failed traits included.
