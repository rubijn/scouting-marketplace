#!/usr/bin/env bash
# Resolve an Obsidian vault path. The single implementation — every skill, agent
# and script of the scouting marketplace calls this instead of carrying its own
# copy of the ladder or, worse, a hardcoded path. tools/sync-shared.py copies it
# into each plugin that needs it; edit shared/scripts/resolve-vault.sh only.
#
#   resolve-vault.sh                     -> the primary vault
#   resolve-vault.sh confluence-DOCS     -> a named vault beside it
#   resolve-vault.sh --root              -> the directory that holds all vaults
#   resolve-vault.sh -v <name>           -> also report which source won, on stderr
#
# Exit codes are the contract:
#   0  path printed on stdout, and it exists
#   2  nothing configured — ask the user, then persist their answer
#   3  resolved, but no directory there — the vault moved or was never created
#
# Variables, either in the environment or in one of the .env files below:
#   OBSIDIAN_VAULT_ROOT   the directory holding every vault
#   OBSIDIAN_VAULT_PATH   the primary vault itself; its parent stands in for ROOT
#   OBSIDIAN_VAULT_NAME   the primary vault's folder name under ROOT, when PATH is unset
#
# See references/vault-resolution.md for what to do with a non-zero exit.

set -uo pipefail

CONFIG_FILE="$HOME/.config/scouting-marketplace/.env"

want_root=0
verbose=0
name=""

while [ $# -gt 0 ]; do
  case "$1" in
    --root) want_root=1 ;;
    -v|--verbose) verbose=1 ;;
    -h|--help) sed -n '2,20p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    -*) printf 'resolve-vault: unknown flag %s\n' "$1" >&2; exit 64 ;;
    *)
      if [ -n "$name" ]; then
        printf 'resolve-vault: only one vault name accepted (got %s and %s)\n' "$name" "$1" >&2
        exit 64
      fi
      name="$1"
      ;;
  esac
  shift
done

# Read one key from a .env file without sourcing it — such files often hold
# secrets, and sourcing would execute whatever is in them.
read_env_file() {
  local file="$1" key="$2" line
  [ -r "$file" ] || return 1
  line=$(grep -m1 "^[[:space:]]*${key}=" "$file" 2>/dev/null) || return 1
  line="${line#*=}"
  line="${line%\"}"; line="${line#\"}"
  line="${line%\'}"; line="${line#\'}"
  [ -n "$line" ] || return 1
  printf '%s' "$line"
}

# The ladder, walked once per key. Order matters: the environment is the explicit
# override, the project .env is where you are, the user config is the fallback that
# survives moving to another checkout.
lookup() {
  local key="$1" value
  if [ -n "${!key:-}" ]; then
    printf '%s\t%s' "${!key}" "the environment"
    return 0
  fi
  if value=$(read_env_file "./.env" "$key"); then
    printf '%s\t%s' "$value" "./.env"
    return 0
  fi
  if value=$(read_env_file "$CONFIG_FILE" "$key"); then
    printf '%s\t%s' "$value" "~/.config/scouting-marketplace/.env"
    return 0
  fi
  return 1
}

expand_tilde() {
  case "$1" in
    "~") printf '%s' "$HOME" ;;
    "~/"*) printf '%s/%s' "$HOME" "${1#\~/}" ;;
    *) printf '%s' "$1" ;;
  esac
}

root=""; root_src=""
vault_path=""; vault_src=""
vault_name=""

if hit=$(lookup OBSIDIAN_VAULT_ROOT); then
  root=$(expand_tilde "${hit%%$'\t'*}"); root_src="${hit##*$'\t'}"
fi
if hit=$(lookup OBSIDIAN_VAULT_PATH); then
  vault_path=$(expand_tilde "${hit%%$'\t'*}"); vault_src="${hit##*$'\t'}"
fi
if hit=$(lookup OBSIDIAN_VAULT_NAME); then
  vault_name="${hit%%$'\t'*}"
fi

# OBSIDIAN_VAULT_PATH predates ROOT and is still what most machines set. Its parent
# is a perfectly good root, so a machine that only sets the old variable keeps working.
if [ -z "$root" ] && [ -n "$vault_path" ]; then
  root=$(dirname "$vault_path")
  root_src="derived from OBSIDIAN_VAULT_PATH ($vault_src)"
fi

resolved=""; source=""

if [ "$want_root" -eq 1 ]; then
  resolved="$root"; source="$root_src"
elif [ -n "$name" ]; then
  if [ -n "$root" ]; then
    resolved="$root/$name"; source="$root_src"
  fi
elif [ -n "$vault_path" ]; then
  resolved="$vault_path"; source="$vault_src"
elif [ -n "$root" ] && [ -n "$vault_name" ]; then
  resolved="$root/$vault_name"; source="$root_src"
fi

if [ -z "$resolved" ]; then
  cat >&2 <<'EOF'
resolve-vault: no vault configured.

Ask the user where their vault lives — never guess. A wrong folder produces an
orphan note nobody finds again. Then offer to record the answer so the next run
resolves on its own:

  mkdir -p ~/.config/scouting-marketplace
  echo 'OBSIDIAN_VAULT_PATH=/path/to/your/vault' \
    >> ~/.config/scouting-marketplace/.env

That file is the only machine-local place these plugins look. A path inside a
checkout is not portable to the next machine.
EOF
  exit 2
fi

if [ "$verbose" -eq 1 ]; then
  printf 'resolve-vault: %s (from %s)\n' "$resolved" "${source:-unknown}" >&2
fi

printf '%s\n' "$resolved"

[ -d "$resolved" ] || exit 3
exit 0
