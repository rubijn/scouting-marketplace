"""`confluence-sync` — the deterministic half of the Confluence → Obsidian pipeline.

    confluence-sync profile DOCS    facts about the space, for the agent to design against
    confluence-sync status  DOCS    what would change, without touching anything
    confluence-sync pull    DOCS    fetch changed pages + attachments into .cache/
    confluence-sync render  DOCS    turn the cache into notes in the vault

The instance comes from --base-url, else `base_url:` in config/<SPACE>.yaml, else
CONFLUENCE_BASE_URL (environment, then ~/.config/ai/scouting/obsidian-vault/config.json).
There is no built-in default.

`pull` is the only command that talks to the network and the only one that needs
credentials; `render` is offline and repeatable, so a conversion bug is fixed and replayed
without re-downloading a single page.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from .adf import ConversionContext, ConversionResult, convert
from .api import ConfluenceClient, ConfluenceError, body_text, default_base_url
from .config import SpaceConfig, lookup_setting
from .log import configure as configure_logging
from .log import get_logger, trace
from .render import (
    PageRecord,
    archive_note,
    attachment_dir,
    build_note,
    sanitize_filename,
    write_note,
)
from .state import SpaceState, now_iso

logger = get_logger(__name__)

ADF = "atlas_doc_format"
VIEW = "view"


@dataclass
class Paths:
    root: Path

    @property
    def config(self) -> Path:
        return self.root / "config"

    @property
    def profiles(self) -> Path:
        return self.root / "profiles"

    @property
    def state(self) -> Path:
        return self.root / "state"

    @property
    def cache(self) -> Path:
        return self.root / ".cache"

    def space_cache(self, space: str) -> Path:
        return self.cache / space

    def state_file(self, space: str) -> Path:
        return self.state / f"{space}.json"

    def config_file(self, space: str) -> Path:
        return self.config / f"{space}.yaml"


# --- shared helpers ----------------------------------------------------------------


def load_listing(paths: Paths, space: str) -> dict[str, Any]:
    listing_file = paths.space_cache(space) / "listing.json"
    if not listing_file.exists():
        raise SystemExit(f"No cached listing for {space}. Run `confluence-sync pull {space}` first.")
    return json.loads(listing_file.read_text(encoding="utf-8"))


def ancestor_titles(page_id: str, by_id: dict[str, dict[str, Any]], homepage_id: str | None) -> list[str]:
    """Titles from the space root down to the page's parent.

    The space homepage is dropped: it is a Confluence artefact, and keeping it would nest
    every single note one pointless directory deep.
    """
    chain: list[str] = []
    seen: set[str] = set()
    current = (by_id.get(page_id) or {}).get("parentId")
    while current and current in by_id and current not in seen:
        seen.add(str(current))
        if str(current) != str(homepage_id):
            chain.append(by_id[current]["title"])
        current = by_id[current].get("parentId")
    return list(reversed(chain))


def page_url(base_url: str, page: dict[str, Any]) -> str:
    webui = (page.get("_links") or {}).get("webui") or ""
    return f"{base_url}{webui}" if webui else base_url


def open_config(paths: Paths, space: str) -> SpaceConfig:
    config_file = paths.config_file(space)
    if not config_file.exists():
        raise SystemExit(
            f"No {config_file} yet.\n"
            f"Run `confluence-sync profile {space}`, then have the confluence-to-obsidian "
            f"agent design the template and tag map from that profile."
        )
    return SpaceConfig.load(config_file)


def resolve_base_url(args: argparse.Namespace) -> str:
    """--base-url, else the space config's `base_url:`, else CONFLUENCE_BASE_URL."""
    if args.base_url:
        return str(args.base_url).rstrip("/")
    config_file = Paths(args.project_dir).config_file(args.space)
    if config_file.exists():
        raw = yaml.safe_load(config_file.read_text(encoding="utf-8")) or {}
        if raw.get("base_url"):
            return str(raw["base_url"]).rstrip("/")
    fallback = default_base_url()
    if fallback:
        return fallback
    raise ConfluenceError(
        "No Confluence instance named. Pass --base-url https://<site>.atlassian.net/wiki, set "
        "`base_url:` in the space config, or set CONFLUENCE_BASE_URL (environment or "
        "~/.config/ai/scouting/obsidian-vault/config.json)."
    )


