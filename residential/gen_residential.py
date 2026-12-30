#!/usr/bin/env python3
"""Generate Mihomo proxy-provider payload of VPN Gate residential OpenVPN nodes.

Countries: US/JP/KR/HK/SG/TW (Ethan 2026-12-18; HK/SG/TW pools are
small/intermittent, groups are pre-built and nodes auto-included when present).
Selection: TCP preferred, sessions<=30 tier first, then speed desc.
Sticky: nodes from the previous file are retained while still listed by the
API or unseen for <=24h (exit-IP stability + non-empty country groups);
new best candidates fill up to the cap. File order is speed desc so the
fallback group picks the fastest alive node first.
Premium residency (Ethan 2026-12-19): per-IP history in state.json
(seen count, consecutive misses, effective-speed average). Seen >=3 runs
with avg effective speed >=80 Mbps (JP/KR) / >=30 Mbps (others) over TCP
qualifies as premium; premium nodes keep a guaranteed pool slot (capped
per country) beyond the 24h sticky limit, ranked with 0.9^miss decay
while unseen. 15 consecutive missed runs (5 days) ends premium status;
re-qualify from scratch. A miss is weak death evidence (rotating API
subset), so 15 is residency expiry. US exception (Ethan 2026-12-22):
US volunteers are scarce and rarely reappear in the API subset, so US
premium cap is 8 (like JP/KR) and qualification is seen >=2 runs with
<=10 consecutive misses (the miss cap stops stale high-speed ghosts
from taking the slots; US volunteers appear and vanish in cohorts, so
the cap kept chasing them: 4 too strict on 2026-12-23 (fastest nodes at
5-6 misses, premium fell to 6, relaxed to 6), 6 too strict on
2026-12-28 (5 qualified nodes at 7 misses, premium fell to 5, relaxed
to 8), 8 too strict on 2026-12-29 (5 qualified nodes at 9 misses,
premium fell to 6; Ethan relaxed to 10 for a one-run buffer).
Sampler inventory (Ethan 2026-12-30): sample_pool.py runs hourly and
keeps a 7-day pool_inventory.json of relaxed-entry candidates (TCP +
complete ca/cert/key, no speed/session threshold, CMToolbox/WARP.yaml
style) so rare HK/SG/TW sightings between generation runs are not lost.
Generation merges inventory rows with live API rows deduped by IP (live
row wins); six-country selection logic is unchanged. Non-six countries
are appended as a supplementary pool (per-country cap 4, total cap 24,
country-coverage first) named "<flag> 住宅其他-<CC>-<nn>" for the
residential-other provider / 🌐 住宅其他 group; they never enter the
six designated-country pools.
Guard: aborts without writing if JP/KR end up empty or total < 10.
Output: residential.yaml (proxies: list) for fenliuguize repo.
State: state.json beside this script (ip -> last seen ISO time).
"""
import base64, csv, hashlib, io, json, os, re, sys, time, urllib.request
from datetime import datetime, timedelta, timezone

API = "http://www.vpngate.net/api/iphone/"
COUNTRIES = [("US", "🇺🇸", 16), ("JP", "🇯🇵", 24), ("KR", "🇰🇷", 24),
             ("HK", "🇭🇰", 12), ("SG", "🇸🇬", 12), ("TW", "🇨🇳", 12)]
PREMIUM_CAP = {"US": 8, "JP": 8, "KR": 8}  # others default 6
PREMIUM_MIN_SEEN = {"US": 2}  # others default 3; US sightings are rare
PREMIUM_MIN_EFF = {"JP": 80.0, "KR": 80.0}  # others default 30 (small pools)
COUNT_GAP = timedelta(hours=4)  # reruns within 4h do not recount seen/miss
PREMIUM_MAX_MISS = 15
# Qualification miss cap per country (default: PREMIUM_MAX_MISS - 1).
# US seen>=2 needs this so stale ghosts cannot take premium slots.
PREMIUM_QUALIFY_MAX_MISS = {"US": 10}
WATCH = []
MAX_SESSIONS = 30
STALE_AFTER = timedelta(hours=24)
HERE = os.path.dirname(os.path.abspath(__file__))
STATE_PATH = os.path.join(HERE, "state.json")
INVENTORY_PATH = os.path.join(HERE, "pool_inventory.json")
OTHER_PER_CC_CAP = 4
OTHER_TOTAL_CAP = 24

FETCH_ROUNDS = 6  # API returns a rotating subset per request; merge rounds

