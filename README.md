# tapatalk-items

The seeder half of a two-stage ArchiveTeam-style project for
Tapatalk-enabled forums.
[`tapatalk-grab`](https://github.com/snavorious/tapatalk-grab)'s
`pipeline.py` is stage two: it consumes `forum:<api_url>|<forum_id>` items
a tracker hands it. This is stage one.

## Why this, why now

See `tapatalk-grab`'s own README for the full story: Tapatalk's HTML site
is Cloudflare-walled (confirmed live, and confirmed against the Internet
Archive's own capture history getting 403 on most attempts throughout
2025-2026), but the mobile XML-RPC API every Tapatalk app depends on is
not. `tapatalk-grab` archives via that API directly; this seeder supplies
the sub-forum ids it needs.

## Discovery vector -- and why it's different from this family's other seeders

Unlike `kci-items`/`scienceon-items`/`bibbase-items`, there is **no single
authoritative directory of every Tapatalk-enabled forum** -- Tapatalk is a
plugin/platform used by an unknown number of independently operated
boards, both self-hosted (`<forum-domain>/mobiquo/mobiquo.php`) and hosted
on Tapatalk Groups (`tapatalk.com/groups/<slug>/mobiquo/mobiquo.php`).
This seeder therefore takes a manually curated list of board API URLs as
**input** (`--boards boards.txt`, one per line) -- which boards to archive
is an operator/community decision, not something this script can discover
on its own -- and, for each, calls the board's own `get_forum` live to
discover its real sub-forum tree, which genuinely does need walking (a
board's forum structure is not something an operator can list by hand
reliably).

```
python3 tapatalk_items.py --boards boards.txt --survey
python3 tapatalk_items.py --boards boards.txt --out items.txt --state state.json
```

`--state` tracks which boards have already been walked (`done_boards`)
and which items have already been seen (`seen_items`), so a re-run only
re-walks boards not already recorded, emitting nothing already seeded. A
board whose `get_forum` call fails (a dead URL, or a non-Tapatalk URL
mistakenly listed) is reported and skipped, **not** marked done, so a
transient failure doesn't permanently drop it -- the next run retries it
automatically. Pass `--refresh` to force every listed board to be
re-walked regardless of state (e.g. to pick up new sub-forums an operator
added since the last run).

## What this is not

A crawler that discovers which forums on the internet run Tapatalk --
that's not something this script attempts, and claiming it did would be
dishonest about its actual scope. `boards.txt` is operator-supplied.

## Deployment

Needs `tapatalkcore.py` importable -- run from beside a checked-out
`tapatalk-grab` (the default `../tapatalk-grab` is added to `sys.path`
automatically), or set `PYTHONPATH` yourself.
