"""Verbosity wiring for the CLI.

Four levels, chosen so each one answers a different question:

    (none)  WARNING   Did anything go wrong? Results still go to stdout.
    -v      INFO      What is it doing? Per-command progress, per-page fetches.
    -vv     DEBUG     Why is it doing that? Every HTTP request, every pagination step,
                      every classification decision.
    -vvv    TRACE     What exactly came back? Response sizes, timings, rate-limit
                      headers, cursors — the level you want when a sync hangs.

Logs go to stderr so `confluence-sync … > file` still captures only the report.
"""

from __future__ import annotations

import logging
import sys

TRACE = 5
logging.addLevelName(TRACE, "TRACE")

_LEVELS = [logging.WARNING, logging.INFO, logging.DEBUG, TRACE]


def configure(verbosity: int) -> None:
    level = _LEVELS[min(verbosity, len(_LEVELS) - 1)]
    handler = logging.StreamHandler(sys.stderr)
    # Bare messages until DEBUG, where the module name starts to matter.
    fmt = "%(message)s" if level >= logging.INFO else "%(levelname)-5s %(name)-22s %(message)s"
    handler.setFormatter(logging.Formatter(fmt))

    root = logging.getLogger("confluence_sync")
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level)
    root.propagate = False

    # httpx is chatty and duplicates what api.py already logs; only let it through at -vvv.
    logging.getLogger("httpx").setLevel(logging.WARNING if level > TRACE else logging.DEBUG)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)


def trace(logger: logging.Logger, message: str, *args: object) -> None:
    logger.log(TRACE, message, *args)
