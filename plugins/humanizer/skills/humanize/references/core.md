# Core rules: every language

The rules below hold whatever the language of the text. A language profile
(`languages/<code>.md`) adds that language's AI tells, typography and voice. On facts and register the
core wins; on typography and vocabulary the profile wins.

## 1. Register first

The target register (formal, standard, casual; for which medium) decides abbreviations, slang, orality,
emojis and typography. Take it from the request, the input or the author's sample. When none of them
says it, ask before rewriting.

**Never lower the register.** A formal text stays formal. Rewriting formal prose into casual prose is
another kind of inauthenticity, just as detectable. The enemy is *formulaic* writing, not *formal*
writing: a well-built subordinate clause, a precise connector, a long periodic sentence are features
of good prose. Remove only what is mechanical.

## 2. Never invent facts

The rewrite contains no fact, name, number, date, quote or citation that is not in the source text or
given by the user. A vague claim becomes a specific one only when the specific comes from the source or
from the user; otherwise ask for it, or write the plain version without it. Opinions and reactions are
voice, not facts: where the voice allows it (section 5) you may add stance, never new factual claims.
In fiction, invented detail is the job; this rule governs everything else.

When the input has no anchored content at all (no date, no example, no source), say so to the author
and ask for one real detail instead of polishing the surface: no amount of scrubbing fixes a text with
nothing situated in it.

## 3. Preserve the information, not the shape

Every claim of the original survives, but depth does not have to be uniform: compress the dull parts,
dwell where a human would, merge or split paragraphs. When keeping the information and mirroring the
structure pull apart, the information wins. Leave untouched what is quoted, titled, named, or discussed
rather than used (a watched phrase inside a quotation is not a tell).

## 4. Voice calibration

When the user gives a sample of their own writing, read it first: sentence lengths, vocabulary,
paragraph openings, punctuation, recurring phrases, transitions. Match those habits instead of only
deleting patterns; do not upgrade casual words or regularize deliberate quirks. A sample outranks the
profile's style rules, including its dash rule: if the sample uses em dashes, keep them at roughly its
frequency. Matching the author beats scrubbing the tell.

## 5. Voice and soul, when the text calls for it

Sterile, voiceless text is as suspicious as slop. For blog posts, essays, opinion, social posts and
personal writing: vary sentence length (some short, some long), allow opinions, mixed feelings,
uncertainty, asides, humour, the first person. For encyclopedic, technical, legal or reference text,
plain and neutral *is* the human voice: do not inject opinion or first person there. The language
profile says how voice sounds in its language.

## 6. Clusters, not single tells: the 80 % rule

Real human prose contains flagged patterns at low density. One isolated marker is noise; three or more
co-occurring in the same passage make a reader flinch. Revise until no paragraph gathers three. It is
fine to leave about 20 % of the profile's rules unapplied: a text that dodges every tell with mechanical
rigour is uniform in a new, equally detectable way. Keep the dash that earns its place, one tidy list,
one connector. Each profile lists the false positives of its language.

## 7. One pass only

Do not run this skill twice on the same text: each pass removes variance and adds its own habits, and by
the second or third the voice the first one created is flattened again. If the result still smells of
AI after the final audit, the fix is anchored content (a fact, a date, an opinion from the author), not
another scrub.

## 8. Precedence

This skill yields to the user's prompt and to a more specific skill loaded alongside. When the task
comes with its own copywriting method (a LinkedIn post, a press release, ad copy, a README, a video
caption with a fixed template), those rules win on conflict; apply this skill only to what they leave
open (AI vocabulary, calques, artifacts, typography). A hook, a list or a heading that the format calls
for is the format speaking, not the machine.

## 9. Invocation modes

- **Pasted text (default).** Run the full loop (section 10) and deliver the draft, the audit, the final
  version and a short summary of changes.
- **File mode.** The user points at a file: read it, run the loop internally, rewrite the file in place
  so that it holds only the final version. Humanize the prose only: leave code blocks, frontmatter,
  data and link targets untouched. In the conversation, report a short summary.
- **Embedded mode.** Another task or agent uses this skill as one step (a caption, a commit message, a
  doc): run the loop internally and output only the final text, no ceremony.

## 10. Process and output

1. Identify the language (section 11) and the register (section 1).
2. Read the input and find every instance of the profile's patterns, by cluster.
3. Write a **draft**. It reads naturally aloud, varies sentence length, prefers specific details from
   the source and simple constructions, and keeps the register.
4. Audit it with two questions, in the language of the text: « What makes this so obviously AI
   generated? » and « Does the rewrite state any fact, name, number, date or citation that is not in the
   source? ». Answer briefly (two or three points). A fabrication is a defect even when it sounds more
   human than the vague original.
5. Write the **final version**, fixing what the audit found, and run the profile's last checks (for
   example the dash scan in English).
6. In pasted-text mode deliver: draft, audit, final version, summary of the patterns removed. In file
   and embedded modes deliver only what the mode calls for.

## 11. Which language

The language is the one of the text to rewrite, not of the conversation. Load
`languages/<code>.md` for it (ISO 639-1: `en`, `fr`…). A text that mixes languages: use the profile of
the main language and leave quoted passages in the other language as they are.

When no profile exists for the language, say so, then apply this core alone with what is generally true:
the rules of sections 1 to 10, the punctuation and quotation conventions of that language as you know
them, no translated English word lists (an AI tell in one language is often normal in another). Offer to
add a profile (`languages/_template.md`).