# --- profile -----------------------------------------------------------------------


def cmd_profile(args: argparse.Namespace) -> int:
    paths = Paths(args.project_dir)
    with ConfluenceClient(args.base_url) as client:
        space = client.get_space(args.space)
        listing = client.list_pages(str(space["id"]))
        logger.info("%d current pages", len(listing))

        by_id = {str(page["id"]): page for page in listing}
        homepage_id = str(space.get("homepageId") or "")

        depths = Counter()
        branches = Counter()
        for page_id in by_id:
            chain = ancestor_titles(page_id, by_id, homepage_id)
            depths[len(chain)] += 1
            branches[chain[0] if chain else "<top level>"] += 1

        # Sampling: bodies and labels are one request each, and the profile only needs the
        # shape of the space, not every page in it.
        sample = _spread(listing, args.sample)
        node_types: Counter = Counter()
        labels: Counter = Counter()
        macros: Counter = Counter()
        body_formats: Counter = Counter()
        attachment_types: Counter = Counter()
        sampled: list[dict[str, Any]] = []

        for index, page in enumerate(sample, start=1):
            page_id = str(page["id"])
            logger.info("sampling %d/%d — %s", index, len(sample), page["title"][:60])
            detail = client.get_page(page_id, body_format=ADF)
            raw = body_text(detail, ADF)
            if raw:
                body_formats[ADF] += 1
                doc = json.loads(raw)
                _count_nodes(doc, node_types)
                result = convert(doc)
                macros.update(result.dynamic_macros)
            else:
                body_formats["no-adf"] += 1

            page_labels = client.get_labels(page_id)
            trace(logger, "  labels: %s", page_labels or "(none)")
            labels.update(page_labels)
            for attachment in client.get_attachments(page_id):
                attachment_types[(attachment.get("mediaType") or "unknown").split(";")[0]] += 1

            sampled.append({"id": page_id, "title": page["title"], "labels": page_labels})

    profile = {
        "space": space["key"],
        "space_name": space["name"],
        "space_id": str(space["id"]),
        "homepage_id": homepage_id,
        "base_url": args.base_url.rstrip("/"),
        "profiled_at": now_iso(),
        "page_count": len(listing),
        "sample_size": len(sample),
        "depth_histogram": dict(sorted(depths.items())),
        "top_level_branches": dict(branches.most_common()),
        "title_clusters": dict(_title_clusters(listing).most_common(30)),
        "labels": dict(labels.most_common()),
        "adf_node_types": dict(node_types.most_common()),
        "dynamic_macros": dict(macros.most_common()),
        "body_format_availability": dict(body_formats),
        "attachment_media_types": dict(attachment_types.most_common()),
        "sampled_pages": sampled,
    }

    destination = paths.profiles / f"{space['key']}.json"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(profile, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\nWrote {destination}")
    print(f"  {len(listing)} pages, depth up to {max(depths) if depths else 0}, {len(labels)} distinct labels")
    print(f"  body availability in sample: {dict(body_formats)}")
    if macros:
        print(f"  dynamic macros seen: {dict(macros)}")
    return 0


def _spread(listing: list[dict[str, Any]], count: int) -> list[dict[str, Any]]:
    """An even slice across the listing, so the sample is not all one branch."""
    if count <= 0 or count >= len(listing):
        return list(listing)
    step = len(listing) / count
    return [listing[int(index * step)] for index in range(count)]


def _count_nodes(node: Any, counter: Counter) -> None:
    """Histogram of ADF node types.

    Child nodes only ever live under `content` and `marks`. `attrs` is arbitrary macro
    payload that happens to use "type" for its own purposes — TeamDocs has one whose
    `attrs.type` is a whole dict — so descending into it both crashed the Counter and
    inflated the histogram with things that are not nodes.
    """
    if isinstance(node, dict):
        node_type = node.get("type")
        if isinstance(node_type, str):
            counter[node_type] += 1
        for key in ("content", "marks"):
            _count_nodes(node.get(key), counter)
    elif isinstance(node, list):
        for item in node:
            _count_nodes(item, counter)


def _title_clusters(listing: list[dict[str, Any]]) -> Counter:
    """First word of each title — a cheap stand-in for 'what kinds of page live here'."""
    counter: Counter = Counter()
    for page in listing:
        first = (page.get("title") or "").strip().split(" ")
        if first and first[0]:
            counter[first[0]] += 1
    return counter


# --- status / pull -----------------------------------------------------------------


def cmd_status(args: argparse.Namespace) -> int:
    paths = Paths(args.project_dir)
    with ConfluenceClient(args.base_url) as client:
        space = client.get_space(args.space)
        # Always key state and cache off the canonical space key, never the casing the
        # user typed: "Teamdocs" and "TeamDocs" must not become two state files that
        # each think the whole space is new.
        args.space = space["key"]
        listing = client.list_pages(str(space["id"]))

    state = SpaceState.load(paths.state_file(args.space), args.space, str(space["id"]))
    logger.info("state file: %s (%d known page(s))", paths.state_file(args.space), len(state.pages))
    delta = state.diff(listing)
    print(f"{space['key']}: {delta.summary()}")
    for label, ids in (("new", delta.new), ("changed", delta.changed), ("gone", delta.deleted)):
        for page_id in ids[:20]:
            known = state.pages.get(page_id)
            title = known.title if known else next((p["title"] for p in listing if str(p["id"]) == page_id), page_id)
            print(f"  {label:8} {title}")
        if len(ids) > 20:
            print(f"  {label:8} … and {len(ids) - 20} more")
    return 0


def cmd_pull(args: argparse.Namespace) -> int:
    paths = Paths(args.project_dir)

    with ConfluenceClient(args.base_url) as client:
        space = client.get_space(args.space)
        args.space = space["key"]  # see cmd_status
        cache = paths.space_cache(args.space)
        (cache / "pages").mkdir(parents=True, exist_ok=True)
        listing = client.list_pages(str(space["id"]))
        (cache / "listing.json").write_text(
            json.dumps(
                {
                    "space": space["key"],
                    "space_id": str(space["id"]),
                    "homepage_id": str(space.get("homepageId") or ""),
                    "base_url": args.base_url.rstrip("/"),
                    "fetched_at": now_iso(),
                    "pages": listing,
                },
                indent=2,
                ensure_ascii=False,
            )
            + "\n",
            encoding="utf-8",
        )

        state = SpaceState.load(paths.state_file(args.space), args.space, str(space["id"]))
        delta = state.diff(listing)
        targets = list(state.pages) if args.full else delta.to_fetch
        if args.limit:
            targets = targets[: args.limit]

        logger.info("%s: %s → fetching %d", args.space, delta.summary(), len(targets))

        for index, page_id in enumerate(targets, start=1):
            title = next((p["title"] for p in listing if str(p["id"]) == page_id), page_id)
            logger.info("%d/%d %s", index, len(targets), title[:70])
            _pull_page(client, cache, page_id)

    print(f"Cached {len(targets)} page(s) under {cache}")
    if delta.deleted:
        print(f"{len(delta.deleted)} page(s) no longer in Confluence — `render` will archive them.")
    return 0


def _pull_page(client: ConfluenceClient, cache: Path, page_id: str) -> None:
    detail = client.get_page(page_id, body_format=ADF)
    body_format = ADF
    if not body_text(detail, ADF):
        # Server-era content: no ADF body. Ask for the rendered HTML instead.
        logger.debug("page %s has no ADF body — falling back to rendered HTML", page_id)
        detail = client.get_page(page_id, body_format=VIEW)
        body_format = VIEW

    attachments = []
    for attachment in client.get_attachments(page_id):
        filename = sanitize_filename(attachment.get("title") or attachment["id"])
        link = attachment.get("downloadLink")
        if not link:
            continue
        destination = cache / "attachments" / page_id / filename
        if not destination.exists():
            client.download(link, destination)
        trace(logger, "  attachment %s (%s)", filename, attachment.get("mediaType", "?"))
        attachments.append(
            {
                "fileId": attachment.get("fileId") or attachment.get("id"),
                "filename": filename,
                "mediaType": attachment.get("mediaType", ""),
            }
        )

    payload = {
        "page": detail,
        "body_format": body_format,
        "labels": client.get_labels(page_id),
        "author": client.get_user_name((detail.get("version") or {}).get("authorId") or detail.get("authorId")),
        "attachments": attachments,
        "fetched_at": now_iso(),
    }
    (cache / "pages" / f"{page_id}.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


# --- render ------------------------------------------------------------------------


def cmd_render(args: argparse.Namespace) -> int:
    paths = Paths(args.project_dir)
    config = open_config(paths, args.space)
    cache = paths.space_cache(args.space)
    listing_payload = load_listing(paths, args.space)

    listing = listing_payload["pages"]
    by_id = {str(page["id"]): page for page in listing}
    homepage_id = listing_payload.get("homepage_id") or ""
    base_url = config.base_url or listing_payload.get("base_url", "")
    page_titles = {page_id: page["title"] for page_id, page in by_id.items()}
    # Hub pages are branch roots. Nothing in a page's own payload says it has children —
    # only the listing does.
    parents = {str(page["parentId"]) for page in listing if page.get("parentId")}

    state_file = paths.state_file(args.space)
    state = SpaceState.load(state_file, args.space, config.space_id)
    if args.rebuild_state:
        found = state.rebuild_from_vault(config.vault)
        logger.info("rebuilt state from %d note(s) in %s", found, config.vault)

    config.vault.mkdir(parents=True, exist_ok=True)

    created = updated = skipped = 0
    moved: list[tuple[str, str]] = []
    needs_agent: list[str] = []
    lossy: list[str] = []

    for cached_file in sorted((cache / "pages").glob("*.json")):
        page_id = cached_file.stem
        payload = json.loads(cached_file.read_text(encoding="utf-8"))
        page = payload["page"]
        version = int((page.get("version") or {}).get("number", 0))
        known = state.pages.get(page_id)

        if known and known.version == version and not args.force:
            trace(logger, "unchanged v%d — %s", version, page.get("title", page_id))
            skipped += 1
            continue

        record, result = _prepare(
            payload, page_id, by_id, homepage_id, base_url, page_titles, config, page_id in parents
        )
        existing_path = known.path if known else None
        existing_text = None
        if existing_path and (config.vault / existing_path).exists():
            existing_text = (config.vault / existing_path).read_text(encoding="utf-8")

        rendered = build_note(record, result.markdown, config, existing_text)
        logger.debug(
            "%s → %s [%s] %s",
            record.title[:44],
            rendered.relative_path,
            rendered.note_type,
            ",".join(rendered.tags),
        )
        if not result.is_lossless:
            logger.warning(
                "%s: unknown=%s macros=%s missing-attachments=%s",
                record.title[:44],
                dict(result.unknown_nodes) or "-",
                dict(result.dynamic_macros) or "-",
                result.missing_attachments or "-",
            )
        _copy_attachments(cache, config, page_id, payload)
        relative_path = write_note(config.vault, rendered, existing_path)

        if known:
            updated += 1
            if existing_path and existing_path != relative_path:
                moved.append((existing_path, relative_path))
        else:
            created += 1

        if rendered.note_type is None:
            needs_agent.append(relative_path)
        if not result.is_lossless:
            lossy.append(relative_path)
            state.unconvertible[page_id] = {
                "path": relative_path,
                "unknown_nodes": dict(result.unknown_nodes),
                "dynamic_macros": dict(result.dynamic_macros),
                "missing_attachments": result.missing_attachments,
            }
        else:
            state.unconvertible.pop(page_id, None)

        state.pages[page_id] = _page_state(record, rendered, relative_path, payload)

    archived = _archive_missing(state, by_id, config)

    state.last_sync = now_iso()
    state.save(state_file)

    report = _report(args.space, created, updated, skipped, moved, archived, needs_agent, lossy)
    print(report)
    _append_sync_log(config, report)
    return 0


def _prepare(
    payload: dict[str, Any],
    page_id: str,
    by_id: dict[str, dict[str, Any]],
    homepage_id: str,
    base_url: str,
    page_titles: dict[str, str],
    config: SpaceConfig,
    has_children: bool = False,
) -> tuple[PageRecord, ConversionResult]:
    page = payload["page"]
    version = page.get("version") or {}
    chain = ancestor_titles(page_id, by_id, homepage_id)
    url = page_url(base_url, by_id.get(page_id, page))

    record = PageRecord(
        id=page_id,
        title=page.get("title", "Untitled"),
        version=int(version.get("number", 0)),
        parent=(str(page["parentId"]) if page.get("parentId") else None),
        url=url,
        updated=(version.get("createdAt") or "")[:10],
        author=payload.get("author", ""),
        labels=payload.get("labels", []),
        ancestor_titles=chain,
        has_children=has_children,
        attachments=[item["filename"] for item in payload.get("attachments", [])],
    )

    attachments = {
        item["fileId"]: f"{attachment_dir(config, page_id)}/{item['filename']}"
        for item in payload.get("attachments", [])
        if item.get("fileId")
    }
    context = ConversionContext(page_url=url, attachments=attachments, page_titles=page_titles)

    raw = body_text(page, payload.get("body_format", ADF))
    if not raw:
        return record, ConversionResult(markdown="")
    if payload.get("body_format") == VIEW:
        from .storage import convert_view_html

        return record, convert_view_html(raw, page_url=url)
    return record, convert(json.loads(raw), context)


def _copy_attachments(cache: Path, config: SpaceConfig, page_id: str, payload: dict[str, Any]) -> None:
    source_dir = cache / "attachments" / page_id
    if not payload.get("attachments") or not source_dir.exists():
        return
    target_dir = config.vault / attachment_dir(config, page_id)
    target_dir.mkdir(parents=True, exist_ok=True)
    for item in payload["attachments"]:
        source = source_dir / item["filename"]
        if source.exists():
            shutil.copy2(source, target_dir / item["filename"])


def _page_state(record: PageRecord, rendered: Any, relative_path: str, payload: dict[str, Any]) -> Any:
    from .state import PageState

    return PageState(
        title=record.title,
        version=record.version,
        parent=record.parent,
        path=relative_path,
        note_type=rendered.note_type,
        labels=record.labels,
        body_sha256=rendered.body_sha256,
        attachments=[item["filename"] for item in payload.get("attachments", [])],
        last_rendered=now_iso(),
    )


def _archive_missing(state: SpaceState, by_id: dict[str, dict[str, Any]], config: SpaceConfig) -> list[str]:
    archived: list[str] = []
    for page_id in [pid for pid in state.pages if pid not in by_id]:
        page = state.pages.pop(page_id)
        destination = archive_note(config.vault, config, page.path)
        state.archived[page_id] = {
            "title": page.title,
            "path": destination or page.path,
            "archived_at": now_iso(),
        }
        archived.append(destination or page.path)
    return archived


def _report(
    space: str,
    created: int,
    updated: int,
    skipped: int,
    moved: list[tuple[str, str]],
    archived: list[str],
    needs_agent: list[str],
    lossy: list[str],
) -> str:
    lines = [
        f"{space}: {created} created, {updated} updated, {skipped} unchanged, "
        f"{len(moved)} moved, {len(archived)} archived"
    ]
    for old, new in moved:
        lines.append(f"  moved    {old} → {new}")
    for path in archived:
        lines.append(f"  archived {path}")
    if needs_agent:
        lines.append(f"  {len(needs_agent)} page(s) matched no note-type rule — the agent must classify:")
        lines.extend(f"    {path}" for path in needs_agent[:20])
    if lossy:
        lines.append(f"  {len(lossy)} page(s) lost fidelity (see state file `unconvertible`):")
        lines.extend(f"    {path}" for path in lossy[:20])
    return "\n".join(lines)


def _append_sync_log(config: SpaceConfig, report: str) -> None:
    log = config.vault / "Sync Log.md"
    header = "---\ntags:\n  - confluence\n  - sync-log\n---\n\n# Sync Log\n\n"
    if not log.exists():
        log.write_text(header, encoding="utf-8")
    with log.open("a", encoding="utf-8") as handle:
        handle.write(f"\n## {now_iso()}\n\n```\n{report}\n```\n")


# --- entry point -------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="confluence-sync", description=__doc__)
    parser.add_argument(
        "--project-dir",
        type=Path,
        default=None,
        help="Where config/, profiles/, state/ and .cache/ live "
        "(default: CONFLUENCE_SYNC_PROJECT from the environment, ./.env or "
        "~/.config/ai/scouting/obsidian-vault/config.json, else cwd)",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="count",
        default=0,
        help="-v progress, -vv every HTTP request and classification, -vvv timings and cursors",
    )
    parser.add_argument(
        "--base-url",
        default=None,
        help="Confluence base URL including /wiki (default: the space config, then CONFLUENCE_BASE_URL)",
    )
    # Repeated on every subcommand so `… status DOCS -vvv` works as readily as
    # `… -vvv status DOCS`. SUPPRESS means an absent flag here leaves the top-level value
    # alone instead of resetting it to 0, and a present one counts on top of it.
    verbosity = argparse.ArgumentParser(add_help=False)
    verbosity.add_argument("-v", "--verbose", action="count", default=argparse.SUPPRESS)

    sub = parser.add_subparsers(dest="command", required=True)

    profile = sub.add_parser("profile", parents=[verbosity], help="Survey a space and write profiles/<SPACE>.json")
    profile.add_argument("space")
    profile.add_argument("--sample", type=int, default=40, help="Pages to inspect in depth (default: 40)")
    profile.set_defaults(func=cmd_profile)

    status = sub.add_parser("status", parents=[verbosity], help="Show what would change, without writing anything")
    status.add_argument("space")
    status.set_defaults(func=cmd_status)

    pull = sub.add_parser("pull", parents=[verbosity], help="Fetch changed pages and attachments into .cache/")
    pull.add_argument("space")
    pull.add_argument("--limit", type=int, default=0, help="Stop after N pages (for a phased first build)")
    pull.add_argument("--full", action="store_true", help="Re-fetch every known page, not just changed ones")
    pull.set_defaults(func=cmd_pull)

    render = sub.add_parser("render", parents=[verbosity], help="Turn the cache into notes in the vault (offline)")
    render.add_argument("space")
    render.add_argument("--force", action="store_true", help="Re-render every cached page")
    render.add_argument("--rebuild-state", action="store_true", help="Rebuild the index from note frontmatter")
    render.set_defaults(func=cmd_render)

    args = parser.parse_args(argv)
    if args.project_dir is None:
        configured = lookup_setting("CONFLUENCE_SYNC_PROJECT", None, None)
        args.project_dir = Path(configured).expanduser() if configured else Path.cwd()
    configure_logging(args.verbose)
    try:
        if args.command != "render":
            args.base_url = resolve_base_url(args)
        return int(args.func(args))
    except ConfluenceError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
