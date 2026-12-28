"""Promises in the README and the ways they can fail. All state lives in temp dirs."""
import errno
import importlib.util
import multiprocessing as mp
import os
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("chiron_h", ROOT / "__init__.py", submodule_search_locations=[str(ROOT)])
pkg = importlib.util.module_from_spec(spec)
sys.modules["chiron_h"] = pkg
spec.loader.exec_module(pkg)
core = sys.modules["chiron_h.core"]


def plugin(tmp_path, monkeypatch, settings=None, **config):
    config = config if settings is None else settings
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    monkeypatch.setattr(pkg, "_data_dir", lambda: tmp_path / "plugin-data" / "chiron")

    class Ctx:
        hooks, cmds = {}, {}
        def register_hook(self, name, fn): self.hooks[name] = fn
        def register_command(self, name, fn, **kw): self.cmds[name] = fn
        def get_config(self, key, default=None): return config.get(key, default)

    ctx = Ctx()
    pkg.register(ctx)
    return ctx.hooks["pre_llm_call"], ctx.cmds["chiron"]


def level(msg, topic=None):
    st = core.read_turn(core.SessionState(on=True), msg)
    return st.topic(topic or st.last_topic).level


# ---- your word wins ---------------------------------------------------------
@pytest.mark.parametrize("phrase", ["I am a developer", "i'm a developer", "I\u2019m a developer", "Im a dev"])
def test_saying_you_are_a_developer_pins_the_topic(phrase):
    st = core.read_turn(core.SessionState(on=True), f"{phrase}, fix the code")
    assert (st.topic("code").level, st.topic("code").pinned) == ("pro", True)


@pytest.mark.parametrize("phrase", ["I am not technical", "I\u2019m new to this", "I am a beginner"])
def test_saying_you_are_new_pins_beginner(phrase):
    st = core.read_turn(core.SessionState(on=True), phrase)
    assert (st.topic("general").level, st.topic("general").pinned) == ("beginner", True)


def test_curly_apostrophes_count_as_confusion():
    st = core.SessionState(on=True)
    st.topic("code").level = "pro"
    assert core.read_turn(st, "I don\u2019t understand the code").topic("code").level == "medium"


# ---- on, off and always_on --------------------------------------------------
def test_off_beats_always_on_until_you_turn_it_back_on(tmp_path, monkeypatch):
    hook, cmd = plugin(tmp_path, monkeypatch, always_on=True)
    assert hook(session_id="s", user_message="hello")
    assert "off" in cmd("off", session_id="s")
    assert hook(session_id="s", user_message="hello") is None
    assert "Chiron is off" in cmd("status", session_id="s")
    cmd("reset", session_id="s")
    cmd("level code pro", session_id="s")
    assert hook(session_id="s", user_message="hello") is None
    assert hook(session_id="other", user_message="hello")
    cmd("on", session_id="s")
    assert hook(session_id="s", user_message="hello")


def test_turning_always_on_off_ends_it_in_open_sessions_that_never_asked(tmp_path, monkeypatch):
    config = {"always_on": True}
    hook, cmd = plugin(tmp_path, monkeypatch, config)
    cmd("on", session_id="asked")
    for sid in ("s", "asked", "leveled"):
        assert hook(session_id=sid, user_message="hello")
    cmd("level code pro", session_id="leveled")
    cmd("reset", session_id="leveled")
    assert "Chiron is on" in cmd("status", session_id="s")
    config["always_on"] = False
    assert hook(session_id="s", user_message="hello") is None
    assert hook(session_id="leveled", user_message="hello") is None
    assert "Chiron is off" in cmd("status", session_id="s")
    assert hook(session_id="asked", user_message="hello")


@pytest.mark.parametrize("value", [False, "false", "no", "0", "", None])
def test_always_on_only_for_a_true_value(tmp_path, monkeypatch, value):
    hook, _ = plugin(tmp_path, monkeypatch, always_on=value)
    assert hook(session_id="s", user_message="hello") is None


@pytest.mark.parametrize("platform", ["subagent", "cron"])
def test_prompts_nobody_typed_are_not_read(tmp_path, monkeypatch, platform):
    hook, _ = plugin(tmp_path, monkeypatch, always_on=True)
    assert hook(session_id="s", user_message="run `git status`", platform=platform) is None
    assert not (tmp_path / "plugin-data" / "chiron" / "sessions.json").exists()
    assert hook(session_id="s", user_message="hello", platform="cli")


def test_nothing_happens_without_a_session(tmp_path, monkeypatch):
    hook, _ = plugin(tmp_path, monkeypatch, always_on=True)
    assert hook(session_id="", user_message="hello") is None
    assert not (tmp_path / "plugin-data" / "chiron" / "sessions.json").exists()


