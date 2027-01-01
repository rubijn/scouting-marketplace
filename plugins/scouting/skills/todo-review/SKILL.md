---
name: todo-review
description: Review the open todo notes of an Obsidian vault as a whole — group the ones that ask the same question into one group todo with its candidates, a common test and a stopping rule, spot duplicates, propose a priority and the todos to close, show everything in one numbered table, and write only what the user accepts. Can be undone. Use when the user wants to sort, group, clean up, merge or reprioritise their todos — "review my todos", "group the todos that are about the same thing", "my todo list is too long", "regroupe mes todos", "fais le tri dans mes todos", "repriorise ma liste" — or to undo such a review. Not for doing a todo, nor for saving a new one (daily-scouting does that).
argument-hint: "[subject] [--dry-run] | undo [date]"
---

# todo-review

A todo list filled by scouting repeats itself: five tools that do the same job give five todos,
when the user needs one answer. This skill turns "try them all" into "pick one", then sorts
what is left.

Three words used below. A **group** is a todo note tagged `todo/group` that asks one question.
A **member** is a todo that belongs to a group: it keeps its file, its text and its status, and
points to the group with `group: "[[…]]"`, which hides it from the *Open* view. A **candidate** is
one possible answer listed in the group; it may have a todo of its own or only a note.

```bash
S="${CLAUDE_PLUGIN_ROOT}/skills/todo-review/scripts/todo_review.py"
VAULT=$("${CLAUDE_PLUGIN_ROOT}/scripts/resolve-vault.sh")   # exit 2: ask the user, never guess
RUN="$HOME/.local/state/ai/scouting/scouting/todo-review/$(date +%F-%H%M)"
```

**Nothing is written in the vault before § 6.** With a subject, treat only the todos about it.
With `--dry-run`, stop after § 5.

## 1. Check the vault

`references/vault-layout.md` describes todo notes. Look at `_bases/Todo.base` and
`_templates/todo template.md`: when they do not know `group`, members would stay visible. Show the
user the lines to take from `vault-starter/`, and change those two files only if they agree.
The views may carry other names in the vault; what counts is the filter `if(group, false, true)`.

## 2. Read the list

```bash
python3 -I "$S" inventory --vault "$VAULT" --run "$RUN"
```

Read the whole of `$RUN/inventory.md`, in several parts when it is long. It holds one summary per
open todo, the groups already open, the members left behind by a closed group, and what the user
refused in an earlier review: do not propose that again unless they ask. Between two reviews,
`daily-scouting` adds new todos to the open groups with `attach`: check those members as well, and
propose to take out one that answers another question.

## 3. Find what goes together

Tell three likenesses apart:

| Likeness | Sign | What to propose |
| --- | --- | --- |
| **Duplicate** | the same task written twice | keep the more detailed one, close the other |
| **Same question** | several candidates, one answer needed | a group |
| **Same gesture** | same verb, different results (ten articles to write) | nothing: a view lists them |

The test for a group: *would one good answer make the other todos pointless?* If not, it is not a
group. A shared tag or a shared tool is not enough.

A summary is enough to suspect a likeness, never to conclude. For each one:

1. **Open every note concerned**, and the scouting note its `source` names. Drop the candidates
   that answer another question, and say which ones you dropped.
2. **Look for candidates without a todo**: search the summaries and abstracts of
   `knowledge/ai/skills/`, `knowledge/software/` and `scouting/*/repos/` in the canonical locale,
   or the vault's own index when its `AGENTS.md` names one. They go in the table of the group; do
   not create todos for them.
3. **Look for an answer already there**: a closed todo, a lab, a verdict. A tested candidate is
   listed with its verdict and is not a member.

Limits: six todos per group, else split the question. Never mix the user's own work
(`SCOUTING_DOMAIN_TAGS`) with personal todos in one group. A new todo that fits an open group
joins that group.

**Work under way** (`status: doing`, or `lab` filled) stays visible. When that work answers the
question of the group, the group takes its `lab` and `status: doing`, and the todo becomes a
member. Otherwise the group only names it.

## 4. Sort the rest

| Proposal | When |
| --- | --- |
| `high` | a deadline within 90 days, the user's own work, or a project blocked by it. **Ten at most** in the *Open* view, or the word means nothing |
| `medium` | useful to a project that exists, no deadline |
| `low` | curiosity, no project behind it |
| close, `dropped` | out of date (the week or the news is past), or impossible here with no date in sight |
| close, `done` | a note, a lab or another todo already holds the answer: name it |

