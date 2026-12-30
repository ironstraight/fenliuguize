#!/usr/bin/env python3
"""Hourly VPN Gate pool sampler (Ethan 2026-12-30).

The VPN Gate API returns a rotating subset per request; rare countries
(HK/SG/TW and non-six countries) only surface in some subsets. Sampling
hourly and keeping a 7-day inventory catches those sightings between the
8-hour generation runs, the same way CMToolbox/WARP.yaml keeps a KV
inventory merged with each fresh pull. Relaxed entry like theirs: TCP +
complete ca/cert/key only, no speed/session threshold.

Inventory: pool_inventory.json beside this script, local only (contains
volunteer OpenVPN configs; never push or print it). Generation merges it
with the live API rows, deduped by IP, live row wins.
"""
import base64, csv, io, json, os, re, sys, urllib.request
from datetime import datetime, timedelta, timezone

API = "http://www.vpngate.net/api/iphone/"
HERE = os.path.dirname(os.path.abspath(__file__))
INV_PATH = os.path.join(HERE, "pool_inventory.json")
RETAIN_DAYS = {"HK": 30, "SG": 30, "TW": 30, "US": 14}  # default 7
PER_CC_CAP = {"HK": 32, "SG": 32, "TW": 32, "US": 24}  # default 16
# The API subset is keyed partly by User-Agent (verified 2026-12-30:
# browser-like and curl-like UAs return almost disjoint ~97-row subsets).
# Pulling several UA families per run is the mass-sampling tactic that
# surfaces rare countries; dedupe by IP in the inventory.
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
    "curl/8.0",
    "Mozilla/5.0 (compatible; Sampler/3.0)",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X)",
]


def parse_ovpn(text):
    d = {}
    for tag in ("ca", "cert", "key"):
        m = re.search(rf"<{tag}>\s*(.*?)\s*</{tag}>", text, re.S)
        if m:
            d[tag] = m.group(1).strip()
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("remote "):
            p = line.split()
            if len(p) >= 3:
                d["server"], d["port"] = p[1], p[2]
        elif line.startswith("proto "):
            d["proto"] = line.split()[1]
    return d


def fetch_rows():
    merged = {}
    failures = 0
    for ua in USER_AGENTS:
        try:
            req = urllib.request.Request(API, headers={"User-Agent": ua})
            with urllib.request.urlopen(req, timeout=30) as resp:
                raw = resp.read().decode("utf-8", "replace")
        except Exception:
            failures += 1
            continue
        lines = [l for l in raw.splitlines() if not l.startswith("*")]
        for r in csv.DictReader(io.StringIO("\n".join(lines))):
            merged[r.get("IP", "")] = r
    if failures == len(USER_AGENTS):
        raise RuntimeError("all UA pulls failed")
    return list(merged.values())


def main():
    now = datetime.now(timezone.utc)
    try:
        rows = fetch_rows()
    except Exception as e:
        print(f"sample failed: {e!r}")
        return 1
    inv = {}
    if os.path.exists(INV_PATH):
        try:
            inv = json.load(open(INV_PATH, encoding="utf-8"))
        except (ValueError, OSError):
            inv = {}
    before = {ip: v.get("cc") for ip, v in inv.items()}
    added = {}
    for r in rows:
        cc = (r.get("CountryShort") or "").strip().upper()
        ip = (r.get("IP") or "").strip()
        if not cc or not ip or not r.get("OpenVPN_ConfigData_Base64"):
            continue
        try:
            cfg = base64.b64decode(r["OpenVPN_ConfigData_Base64"]).decode("utf-8", "replace")
        except Exception:
            continue
        d = parse_ovpn(cfg)
        proto = (d.get("proto") or "").lower()
        if not proto.startswith("tcp"):
            continue
        if not all(k in d for k in ("server", "port", "ca", "cert", "key")):
            continue
        entry = {
            "cc": cc,
            "first_seen": inv.get(ip, {}).get("first_seen", now.isoformat()),
            "last_seen": now.isoformat(),
            "speed": int(r.get("Speed") or 0) // 1_000_000,
            "sess": int(r.get("NumVpnSessions") or 0),
            "score": int(r.get("Score") or 0),
            "hostname": r.get("HostName") or "",
            "config_b64": r["OpenVPN_ConfigData_Base64"],
        }
        if ip not in inv:
            added[cc] = added.get(cc, 0) + 1
        inv[ip] = entry
    # Prune stale, then cap per country by recency then effective speed.
    inv = {ip: v for ip, v in inv.items()
           if now - datetime.fromisoformat(v["last_seen"])
           <= timedelta(days=RETAIN_DAYS.get(v["cc"], 7))}
    by_cc = {}
    for ip, v in inv.items():
        by_cc.setdefault(v["cc"], []).append((ip, v))
    kept = {}
    for cc, items in by_cc.items():
        items.sort(key=lambda kv: (kv[1]["last_seen"],
                                   kv[1]["speed"] / (1 + kv[1]["sess"] / 30)),
                   reverse=True)
        for ip, v in items[:PER_CC_CAP.get(cc, 16)]:
            kept[ip] = v
    tmp = INV_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(kept, f)
    os.replace(tmp, INV_PATH)
    counts = {}
    for v in kept.values():
        counts[v["cc"]] = counts.get(v["cc"], 0) + 1
    rare_new = {cc: n for cc, n in added.items() if cc in ("HK", "SG", "TW")}
    print("sampled", len(rows), "rows | inventory",
          " ".join(f"{cc}={counts[cc]}" for cc in sorted(counts)),
          "| new", added or "-", "| rare_new", rare_new or "-")
    return 0


if __name__ == "__main__":
    sys.exit(main())
