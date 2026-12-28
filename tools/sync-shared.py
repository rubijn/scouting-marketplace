#!/usr/bin/env python3
"""Copy the files under shared/ into every plugin that uses them.

A plugin can only rely on its own files (${CLAUDE_PLUGIN_ROOT}), so a file several
plugins need is kept once under shared/ and copied into each of them. Edit the copy
under shared/, never the one inside a plugin, then run this script.

    python3 tools/sync-shared.py           # copy
    python3 tools/sync-shared.py --check   # exit 1 if a copy differs (CI, validate.py)
"""
from __future__ import annotations

import pathlib
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent

# shared file -> plugins that receive it, at the same relative path
COPIES: dict[str, tuple[str, ...]] = {
    "scripts/resolve-vault.sh": ("obsidian-vault", "scouting", "publishing"),
    "references/vault-resolution.md": ("obsidian-vault", "scouting", "publishing"),
    "scripts/ai_config.py": ("obsidian-vault", "scouting", "publishing", "channel", "mail"),
    "references/config.md": ("obsidian-vault", "scouting", "publishing", "channel", "mail"),
}


def main() -> int:
    check = "--check" in sys.argv[1:]
    stale = []
    for rel, plugins in COPIES.items():
        src = ROOT / "shared" / rel
        for plugin in plugins:
            dst = ROOT / "plugins" / plugin / rel
            if dst.exists() and dst.read_bytes() == src.read_bytes():
                continue
            if check:
                stale.append(str(dst.relative_to(ROOT)))
                continue
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            print(f"copied {rel} -> plugins/{plugin}/{rel}")
    if stale:
        print("stale copies (run python3 tools/sync-shared.py):", *stale, sep="\n  ")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