Open a note before proposing to close it. Check that the answer covers what the todo asks: the
same model, the same tool, the same version. When it covers only a part, say so in the reason.

Propose a priority only when it changes. **`rating` belongs to the user**: never propose a value
in the plan; the script refuses to touch it.

## 5. Show, then wait

First check the plan (§ 6, `check`), so the user never accepts something that cannot be applied.
Then one message, in the user's language:

1. A sentence with the effect: how many lines the *Open* view has now, and would have.
2. **One numbered table** of the groups, duplicates and closures: number, proposal, todos
   concerned, reason in one sentence.
3. The priority changes, in a second table that continues the numbers.
4. The likenesses you examined and dropped, in one or two lines.

More than 25 lines: show the groups and duplicates first, and the rest once they are settled.

End with one question: which numbers to apply. "All", "all but 3 and 7" and a correction are all
answers. Silence, or an answer about something else, is not a yes. Move what the user refuses to
`refused`, with their reason, and check the plan again.

## 6. Plan and apply

Write one draft per group in `$RUN`, then `$RUN/plan.json`:

```json
{
  "groups": [{"name": "Cast iron pans - group", "draft": "pans.md",
              "members": ["Pan A - test", "Pan B - install and test"]}],
  "duplicates": [{"name": "Pan A - try", "keep": "Pan A - test",
                  "reason": "Same task as [[Pan A - test]], closed",
                  "keep_reason": "Takes over [[Pan A - try]], closed as a duplicate"}],
  "close": [{"name": "Trade show - weekly summary", "status": "dropped", "reason": "That week is past"}],
  "priorities": [{"name": "Certificate - renew", "to": "high", "reason": "Expires in May"}],
  "refused": [{"kind": "group", "names": ["Pan C - test", "Pot - test"], "reason": "Two different needs"}]
}
```

`reason` and `keep_reason` go to the Log of the note, so write them in the language of the note.
To add members to an open group, give its name and a draft that holds the whole updated note.

```bash
python3 -I "$S" check --vault "$VAULT" --run "$RUN"    # writes nothing
python3 -I "$S" apply --vault "$VAULT" --run "$RUN"    # after the user's yes
```

`apply` writes nothing at all when one line of the plan is wrong. When it says that a note
*changed since the inventory*, another session or the user edited it: run the inventory again,
reread that note, and correct the plan. Never edit the notes by hand to get past a refusal.

### The draft of a group

Start from `_templates/todo template.md`. The file name is `{subject} - group.md`, with the last
word in the reading locale (`- groupe.md` in French) and the subject first. Frontmatter:

| Key | Value |
| --- | --- |
| `tags` | `todo`, one action tag, `todo/group`, the subject tags the members share, `locale/{lang}` |
| `created_at` | the oldest member's date, so the age stays true |
| `rating` | the highest of the members |
| `priority` | by § 4, for the question as a whole |
| `action` | the question, or the user's own words when they asked for the group |
| `group`, `source`, `link`, `daily` | blank |
| `summary` | what to compare, and what to come out with |

Body, headings in the language of the note:

```markdown
## Question

Which cast iron pan is worth keeping for daily use?

## Candidates

| Order | Candidate | Todo | Why in this place | Verdict |
| --- | --- | --- | --- | --- |
| 1 | [[Pan A]] | [[Pan A - test]] | already in the kitchen | |
| 2 | [[Pan B]] | [[Pan B - install and test]] | lighter, to buy | |
| 3 | [[Pan C]] | none | seen in a video | |

## Common test

The same egg, three mornings in a row. **Good enough**: nothing sticks and it is clean in a minute.
**Stop** at the first candidate that is good enough; the others are dropped.

## Steps

## Done when

One candidate is kept, or all are ruled out, and each one tested has its verdict.

## Log
```

The cheapest candidate to try goes first. The common test and the threshold come from the members'
own notes when they have some; otherwise mark them as your proposal. Detailed steps stay in the
members: link them, do not copy them.

## 7. Report

Say what was applied, the *Open* view before and after, and the path of the record. Then run the
index command of the vault when its `AGENTS.md` or `CLAUDE.md` names one. Do not commit.

## Undo

```bash
python3 -I "$S" undo --vault "$VAULT" --record ".scouting/todo-review/{date}.json"
```

It puts the changed properties back, takes out the Log lines, and removes the group notes the
review created. What was edited since is left alone and listed, with exit code 1: show that list.
A blank line can remain at the end of a Log.

## When a group ends

The next review lists the open members of a closed group. Propose `done` for the candidates that
were tested and `dropped` for the others, from the Verdict column, in the same table as the rest.
