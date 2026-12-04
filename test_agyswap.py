"""scripts/orchestrator/agyswap.py: slot paths, permissions, email masking, lock (no real login needed)."""
from __future__ import annotations

import base64
import json
import stat

import pytest

import agyswap as a


def jwt(email):
    p = base64.urlsafe_b64encode(json.dumps({"email": email}).encode()).decode().rstrip("=")
    return f"x.{p}.y"


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("AGYSWAP_DIR", str(tmp_path / "sw"))
    monkeypatch.setattr(a.Path, "home", lambda: tmp_path / "home")
    g = a.global_token()
    g.parent.mkdir(parents=True)
    g.write_text(json.dumps({"id_token": jwt("me@example.com"), "token": {}}))
    return tmp_path


def test_mask_hides_address():
    m = a.mask_email("me@example.com")
    assert "me" not in m.replace("[email]", "") and "@" not in m and m.startswith("[email]")


def test_add_stores_private_slot_and_switch_backs_up(env):
    a.cmd_add(1)
    mode = lambda p: stat.S_IMODE(p.stat().st_mode)
    assert mode(a.base()) == 0o700 and mode(a.slot_token(1)) == 0o600 and mode(a.slot_home(1)) == 0o700
    assert a.slots() == [1]
    a.global_token().write_text(json.dumps({"id_token": jwt("other@example.com")}))
    a.cmd_switch(1)
    assert a.identity(a.global_token()) == a.identity(a.slot_token(1))
    assert len(list((a.base() / "backup").iterdir())) == 1


def test_lock_is_exclusive(env):
    import fcntl
    with a.lock():
        f = open(a.base() / "lock", "w")
        with pytest.raises(BlockingIOError):
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        f.close()


def test_list_label_survives_token_rewrite(env):
    a.cmd_add(1)
    want = a.identity(a.slot_token(1))
    a.slot_token(1).write_text(json.dumps({"token": {}}))  # agy rewrote it without id_token
    assert a.slot_identity(1) == want
    assert stat.S_IMODE((a.base() / "1" / "label.json").stat().st_mode) == 0o600
