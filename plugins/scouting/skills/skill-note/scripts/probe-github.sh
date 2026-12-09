#!/usr/bin/env bash
# Probe a GitHub repository that ships agent skills and emit one JSON object.
#
# Every field the skill-note frontmatter needs from the repo side comes from here,
# so a run makes ~4 API calls instead of improvising a different set each time.
# Unauthenticated GitHub allows 60 calls/hour; `remaining` is reported so a run
# that starts failing can say why rather than silently producing blank fields.
#
# Usage:
#   probe-github.sh https://github.com/blader/humanizer
#   probe-github.sh https://github.com/anthropics/skills/tree/main/document-skills/pdf
#   probe-github.sh addyosmani/agent-skills
#
# Never fails the caller: unreachable fields come back null so the note can be
# drafted from whatever did resolve, with the gaps shown to the user.

set -uo pipefail

API="https://api.github.com"
RAW="https://raw.githubusercontent.com"

die() { printf '{"error":%s}\n' "$(printf '%s' "$1" | jq -Rs .)"; exit 0; }

[ $# -ge 1 ] || die "usage: probe-github.sh <github-url-or-owner/repo>"
command -v jq >/dev/null 2>&1 || die "jq is required but not on PATH"

# ── Parse owner / repo / subdir out of whatever form the user pasted ──────────
# A /tree/<branch>/<path> suffix means the user pointed at one skill inside a
# monorepo; that path matters because the skill's own SKILL.md lives under it.
raw_input=$1
input=${raw_input#http://}; input=${input#https://}; input=${input#github.com/}
input=${input%.git}; input=${input%/}

owner=$(printf '%s' "$input" | cut -d/ -f1)
repo=$(printf '%s' "$input" | cut -d/ -f2)
rest=$(printf '%s' "$input" | cut -s -d/ -f3-)

[ -n "${owner:-}" ] && [ -n "${repo:-}" ] || die "could not parse owner/repo from: $raw_input"

subdir=""
case "$rest" in
  tree/*|blob/*)
    # strip the "tree/<branch>/" or "blob/<branch>/" prefix
    subdir=$(printf '%s' "$rest" | cut -s -d/ -f3-)
    ;;
esac
subdir=${subdir%/SKILL.md}

# ── Repo metadata ────────────────────────────────────────────────────────────
meta=$(curl -sS --max-time 20 "$API/repos/$owner/$repo" 2>/dev/null)
if [ -z "$meta" ] || [ "$(printf '%s' "$meta" | jq -r 'type')" != "object" ]; then
  die "no response from GitHub API for $owner/$repo"
fi
if [ "$(printf '%s' "$meta" | jq -r '.message // empty')" != "" ]; then
  die "GitHub API: $(printf '%s' "$meta" | jq -r '.message')"
fi

branch=$(printf '%s' "$meta" | jq -r '.default_branch // "main"')

# ── Latest release, if the project tags at all ───────────────────────────────
release=$(curl -sS --max-time 20 "$API/repos/$owner/$repo/releases/latest" 2>/dev/null \
          | jq -r '.tag_name // empty' 2>/dev/null)

# ── Every SKILL.md in the tree, plus the packaging manifests ─────────────────
# One recursive call answers "is this a single skill or a pack" and supplies the
# rows for the note's "Skills provided" table.
tree=$(curl -sS --max-time 30 "$API/repos/$owner/$repo/git/trees/$branch?recursive=1" 2>/dev/null)
paths=$(printf '%s' "$tree" | jq -r '[.tree[]?.path] // []' 2>/dev/null)
[ -z "$paths" ] && paths='[]'

skill_paths=$(printf '%s' "$paths" | jq '[.[] | select(test("(^|/)SKILL\\.md$"))] | sort')
manifests=$(printf '%s' "$paths" | jq '[.[] | select(test("(^|/)(marketplace|plugin)\\.json$"))] | sort')
truncated=$(printf '%s' "$tree" | jq -r '.truncated // false' 2>/dev/null)

# ── The skill's own SKILL.md frontmatter is the best description available ────
# It states what the skill does and when it triggers, in the author's words,
# which beats harvesting a README's marketing copy.
fetch_skill_md() {
  local path=$1 out code
  out=$(curl -sSL --max-time 20 -w '\n%{http_code}' "$RAW/$owner/$repo/$branch/$path" 2>/dev/null)
  code=$(printf '%s' "$out" | tail -1)
  [ "$code" = "200" ] || return 1
  printf '%s' "$out" | sed '$d'
}

skill_md_path="SKILL.md"
[ -n "$subdir" ] && skill_md_path="$subdir/SKILL.md"
body=$(fetch_skill_md "$skill_md_path") || body=""

# Repos reorganise and URLs get pasted from posts written months ago, so a 404 on
# the literal path is not the end of it: if some directory in the tree has the same
# basename as the one asked for, that is almost certainly the skill that moved.
if [ -z "$body" ] && [ -n "$subdir" ]; then
  moved=$(printf '%s' "$skill_paths" \
          | jq -r --arg want "$(basename "$subdir")" \
              '[.[] | select((split("/") | .[-2] // "") == $want)] | first // empty')
  if [ -n "$moved" ]; then
    body=$(fetch_skill_md "$moved") && skill_md_path=$moved || body=""
  fi
fi

# A single-skill repo sometimes keeps its SKILL.md one level down instead of at the
# root; with exactly one in the tree there is no ambiguity about which one is meant.
if [ -z "$body" ] && [ -z "$subdir" ] && [ "$(printf '%s' "$skill_paths" | jq 'length')" = "1" ]; then
  only=$(printf '%s' "$skill_paths" | jq -r '.[0]')
  body=$(fetch_skill_md "$only") && skill_md_path=$only || body=""
fi

[ -n "$body" ] || skill_md_path=""

rate=$(curl -sS --max-time 10 "$API/rate_limit" 2>/dev/null | jq -r '.rate.remaining // empty')

# ── Emit ─────────────────────────────────────────────────────────────────────
jq -n \
  --argjson meta "$meta" \
  --argjson skill_paths "$skill_paths" \
  --argjson manifests "$manifests" \
  --arg subdir "$subdir" \
  --arg branch "$branch" \
  --arg release "${release:-}" \
  --arg skill_md_path "$skill_md_path" \
  --arg skill_md "$body" \
  --arg truncated "$truncated" \
  --arg rate "${rate:-}" \
  'def nn: if . == null or . == "" then null else . end;
   {
     owner:          $meta.owner.login,
     repo:           $meta.name,
     full_name:      $meta.full_name,
     html_url:       $meta.html_url,
     homepage:       ($meta.homepage | nn),
     description:    ($meta.description | nn),
     license:        ($meta.license.spdx_id | nn),
     default_branch: $branch,
     latest_release: ($release | nn),
     pushed_at:      $meta.pushed_at,
     archived:       $meta.archived,
     stars:          $meta.stargazers_count,
     topics:         ($meta.topics // []),
     subdir:         ($subdir | nn),
     skill_count:    ($skill_paths | length),
     skill_paths:    $skill_paths,
     manifests:      $manifests,
     tree_truncated: ($truncated == "true"),
     skill_md_path:  ($skill_md_path | nn),
     skill_md:       ($skill_md | nn),
     api_remaining:  (if $rate == "" then null else ($rate | tonumber) end)
   }'