def fetch():
    merged = {}
    failures = 0
    for round_no in range(FETCH_ROUNDS):
        if round_no:
            time.sleep(2)
        raw = None
        for attempt in range(3):
            try:
                req = urllib.request.Request(API, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=30) as resp:
                    chunks = []
                    while True:
                        chunk = resp.read(65536)
                        if not chunk:
                            break
                        chunks.append(chunk)
                raw = b"".join(chunks).decode("utf-8", "replace")
                break
            except Exception:
                if attempt < 2:
                    time.sleep(3)
        if raw is None:
            failures += 1
            continue
        lines = [l for l in raw.splitlines() if not l.startswith("*")]
        for r in csv.DictReader(io.StringIO("\n".join(lines))):
            try:
                r["_mbps"] = int(r.get("Speed") or 0) // 1_000_000
                r["_sess"] = int(r.get("NumVpnSessions") or 0)
                r["_score"] = int(r.get("Score") or 0)
            except ValueError:
                continue
            old = merged.get(r["IP"])
            if old is None or eff_of(r) > eff_of(old):
                merged[r["IP"]] = r
    if failures == FETCH_ROUNDS:
        raise RuntimeError("VPN Gate API unreachable in all fetch rounds")
    return list(merged.values()), failures

def eff_of(r):
    # Inventory-only rows decay with age so fresher sightings probe first
    # in the fallback pool; live API rows have no _decay (factor 1).
    return r["_mbps"] / (1 + r["_sess"] / MAX_SESSIONS) * r.get("_decay", 1.0)

def parse_ovpn(text):
    d = {}
    for tag in ("ca", "cert", "key", "tls-auth"):
        m = re.search(rf"<{tag}>\s*(.*?)\s*</{tag}>", text, re.S)
        if m:
            d[tag] = m.group(1).strip()
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("remote "):
            p = line.split(); d["server"], d["port"] = p[1], p[2]
        elif line.startswith("proto "):
            d["proto"] = line.split()[1]
        elif line.startswith("cipher "):
            d["cipher"] = line.split()[1]
        elif line.startswith("auth "):
            d["auth"] = line.split()[1]
        elif line.startswith("key-direction"):
            d["key-direction"] = line.split()[1]
    return d

def flag_of(cc):
    if len(cc) == 2 and cc.isalpha():
        return "".join(chr(0x1F1E6 + ord(c) - 65) for c in cc.upper())
    return "🏳️"

def node_block(cc, flag, idx, r, d, name=None):
    proto = d.get("proto", "udp")
    name = name or f"{flag} 住宅{cc}-{idx:02d}"
    lines = [f'  # {cc} {r["IP"]} sess={r["_sess"]} speed={r["_mbps"]}Mbps score={r["_score"]}',
             f'  - name: "{name}"',
             "    type: openvpn",
             f"    server: {d['server']}",
             f"    port: {d['port']}",
             f"    proto: {proto}"]
    if "cipher" in d: lines.append(f"    cipher: {d['cipher']}")
    if "auth" in d: lines.append(f"    auth: {d['auth']}")
    for tag in ("ca", "cert", "key", "tls-auth"):
        if tag in d:
            lines.append(f"    {tag}: |")
            lines += ["      " + l for l in d[tag].splitlines()]
    if "key-direction" in d:
        lines.append(f'    key-direction: "{d["key-direction"]}"')
    lines.append(f"    udp: {'true' if proto == 'udp' else 'false'}")
    lines.append("    remote-dns-resolve: true")
    lines.append("    dns: [1.1.1.1]")
    return "\n".join(lines)

def parse_previous(path):
    """Return {ip: {cc, speed, block}} from an existing residential.yaml."""
    prev = {}
    if not os.path.exists(path):
        return prev
    text = open(path, encoding="utf-8").read()
    parts = re.split(r"(?m)^  # ([A-Z]{2}) (\S+) sess=(-?\d+) speed=(\d+)Mbps score=(\d+)\s*$", text)
    # parts: [head, cc, ip, sess, speed, score, block, cc, ip, ...]
    for i in range(1, len(parts) - 5, 6):
        cc, ip, sess, speed, score, block = parts[i:i + 6]
        block = block.rstrip("\n")
        if "- name:" in block:
            prev[ip] = {"cc": cc, "speed": int(speed), "sess": int(sess), "block": block}
    return prev

