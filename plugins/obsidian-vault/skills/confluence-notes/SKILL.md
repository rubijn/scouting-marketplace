---
name: confluence-notes
description: Launch the confluence-to-obsidian agent for a Confluence space — profile it, design or reuse its config, then drive the confluence-sync CLI to build or re-sync its vault. Use when the user asks to import, sync or re-sync a Confluence space into Obsidian. Takes the space key as its argument.
argument-hint: "<SPACE-KEY>"
context: fork
agent: obsidian-vault:confluence-to-obsidian
background: false
---

Run the confluence-to-obsidian pipeline for space: $ARGUMENTS

If no space key was given, list the spaces that already have a config in the sync
project (`config/*.yaml`) and ask which one, or ask for a new key — do not pick one
yourself.

Read `config/<SPACE>.yaml` first. If it exists this is a re-sync; if it does not,
this is a first run and needs a config you write and the user approves. The "no
render without an approved config" rule stands either way.

Everything else — the managed markers, the read-only rule on Confluence, the state
file you never edit by hand — is already in your instructions. Follow them.
