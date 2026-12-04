# agyswap

Switch between several Google accounts in the Antigravity CLI (`agy`), the way `cswap` does for Claude Code.
One Python 3 file. Standard library only.

## Install

```sh
ln -s "$PWD/agyswap.py" ~/.local/bin/agyswap
```

## Use

```sh
agy                       # log in to a Google account once (interactive)
agyswap add 1             # save that login as slot 1; repeat with another account and slot 2, 3, ...
agyswap list              # slots, each shown as [email] plus a short id
agyswap run 2 -- -p "reply with ok" --model gemini-4-hydrogen-low   # run agy as slot 2
agyswap switch 2          # make slot 2 the global login (the current one is backed up first)
agyswap remove 2          # delete slot 2 (never touches the global login)
```

## How it works

- `agy` keeps its login in one file: `~/.gemini/antigravity-cli/antigravity-oauth-token`.
- `agy` reads everything from `$HOME`, so `run` sets `HOME` to `~/.agyswap/<n>/home`, which holds only that slot's
  token. The global login is never touched, so runs on different slots can go at the same time.
- Saved logins live in `~/.agyswap/` (folder 0700, files 0600). Set `AGYSWAP_DIR` to move it.
- `add`, `switch` and `remove` take a lock, `~/.agyswap/lock`.
- Tokens are never printed. Emails show as `[email]` plus a short hash.

## Limits

- `agy` exposes no usage or quota, so `list` can't show it.
- A saved login is a refreshable Google token. If Google ends the session, log in again with `agy` and re-run
  `agyswap add <n>`.

## Test

```sh
python3 -m pytest -q
```