def load_state():
    """State v2: {ip: {cc, first, last, seen, miss, eff_avg, tcp, premium, block?}}.
    Migrates v1 {ip: last_seen_iso}."""
    if not os.path.exists(STATE_PATH):
        return {}
    try:
        raw = json.load(open(STATE_PATH, encoding="utf-8"))
    except (ValueError, OSError):
        return {}
    state = {}
    for ip, v in raw.items():
        if isinstance(v, str):
            state[ip] = {"cc": None, "first": v, "last": v, "seen": 1,
                         "miss": 0, "eff_avg": 0.0, "tcp": False, "premium": False}
        elif isinstance(v, dict):
            state[ip] = v
    return state

def inventory_rows():
    """Sampler inventory as API-shaped rows (local file, may be absent)."""
    if not os.path.exists(INVENTORY_PATH):
        return []
    try:
        inv = json.load(open(INVENTORY_PATH, encoding="utf-8"))
    except (ValueError, OSError):
        return []
    rows = []
    now = datetime.now(timezone.utc)
    for ip, v in inv.items():
        if not isinstance(v, dict) or not v.get("config_b64"):
            continue
        try:
            age_days = max(0.0, (now - datetime.fromisoformat(v["last_seen"])).total_seconds() / 86400)
        except Exception:
            age_days = 7.0
        rows.append({"IP": ip, "CountryShort": v.get("cc", ""),
                     "_decay": 0.9 ** age_days,
                     "OpenVPN_ConfigData_Base64": v["config_b64"],
                     "_mbps": int(v.get("speed", 0)),
                     "_sess": int(v.get("sess", 0)),
                     "_score": int(v.get("score", 0)),
                     "_inventory": True})
    return rows

