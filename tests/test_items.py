import json
import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, os.pardir)
sys.path.insert(0, ROOT)

# Stub tapatalkcore before import so the module loads without tapatalk-grab
# being checked out alongside this repo in a test environment.
_stub = types.ModuleType("tapatalkcore")
_stub.discover_forums = lambda api_url, log=print: []
sys.modules.setdefault("tapatalkcore", _stub)

import tapatalk_items as I                                  # noqa: E402

API1 = "https://www.tapatalk.com/groups/boardone/mobiquo/mobiquo.php"
API2 = "https://forum.example.com/mobiquo/mobiquo.php"


def test_discover_board_items_formats_item_names(monkeypatch):
    monkeypatch.setattr(I.tapatalkcore, "discover_forums",
                        lambda api_url, log=print: [
                            {"forum_id": 100, "name": "A", "parent_id": None,
                             "is_category": False},
                            {"forum_id": 7, "name": "B", "parent_id": None,
                             "is_category": False},
                        ])
    items = I.discover_board_items(API1, delay=0)
    assert items == ["forum:%s|100" % API1, "forum:%s|7" % API1]


def test_load_boards_skips_blank_and_comment_lines(tmp_path):
    p = tmp_path / "boards.txt"
    p.write_text("# comment\n%s\n\n%s\n" % (API1, API2))
    assert I.load_boards(str(p)) == [API1, API2]


def test_state_roundtrip(tmp_path):
    state_path = str(tmp_path / "state.json")
    state = {"done_boards": [API1], "seen_items": ["forum:%s|1" % API1]}
    I.save_state(state_path, state)
    loaded = I.load_state(state_path)
    assert loaded == state


def test_main_skips_already_done_board_unless_refresh(monkeypatch, tmp_path, capsys):
    calls = []

    def fake_discover(api_url, log=print, delay=0.0):
        calls.append(api_url)
        return ["forum:%s|1" % api_url]

    monkeypatch.setattr(I, "discover_board_items", fake_discover)

    boards_path = str(tmp_path / "boards.txt")
    with open(boards_path, "w") as fh:
        fh.write("%s\n%s\n" % (API1, API2))

    out_path = str(tmp_path / "out.txt")
    state_path = str(tmp_path / "state.json")

    rc = I.main(["--boards", boards_path, "--out", out_path,
                           "--state", state_path, "--quiet"])
    assert rc == 0
    assert calls == [API1, API2]
    with open(out_path) as fh:
        first_run_lines = fh.read().splitlines()
    assert sorted(first_run_lines) == sorted(
        ["forum:%s|1" % API1, "forum:%s|1" % API2])

    # Second run: both boards already in state -> no re-walk, no new output.
    calls.clear()
    rc = I.main(["--boards", boards_path, "--out", out_path,
                           "--state", state_path, "--quiet"])
    assert rc == 0
    assert calls == []
    with open(out_path) as fh:
        assert fh.read().splitlines() == first_run_lines   # nothing appended

    # --refresh forces a re-walk even though both boards are already done.
    rc = I.main(["--boards", boards_path, "--out", out_path,
                           "--state", state_path, "--refresh", "--quiet"])
    assert rc == 0
    assert calls == [API1, API2]


def test_main_records_failed_board_without_crashing(monkeypatch, tmp_path):
    def fake_discover(api_url, log=print, delay=0.0):
        if api_url == API2:
            raise Exception("get_forum: HTTP 404")
        return ["forum:%s|1" % api_url]

    monkeypatch.setattr(I, "discover_board_items", fake_discover)

    boards_path = str(tmp_path / "boards.txt")
    with open(boards_path, "w") as fh:
        fh.write("%s\n%s\n" % (API1, API2))
    out_path = str(tmp_path / "out.txt")
    state_path = str(tmp_path / "state.json")

    rc = I.main(["--boards", boards_path, "--out", out_path,
                           "--state", state_path, "--quiet"])
    assert rc == 0
    state = I.load_state(state_path)
    assert state["done_boards"] == [API1]   # the failed board is NOT marked done
    with open(out_path) as fh:
        assert fh.read().splitlines() == ["forum:%s|1" % API1]


def test_survey_writes_nothing(monkeypatch, tmp_path):
    monkeypatch.setattr(I, "discover_board_items",
                        lambda api_url, log=print, delay=0.0: ["forum:%s|1" % api_url])
    boards_path = str(tmp_path / "boards.txt")
    with open(boards_path, "w") as fh:
        fh.write("%s\n" % API1)
    out_path = str(tmp_path / "out.txt")
    state_path = str(tmp_path / "state.json")

    rc = I.main(["--boards", boards_path, "--out", out_path,
                           "--state", state_path, "--survey", "--quiet"])
    assert rc == 0
    assert not os.path.exists(out_path)
    assert not os.path.exists(state_path)
