# Picking the note interactively

`P` = `python3 "${CLAUDE_PLUGIN_ROOT}/skills/article/scripts/pick-note.py"`, run from the site's
repository (it reads `.scouting/site.json`). It finds the vault through the plugin's resolver,
reads the vault's generated index when there is one (`_index/catalog.jsonl`) and the notes'
frontmatter otherwise, and lists only **candidates**: original notes that may be published (their
`sensitivity`, and their translations', is `public`) and are not published yet (a `note:` item of
the list file, or the `based_on` of an article). A note without a `sensitivity` property is listed
with the flag `sensitivity not set: confirm with the owner`. `--all` also shows the others, flagged
`[not pickable: <reason>]`.

| Command | Shows |
| --- | --- |
| `P recent [n]` | the n most recently updated candidates (default 10) |
| `P browse [<folder>]` | the subfolders of `<folder>` with their candidate count, then its notes, newest first |
| `P search <words…>` | candidates whose name, path or summary contain every word |
| `P resolve <input>` | a note name, `[[wikilink]]`, vault-relative path or absolute path → the original note and `OK: candidate` or `NOT PICKABLE: <reason>`; a folder → `browse` of it |

Every listing is numbered `[1]`, `[2]`… so the user can answer with a number. Exit `2` means no
vault is configured: ask where it lives (`references/vault-resolution.md`).

## The loop

1. Run `P recent 3` and `P browse` (vault root). Ask with `AskUserQuestion`, header `Note`:
   - the 3 recent notes as options (label: the note name, cut to fit; description: date and
     the start of the summary);
   - a 4th option **Browse the vault** (description: the root folders and their counts).
   - The automatic **Other** field takes anything typed: a note name, a path (absolute or
     relative to the vault), a folder, a number from the listing shown, or search words. Say so
     in the question text.
2. **Browse the vault** → print the `P browse <folder>` listing in full in your message (the
   dialog shows at most 4 options), then ask again: up to 3 entries as options (subfolders
   first, else the newest notes) plus **Up one level** (or **Recent notes** at the root). The
   question names the folder, so it stands on its own.
3. Typed text, in this order:
   - a number → that entry of the last listing shown;
   - something that looks like a path or a name → `P resolve "<text>"` (quote it: names and
     paths contain spaces). A folder lands back in step 2; several close matches are printed —
     ask again with the best 3;
   - anything else → `P search <words>`, print the result, ask again with the best 3.
4. A note picked → `P resolve "<path>"`. `OK: candidate` → continue with step 1 of the
   workflow. `NOT PICKABLE` → say why in one line and go back to the last listing; do not offer
   to publish it anyway (`already published` and a non-public sensitivity are covered by the
   workflow's stop rules, not overridden here).

Stop after 3 rounds that find nothing and ask what the user is looking for. A note missing from
a generated index (written since the index was last built) is reported by `resolve`: rebuild the
index the way the vault documents, and retry once.
