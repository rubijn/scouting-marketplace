---
name: profile
description: >-
  Write or review the profile of a social account: the name shown, the description within the platform's limit, the
  link and the line that leads to it, and what to pin. Gives texts to paste, counted, for each platform. Use it when
  the user opens an account, or finds that visitors do not understand or follow it: "write my bio", "review my
  TikTok profile", "what should the channel description say", « écris la bio », « la description de la chaîne », « relis
  mon profil », « quel nom afficher ». It never edits a profile. Not for the caption of a post (caption).
argument-hint: "[platforms] [current profile]"
---

# Profile

A visitor gives it a few seconds. The name, the picture and the first line must say what the account shows, for whom,
and what one gets by following it. Clear first, witty after.

Read `${CLAUDE_PLUGIN_ROOT}/references/rules.md`, the voice sheet and
`${CLAUDE_PLUGIN_ROOT}/references/platform-limits.md`.

## Steps

1. **What exists.** The current profile (pasted, or a screenshot; not seen: say so, and review nothing), what the account publishes, and the one thing a
   visitor should do next: follow, watch a series, open a link. One, not three.
2. **Say where it fails**, if it does: not found (the name says nothing one would search), not understood (the first
   line could be anyone's), no reason to follow, or no next step. Fix that one first.
3. **Write, for each platform asked for:**
   - **the name shown**: the name, and the words people would search when the name alone does not say them and the
     limit allows it. It can only change now and then: see the limits;
   - **the description**: what one sees here, for whom, then the next step. Two or three ideas, each
     one written for every platform. It promises only what the account already holds. A result or a figure only if it is real and the owner gave it;
   - **the link**: one, the one of the next step, and the words that say what is behind it. Ask the owner
     whether the account can have a link. When the next step is a pinned video, the link is the project's usual address;
   - **what to pin**: which videos of the account, and what each does (who we are, the best one, the start of a series),
     where the platform lets one pin.
4. **Test it as a stranger**: from the name and the first line alone, what is this account? If the answer needs the
   rest, rewrite the first line. `panel` can put the question to people who know nothing of the project.
5. **Give it ready to paste**, one block per platform with the count and the limit beside it (`74/80`). The same name
   and picture everywhere, with more search words where the limit allows; the description written again for each one.

An account of a fictional character may speak as the character, and still says what the account is.