def main(out_path):
    now = datetime.now(timezone.utc)
    rows, fetch_failures = fetch()
    live_ips = {r["IP"] for r in rows}
    rows = rows + [r for r in inventory_rows() if r["IP"] not in live_ips]
    state = load_state()
    prev = parse_previous(out_path)
    by_ip = {r["IP"]: r for r in rows}
    target = {cc for cc, _, _ in COUNTRIES}
    meta = state.setdefault("_meta", {})
    last_counted = meta.get("last_counted")
    counting = (not last_counted
                or now - datetime.fromisoformat(last_counted) >= COUNT_GAP)
    if counting:
        meta["last_counted"] = now.isoformat()
    # Seed previous-file nodes into history so retained good nodes do not
    # restart qualification from zero.
    for ip, p in prev.items():
        h = state.get(ip) or {"cc": p["cc"], "first": now.isoformat(),
                               "seen": 0, "miss": 0, "eff_avg": 0.0,
                               "tcp": False, "premium": False}
        h["cc"] = p["cc"]
        h["seen"] = max(h.get("seen", 0), 2)
        if not h.get("eff_avg"):
            h["eff_avg"] = p["speed"] / (1 + max(p["sess"], 0) / MAX_SESSIONS)
        if "proto: tcp" in p["block"]:
            h["tcp"] = True
        h.setdefault("last", now.isoformat())
        state[ip] = h

    cand_by_cc = {}
    for cc, flag, cap in COUNTRIES:
        cand = []
        for r in rows:
            if r["CountryShort"] != cc:
                continue
            cfg = base64.b64decode(r["OpenVPN_ConfigData_Base64"]).decode("utf-8", "replace")
            d = parse_ovpn(cfg)
            if "server" not in d or "ca" not in d:
                continue
            r["_cfg"] = d
            r["_cert"] = hashlib.sha256(d["cert"].encode()).hexdigest()[:16] if "cert" in d else None
            cand.append(r)
        cand.sort(key=lambda r: (r["_cfg"].get("proto") != "tcp", -eff_of(r)))
        cand_by_cc[cc] = cand

    cert_owner = {h["cert"]: ip for ip, h in state.items() if h.get("cert")}
    for cc, cand in cand_by_cc.items():
        for r in cand:
            # Same volunteer host on a new IP: inherit history by cert.
            if r["IP"] not in state and r.get("_cert") in cert_owner:
                old_ip = cert_owner[r["_cert"]]
                if old_ip not in by_ip and old_ip in state:
                    state[r["IP"]] = state.pop(old_ip)
                    cert_owner[r["_cert"]] = r["IP"]
            h = state.get(r["IP"]) or {"cc": cc, "first": now.isoformat(),
                                        "seen": 0, "miss": 0, "eff_avg": 0.0,
                                        "tcp": False, "premium": False}
            h["cc"] = cc
            h["last"] = now.isoformat()
            if counting:
                h["seen"] = h.get("seen", 0) + 1
                h["miss"] = 0
                e = eff_of(r)
                h["eff_avg"] = e if h["seen"] == 1 else h.get("eff_avg", 0.0) * 0.7 + e * 0.3
            if r["_cfg"].get("proto") == "tcp":
                h["tcp"] = True
            if r.get("_cert"):
                h["cert"] = r["_cert"]
            state[r["IP"]] = h
    healthy = counting and fetch_failures <= 2 and len(rows) >= 50
    for ip, h in state.items():
        if counting and h.get("cc") in target:
            h["runs"] = h.get("runs", 0) + 1
        if healthy and h.get("cc") in target and ip not in by_ip:
            h["miss"] = h.get("miss", 0) + 1
            if h.get("premium") and h["miss"] >= PREMIUM_MAX_MISS:
                h["premium"] = False
                h["seen"] = 0
                h.pop("block", None)

    premium_by_cc = {}
    for cc, flag, cap in COUNTRIES:
        qualified = [ip for ip, h in state.items()
                     if h.get("cc") == cc and h.get("seen", 0) >= PREMIUM_MIN_SEEN.get(cc, 3)
                     and h.get("eff_avg", 0) >= PREMIUM_MIN_EFF.get(cc, 30.0) and h.get("tcp")
                     and h.get("miss", 0) <= PREMIUM_QUALIFY_MAX_MISS.get(cc, PREMIUM_MAX_MISS - 1)]
        def prem_score(ip):
            h = state[ip]
            ratio = h.get("seen", 0) / max(1, h.get("runs", h.get("seen", 1)))
            return h["eff_avg"] * (0.5 + 0.5 * ratio)
        qualified.sort(key=lambda ip: -prem_score(ip))
        chosen = qualified[:PREMIUM_CAP.get(cc, 6)]
        for ip in qualified:
            state[ip]["premium"] = ip in chosen
        premium_by_cc[cc] = set(chosen)

    seen_ip = set()
    all_blocks, summary = [], []
    for cc, flag, cap in COUNTRIES:
        cand = [r for r in cand_by_cc[cc] if r["IP"] not in seen_ip]
        cand_by_ip = {r["IP"]: r for r in cand}
        premium = premium_by_cc[cc]

        entries = []  # (score, ip, block_or_None, row_or_None, is_premium)
        retained = 0
        for ip, p in prev.items():
            if p["cc"] != cc or ip in seen_ip:
                continue
            if ip in cand_by_ip:
                r = cand_by_ip[ip]
                entries.append((eff_of(r), ip, None, r, ip in premium))
                retained += 1
            else:
                last = state.get(ip, {}).get("last")
                if ip in premium:
                    score = state[ip]["eff_avg"] * (0.9 ** state[ip].get("miss", 0))
                    entries.append((score, ip, p["block"], None, True))
                    retained += 1
                elif last and (now - datetime.fromisoformat(last) <= STALE_AFTER
                               or not cand):
                    entries.append((p["speed"] / 2, ip, p["block"], None, False))
                    retained += 1
        have = {e[1] for e in entries}
        for ip in premium:
            if ip in have or ip in seen_ip:
                continue
            if ip in cand_by_ip:
                r = cand_by_ip[ip]
                entries.append((eff_of(r), ip, None, r, True))
            elif state[ip].get("block"):
                score = state[ip]["eff_avg"] * (0.9 ** state[ip].get("miss", 0))
                entries.append((score, ip, state[ip]["block"], None, True))
            have.add(ip)
        picked_ips = {e[1] for e in entries}
        for r in cand:
            if r["IP"] in picked_ips:
                continue
            entries.append((eff_of(r), r["IP"], None, r, r["IP"] in premium))
            picked_ips.add(r["IP"])

        prem = sorted([e for e in entries if e[4]], key=lambda e: -e[0])
        rest = sorted([e for e in entries if not e[4]], key=lambda e: -e[0])
        entries = sorted(prem[:cap] + rest[:max(0, cap - len(prem[:cap]))],
                         key=lambda e: -e[0])

        for idx, (score, ip, block, r, is_prem) in enumerate(entries, 1):
            seen_ip.add(ip)
            if r is not None:
                block = node_block(cc, flag, idx, r, r["_cfg"])
                all_blocks.append(block)
            else:
                name = f"{flag} 住宅{cc}-{idx:02d}"
                block = re.sub(r'- name: ".*?"', f'- name: "{name}"', block, count=1)
                sess = prev.get(ip, {}).get("sess", 0)
                speed = prev.get(ip, {}).get("speed", int(state.get(ip, {}).get("eff_avg", 0)))
                comment = f"  # {cc} {ip} sess={sess} speed={speed}Mbps score=0"
                block = comment + "\n" + block.lstrip("\n")
                all_blocks.append(block)
            if is_prem:
                state[ip]["block"] = block
        summary.append(f"{cc}={len(entries)}/{len(cand)}(retained {retained}, premium {len(prem[:cap])})")
        if cc in ("JP", "KR") and not entries:
            print(f"GUARD: {cc} empty, aborting without writing", file=sys.stderr)
            sys.exit(2)
    # Supplementary other-country pool: relaxed entry (TCP + complete
    # certs), country-coverage first, caps per country and total. Kept
    # out of the six designated-country pools by the 住宅其他 naming.
    other_by_cc = {}
    for r in rows:
        cc = (r.get("CountryShort") or "").strip().upper()
        if cc in target or r["IP"] in seen_ip or len(cc) != 2:
            continue
        cfg = base64.b64decode(r["OpenVPN_ConfigData_Base64"]).decode("utf-8", "replace")
        d = parse_ovpn(cfg)
        if not (d.get("proto") or "").lower().startswith("tcp"):
            continue
        if not all(k in d for k in ("server", "port", "ca", "cert", "key")):
            continue
        r["_cfg"] = d
        other_by_cc.setdefault(cc, []).append(r)
    for cand in other_by_cc.values():
        cand.sort(key=lambda r: -eff_of(r))
    other_picked = []
    cc_order = sorted(other_by_cc, key=lambda cc: -eff_of(other_by_cc[cc][0]))
    for cc in cc_order:  # one per country first
        if len(other_picked) < OTHER_TOTAL_CAP:
            other_picked.append((cc, other_by_cc[cc][0]))
    rest = [(cc, r) for cc in cc_order for r in other_by_cc[cc][1:OTHER_PER_CC_CAP]]
    rest.sort(key=lambda cr: -eff_of(cr[1]))
    for cc, r in rest:
        if len(other_picked) >= OTHER_TOTAL_CAP:
            break
        other_picked.append((cc, r))
    other_picked.sort(key=lambda cr: (cr[0], -eff_of(cr[1])))
    per_cc_idx = {}
    for cc, r in other_picked:
        per_cc_idx[cc] = per_cc_idx.get(cc, 0) + 1
        name = f"{flag_of(cc)} 住宅其他-{cc}-{per_cc_idx[cc]:02d}"
        all_blocks.append(node_block(cc, flag_of(cc), per_cc_idx[cc], r, r["_cfg"], name=name))
        seen_ip.add(r["IP"])
    summary.append(f"OTHER={len(other_picked)}({','.join(sorted(per_cc_idx))})")

    if len(all_blocks) < 10:
        print(f"GUARD: total {len(all_blocks)} < 10, aborting without writing", file=sys.stderr)
        sys.exit(2)

    watch = {w: sum(1 for r in rows if r["CountryShort"] == w) for w in WATCH}
    header = (f"# VPN Gate residential OpenVPN nodes (US/JP/KR/HK/SG/TW + other-country supplement), generated {now.date().isoformat()}\n"
              f"# Source: vpngate.net API. Nodes are volunteer home lines; they churn.\n"
              f"# Picked: {' '.join(summary)} (picked/available). Watch: {watch}.\n"
              f"# Selection: TCP first, effective speed = Mbps/(1+sessions/{MAX_SESSIONS}) desc; previous nodes retained <=24h unseen; premium nodes (seen>=3 runs, US seen>=2 with <=10 misses, avg eff>=80Mbps JP/KR, >=30Mbps others, TCP; cap US/JP/KR 8, others 6) keep a guaranteed slot until {PREMIUM_MAX_MISS} consecutive missed runs.\n"
              f"# Chain front (dialer-proxy) is set per country by provider override in OpenClashBase.yaml.\n"
              "proxies:\n")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(header + "\n".join(all_blocks) + "\n")
    cutoff7 = now - timedelta(days=7)
    cutoff30 = now - timedelta(days=30)
    kept = {"_meta": state.get("_meta", {})}
    for ip, h in state.items():
        if ip == "_meta":
            continue
        last = h.get("last")
        if not last:
            continue
        last_dt = datetime.fromisoformat(last)
        if ip in seen_ip or h.get("premium") or last_dt > cutoff7:
            if last_dt > cutoff30 or h.get("premium"):
                kept[ip] = h
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(kept, f)
    print("wrote", out_path, "|", " ".join(summary), "| watch", watch,
          "| total nodes:", len(all_blocks))

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "residential.yaml")
