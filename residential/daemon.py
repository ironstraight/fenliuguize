#!/usr/bin/env python3
"""Code-layer residential pool daemon (Ethan 2026-12-30: minimize agent
dependence). Pure code loop, no agent judgment:

- sample_pool.py every 30 minutes (multi-UA mass sampling into the
  7-30 day inventory, rare HK/SG/TW retained longest);
- at 03:01 / 11:01 / 19:01 Asia/Shanghai, refresh residential.yaml:
  helper get -> gen_residential.py -> diff -> put-residential ->
  readback diff, exactly the pre-authorized scope (only that one file).
- heartbeat.json + daemon.log in this directory; the 8-hour agent cron
  is only a watchdog/reporter now (checks heartbeat + last_refresh.json,
  restarts this daemon if dead, reports counts in chat).

Started detached by the watchdog (inherits the VM egress proxy env;
a systemd unit cannot, and the proxy credential must not be written to
a unit/env file). State and inventory persist in this directory across
VM replacements; the watchdog restarts the daemon after replacement.
"""
import json, os, subprocess, sys, time
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
HELPER = os.environ.get("FENLIUGUIZE_HELPER") or os.path.expanduser(
    "~/workspace/custom-connectors/custom.github-ironstraight/bin/fenliuguize.py")
CST = timezone(timedelta(hours=8))
SAMPLE_EVERY = 1800
REFRESH_HOURS = (3, 11, 19)


def log(msg):
    line = f"{datetime.now(CST).isoformat(timespec='seconds')} {msg}"
    print(line, flush=True)
    with open(os.path.join(HERE, "daemon.log"), "a", encoding="utf-8") as f:
        f.write(line + "\n")


def heartbeat(**kw):
    data = {"pid": os.getpid(), "at": datetime.now(CST).isoformat(timespec="seconds")}
    data.update(kw)
    tmp = os.path.join(HERE, "heartbeat.json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f)
    os.replace(tmp, os.path.join(HERE, "heartbeat.json"))


def run(cmd, timeout=300):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def sample():
    r = run([sys.executable, os.path.join(HERE, "sample_pool.py")], timeout=240)
    out = (r.stdout or "").strip().splitlines()
    log(f"sample rc={r.returncode} {out[-1] if out else (r.stderr or '')[:200]}")
    return r.returncode == 0


def refresh():
    """Generate + push residential.yaml; write last_refresh.json."""
    result = {"at": datetime.now(CST).isoformat(timespec="seconds"), "ok": False}
    work = os.path.join(HERE, ".refresh-work")
    os.makedirs(work, exist_ok=True)
    cur = os.path.join(work, "residential.yaml")
    try:
        r = run([sys.executable, HELPER, "get", "residential.yaml", "--out", cur])
        if r.returncode != 0:
            raise RuntimeError(f"get failed: {(r.stderr or r.stdout)[:300]}")
        before = open(cur, encoding="utf-8").read()
        if "residential" not in before[:500].lower():
            raise RuntimeError("remote file header is not residential nodes")
        r = run([sys.executable, os.path.join(HERE, "gen_residential.py"), cur],
                timeout=600)
        result["gen_output"] = (r.stdout or "").strip().splitlines()[-1:] 
        if r.returncode != 0:
            raise RuntimeError(f"gen rc={r.returncode}: {(r.stderr or '')[:300]}")
        after = open(cur, encoding="utf-8").read()
        if after == before:
            result.update(ok=True, changed=False)
            log("refresh ok, no change")
        else:
            r = run([sys.executable, HELPER, "put-residential", "--file", cur,
                     "--message",
                     "chore: refresh VPN Gate residential nodes (US/JP/KR/HK/SG/TW + other)"])
            if r.returncode != 0:
                raise RuntimeError(f"put failed: {(r.stderr or r.stdout)[:300]}")
            result["put_output"] = (r.stdout or "").strip()[-300:]
            rb = os.path.join(work, "readback.yaml")
            r = run([sys.executable, HELPER, "get", "residential.yaml", "--out", rb])
            if r.returncode != 0 or open(rb, encoding="utf-8").read() != after:
                raise RuntimeError("readback diff mismatch")
            result.update(ok=True, changed=True)
            log(f"refresh ok, pushed+readback verified {result['gen_output']}")
    except Exception as e:
        result["error"] = repr(e)[:500]
        log(f"refresh FAILED {result['error']}")
    with open(os.path.join(HERE, "last_refresh.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False)
    return result["ok"]


def next_refresh(now):
    for h in REFRESH_HOURS:
        t = now.replace(hour=h, minute=1, second=0, microsecond=0)
        if t > now:
            return t
    return (now + timedelta(days=1)).replace(hour=REFRESH_HOURS[0], minute=1,
                                             second=0, microsecond=0)


def main():
    log("daemon start")
    heartbeat(state="start")
    sample()
    next_sample = time.time() + SAMPLE_EVERY
    nxt = next_refresh(datetime.now(CST))
    log(f"next refresh {nxt.isoformat(timespec='seconds')}")
    while True:
        now = datetime.now(CST)
        if now >= nxt:
            refresh()
            nxt = next_refresh(datetime.now(CST))
            log(f"next refresh {nxt.isoformat(timespec='seconds')}")
        if time.time() >= next_sample:
            sample()
            next_sample = time.time() + SAMPLE_EVERY
        heartbeat(state="running", next_refresh=nxt.isoformat(timespec="seconds"))
        time.sleep(20)


if __name__ == "__main__":
    main()
