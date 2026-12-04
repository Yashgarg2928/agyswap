#!/usr/bin/env python3
"""agyswap: cswap for Google Antigravity (agy CLI). Python 3 stdlib only.

  agyswap add <n>            save the current agy login as slot n
  agyswap list               slots with masked identity (quota is not readable by agy)
  agyswap switch <n>         make slot n the global login (current one is backed up first)
  agyswap run <n> -- <args>  run agy as slot n, e.g. agyswap run 1 -- -p "hi" --model gemini-4-hydrogen-low
  agyswap remove <n>         delete slot n (never touches the global login)

How agy stores the login: ~/.gemini/antigravity-cli/antigravity-oauth-token (JSON, 0600). There is no
config-dir variable, but agy resolves everything from $HOME, so `run` is TRULY ISOLATED: it sets HOME to
~/.agyswap/<n>/home (holding only that slot's token) and never touches the global login, so runs on
different slots can go in parallel. Only add/switch/remove take a lock (~/.agyswap/lock).
Storage: ~/.agyswap/ (0700), files 0600; set AGYSWAP_DIR to move it (tests). First login per account:
`agy` interactively, then `agyswap add <n>`. Never prints tokens; emails are shown as [email]+short id.
"""
from __future__ import annotations

import base64
import fcntl
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

TOKEN_REL = Path(".gemini/antigravity-cli/antigravity-oauth-token")


def base() -> Path:
    d = Path(os.environ.get("AGYSWAP_DIR") or Path.home() / ".agyswap")
    d.mkdir(mode=0o700, parents=True, exist_ok=True)
    d.chmod(0o700)
    return d


def slot_home(n: int) -> Path:
    return base() / str(n) / "home"


def slot_token(n: int) -> Path:
    return slot_home(n) / TOKEN_REL


def global_token() -> Path:
    return Path.home() / TOKEN_REL


def put(src: Path, dst: Path) -> None:
    for p in reversed(dst.parents):  # 0700 dirs below base
        if str(p).startswith(str(base())) and not p.exists():
            p.mkdir(mode=0o700)
    shutil.copyfile(src, dst)
    dst.chmod(0o600)


def mask_email(email: str) -> str:
    """[email] plus a 6-char id so slots stay tellable apart without showing the address."""
    return f"[email] #{hashlib.sha256(email.lower().encode()).hexdigest()[:6]}" if email else "[email] #unknown"


def identity(token_file: Path) -> str:
    try:
        seg = json.loads(token_file.read_text())["id_token"].split(".")[1]
        email = json.loads(base64.urlsafe_b64decode(seg + "=" * (-len(seg) % 4))).get("email", "")
    except Exception:
        return "[email] #unreadable"
    return mask_email(email)


class lock:
    def __enter__(self):
        self.f = open(base() / "lock", "w")
        fcntl.flock(self.f, fcntl.LOCK_EX)

    def __exit__(self, *a):
        fcntl.flock(self.f, fcntl.LOCK_UN)
        self.f.close()


def slot_identity(n: int) -> str:
    """Token identity, else the label saved at add time (agy rewrites the slot token without an id_token)."""
    ident = identity(slot_token(n))
    label = base() / str(n) / "label.json"
    if "unreadable" in ident and label.exists():
        return json.loads(label.read_text())["label"]
    return ident


def slots() -> list[int]:
    return sorted(int(p.name) for p in base().iterdir() if p.name.isdigit() and (p / "home" / TOKEN_REL).exists())


def need(n: int) -> None:
    if not slot_token(n).exists():
        sys.exit(f"slot {n} is empty (run `agyswap add {n}` after logging in)")


def cmd_add(n: int) -> None:
    if not global_token().exists():
        sys.exit("nobody is logged in to agy: run `agy` once and sign in, then add")
    with lock():
        put(global_token(), slot_token(n))
        lab = base() / str(n) / "label.json"
        lab.write_text(json.dumps({"label": identity(slot_token(n))}))
        lab.chmod(0o600)
    print(f"slot {n} saved: {identity(slot_token(n))}")


def cmd_list() -> None:
    cur = identity(global_token()) if global_token().exists() else "(none)"
    print(f"current: {cur}\nquota: not readable (agy exposes none)")
    for n in slots():
        mark = "*" if slot_identity(n) == cur else " "
        print(f"{mark} {n}  {slot_identity(n)}")


def cmd_switch(n: int) -> None:
    need(n)
    with lock():
        if global_token().exists():
            bk = base() / "backup" / f"token-{time.strftime('%Y%m%d-%H%M%S')}"
            put(global_token(), bk)
        put(slot_token(n), global_token())
    print(f"global agy login is now slot {n}: {identity(global_token())}")


def cmd_run(n: int, args: list[str]) -> int:
    need(n)
    exe = shutil.which("agy") or str(Path.home() / ".local/bin/agy")  # resolve before HOME changes
    env = {**os.environ, "HOME": str(slot_home(n))}
    return subprocess.call([exe, *args], env=env)


def cmd_remove(n: int) -> None:
    need(n)
    with lock():
        shutil.rmtree(base() / str(n))
    print(f"slot {n} removed")


def main(a: list[str]) -> int:
    try:
        if a and a[0] == "list":
            cmd_list()
        elif len(a) == 2 and a[0] in ("add", "switch", "remove"):
            {"add": cmd_add, "switch": cmd_switch, "remove": cmd_remove}[a[0]](int(a[1]))
        elif len(a) >= 2 and a[0] == "run":
            rest = a[2:]
            return cmd_run(int(a[1]), rest[1:] if rest[:1] == ["--"] else rest)
        else:
            print(__doc__)
            return 2
    except ValueError:
        sys.exit("slot must be a number")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