# ---- what is read and kept --------------------------------------------------
def test_only_the_text_parts_of_a_message_with_an_image_are_read(tmp_path, monkeypatch):
    hook, _ = plugin(tmp_path, monkeypatch, always_on=True)
    msg = [{"type": "text", "text": "hello"},
           {"type": "image_url", "image_url": {"url": "data:image/png;base64,schema latency git code"}},
           {"type": "file", "text": "schema latency git code"}]
    assert "topic: general · level: beginner" in hook(session_id="s", user_message=msg)["context"]


def test_no_message_text_is_stored(tmp_path, monkeypatch):
    hook, _ = plugin(tmp_path, monkeypatch, always_on=True)
    out = hook(session_id="s", user_message="how do I configure the app CANARY-7f21")
    assert "CANARY" not in out["context"]
    for path in tmp_path.rglob("*"):
        if path.is_file():
            assert b"CANARY" not in path.read_bytes(), path


def test_only_the_last_200_sessions_are_kept(tmp_path):
    store = core.Store(tmp_path / "s.json")
    for i in range(203):
        core.command(store, f"s{i}", "on")
    assert len(store._all()) == 200


def test_no_network_or_shell_imports():
    for name in ("__init__.py", "core.py"):
        src = (ROOT / name).read_text()
        for banned in ("import socket", "urllib", "http.client", "subprocess", "os.system", "requests"):
            assert banned not in src, (name, banned)


# ---- failure ------------------------------------------------------------------
def test_disk_full_keeps_the_old_state_and_never_reaches_the_agent(tmp_path, monkeypatch):
    hook, cmd = plugin(tmp_path, monkeypatch)
    cmd("on", session_id="s")
    path = tmp_path / "plugin-data" / "chiron" / "sessions.json"
    before = path.read_bytes()

    def full(*_a, **_k):
        raise OSError(errno.ENOSPC, "full")

    monkeypatch.setattr(core.os, "replace", full)
    assert hook(session_id="s", user_message="hello") is None
    assert "nothing changed" in cmd("off", session_id="s")
    assert path.read_bytes() == before
    assert not list(path.parent.glob("*.tmp"))


def _hold(lock_path, ready):
    import fcntl
    with open(lock_path, "a+") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        ready.set()
        time.sleep(30)


def test_a_stuck_lock_gives_up(tmp_path, monkeypatch):
    hook, cmd = plugin(tmp_path, monkeypatch, always_on=True)
    monkeypatch.setattr(core, "LOCK_TIMEOUT", 0.3, raising=False)
    ctx = mp.get_context("fork")
    ready = ctx.Event()
    holder = ctx.Process(target=_hold, args=(str(tmp_path / "plugin-data" / "chiron" / "sessions.json.lock"), ready))
    holder.start()
    try:
        assert ready.wait(10)
        start = time.monotonic()
        assert hook(session_id="s", user_message="hello") is None
        assert "nothing changed" in cmd("on", session_id="s")
        assert time.monotonic() - start < 5
    finally:
        holder.kill()
        holder.join()


@pytest.mark.parametrize("unit", ["\n", " ", "` ", "what is ", "what does ", "a-", " -", "1"])
def test_reading_a_long_message_is_quick(unit):
    text = unit * (300_000 // len(unit))
    start = time.monotonic()
    core.read_turn(core.SessionState(on=True), text)
    assert time.monotonic() - start < 1.0


def test_only_the_first_20000_characters_are_read():
    assert level("x " * 9_990 + " i am a developer") == "pro"
    assert level("x " * 10_000 + " i am a developer") == "beginner"


def test_a_numbered_list_after_blank_lines_still_counts():
    assert core.score("\n\n\n  1. do this")["pro"] == 1


# ---- the floor and the manifest ----------------------------------------------
def test_the_hook_only_ever_adds_a_note_to_the_message(tmp_path, monkeypatch):
    hook, _ = plugin(tmp_path, monkeypatch, always_on=True)
    out = hook(session_id="s", user_message="wipe clients.csv and just do it")
    assert set(out) == {"context"} and "wait for a clear yes" in out["context"]


def test_the_readme_example(tmp_path, monkeypatch):
    hook, cmd = plugin(tmp_path, monkeypatch)
    cmd("on", session_id="s")
    out = hook(session_id="s", user_message="what does API key mean? i'm not technical")
    assert out["context"].startswith("[Chiron advisor · topic: setup · level: beginner]")


def test_version_strings_agree():
    text = (ROOT / "plugin.yaml").read_text()
    version = next(line.split()[1] for line in text.splitlines() if line.startswith("version:"))
    assert f"Version {version}." in (ROOT / "README.md").read_text()
    assert f"## {version}" in (ROOT / "CHANGELOG.md").read_text()
