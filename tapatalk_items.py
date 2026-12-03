#!/usr/bin/env python3
"""tapatalk_items.py - the seeder half of a two-stage ArchiveTeam project.

`tapatalk-grab`'s `pipeline.py` is stage two: it consumes
`forum:<api_url>|<forum_id>` items a tracker hands it. This is stage one.

Discovery vector: unlike kci-items/scienceon-items/bibbase-items, there is
no single authoritative directory of every Tapatalk-enabled forum --
Tapatalk is a plugin/platform used by an unknown number of independently
operated boards, both self-hosted (`<forum-domain>/mobiquo/mobiquo.php`)
and hosted on Tapatalk Groups (`tapatalk.com/groups/<slug>/mobiquo/
mobiquo.php`). This seeder therefore takes a manually-curated list of board
API URLs as INPUT (one per line, `--boards boards.txt`) and, for each,
calls the board's own `get_forum` to discover its real sub-forum ids --
the one part that genuinely needs walking live (a board's forum tree is
not something an operator can list by hand).

Item names are emitted in the format `grab/pipeline.py`'s `ResolveItem`
accepts, so the two halves are guaranteed to agree (tested by
tests/test_items.py):

    forum:<api_url>|<forum_id>

Examples:
  # survey only: report how many sub-forums each listed board has, write
  # nothing
  python3 tapatalk_items.py --boards boards.txt --survey

  # produce an item list (resumable via --state: a re-run only re-walks
  # boards not already recorded in a prior run, unless --refresh is given)
  python3 tapatalk_items.py --boards boards.txt --out items.txt --state state.json
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
GRAB_DIR = os.path.join(HERE, os.pardir, "tapatalk-grab")
if os.path.isdir(GRAB_DIR):
    sys.path.insert(0, GRAB_DIR)
try:
    import tapatalkcore
except ImportError:
    tapatalkcore = None


def load_state(path):
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    return {"done_boards": [], "seen_items": []}


def save_state(path, state):
    if not path:
        return
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(state, fh)
    os.replace(tmp, path)


def load_boards(path):
    boards = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line and not line.startswith("#"):
                boards.append(line)
    return boards


def discover_board_items(api_url, log=print, delay=0.0):
    """One board's non-category forum ids, as `forum:<api_url>|<id>` item
    names. Raises on a board that genuinely cannot be reached/parsed (a
    truly dead or non-Tapatalk URL); callers decide whether to skip it."""
    forums = tapatalkcore.discover_forums(api_url, log=log)
    time.sleep(delay)
    return ["forum:%s|%d" % (api_url, f["forum_id"]) for f in forums]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--boards", required=True,
                    help="path to a text file of board api_urls, one per line "
                         "(lines starting with # are comments)")
    ap.add_argument("--out", help="append newly discovered item names here")
    ap.add_argument("--state", help="JSON state file for resumability")
    ap.add_argument("--refresh", action="store_true",
                    help="re-walk every board even if already in --state")
    ap.add_argument("--delay", type=float, default=1.0,
                    help="seconds to sleep after each board's get_forum call")
    ap.add_argument("--survey", action="store_true",
                    help="report counts only, write nothing")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    if tapatalkcore is None:
        print("error: could not import tapatalkcore -- run from beside a "
              "checked-out tapatalk-grab, or set PYTHONPATH", file=sys.stderr)
        return 1

    def log(msg):
        if not args.quiet:
            print(msg)

    boards = load_boards(args.boards)
    state = load_state(args.state) if not args.survey else \
        {"done_boards": [], "seen_items": []}
    done = set(state["done_boards"])
    seen = set(state["seen_items"])

    new_items = []
    total_forums = 0
    failed_boards = []
    for api_url in boards:
        if not args.refresh and api_url in done:
            log("skip (already done): %s" % api_url)
            continue
        log("walking %s" % api_url)
        try:
            items = discover_board_items(api_url, log=log, delay=args.delay)
        except Exception as exc:
            log("  FAILED: %s: %s" % (api_url, exc))
            failed_boards.append((api_url, str(exc)))
            continue
        total_forums += len(items)
        fresh = [i for i in items if i not in seen]
        seen.update(items)
        new_items.extend(fresh)
        done.add(api_url)
        log("  %d sub-forum(s), %d new" % (len(items), len(fresh)))

    log("boards walked: %d/%d (%d failed)"
        % (len(boards) - len(failed_boards), len(boards), len(failed_boards)))
    log("total sub-forums seen this run: %d; new items: %d"
        % (total_forums, len(new_items)))
    for api_url, why in failed_boards:
        log("  failed: %s (%s)" % (api_url, why))

    if args.survey:
        return 0

    if args.out and new_items:
        with open(args.out, "a", encoding="utf-8") as fh:
            for item in new_items:
                fh.write(item + "\n")

    state["done_boards"] = sorted(done)
    state["seen_items"] = sorted(seen)
    save_state(args.state, state)
    return 0


if __name__ == "__main__":
    sys.exit(main())
