#!/usr/bin/env python3
"""Undervisited Radar: rank the next Roblox breakout.

Reads one snapshot JSON from a *.in file in MAKEFUN_INPUT_DIR (default
/input) and writes {"ranked": [...]} to MAKEFUN_OUTPUT_DIR/<id>.out
(default /output), where <id> is the input file name without ".in".

Method (fitted on the 12 public practice snapshots):
  * Eligible games are those with visits < 25,000. Games released more
    than 60 days ago never broke out in the practice data (0/868), so
    they are never picked.
  * Week kind is detected from the median week-over-week growth of
    eligible games (and the platform-wide drift as a second signal):
    a very weak week (median ratio < 0.95 and drift < 1.10) has no
    breakouts, so the answer is the empty list; otherwise the pick
    budget is 2 (quiet), 8 (normal) or 10 (viral).
  * Steady growers (6+ days of history) are scored on a 30-day
    projection: recent level = median of the last 7 daily counts
    (robust to one-day spikes), weekly growth = ratio of the medians
    of the two halves of the active window, capped at 3.5x/week,
    compounded over 4 weeks. The log projection ratio is adjusted for
    consistency (fraction of up-days, longest up-run), a penalty for
    single-day spikes and for peaks that already faded, plus small
    bonuses for favorites share and session length (staying power).
    Only candidates scoring >= 0.5 are picked.
  * New launches (<= 5 days of history) have no usable growth trend;
    they are ranked only by last-day level x ramp x session/favorite
    quality and only fill leftover slots in viral/normal weeks, with
    a high bar (>= 11.0), because their hit rate is low (~25%).

Stdlib only. Deterministic: no randomness, ties broken by game id.
"""
import json
import math
import os
import sys
from pathlib import Path

ELIGIBLE_VISITS = 25000
TARGET_VISITS = 100000
MAX_AGE = 60
NEW_MAX_DAYS = 5

# Tuned on the 12 practice snapshots (dev 100/100, mean breakout-week
# score 0.67). See README for the measured signal strengths.
GF_CAP = 3.5
MIN_SCORE = 0.5
NEW_MIN_SCORE = 11.0
UP_W = 1.2
RUN_W = 0.6
SPIKE_W = 0.8
FADED_W = 1.5
FAV_W = 0.3
SESS_W = 0.2
NONE_MED = 0.95
NONE_DRIFT = 1.10
VIRAL_MED = 1.20
NORMAL_MED = 1.02
CAP_QUIET = 2
CAP_NORMAL = 8
CAP_VIRAL = 10


def clamp(x, lo, hi):
    return lo if x < lo else hi if x > hi else x


def median(xs):
    s = sorted(xs)
    n = len(s)
    if n == 0:
        return 0.0
    m = n // 2
    return s[m] if n % 2 else (s[m - 1] + s[m]) / 2.0


def mean(xs):
    return sum(xs) / len(xs) if xs else 0.0


def game_features(g):
    """Per-game signals. Returns None when the game cannot be scored."""
    gid = g.get("id")
    if not isinstance(gid, str):
        return None
    dv = g.get("daily_visits") or []
    try:
        dv = [float(v) for v in dv]
    except (TypeError, ValueError):
        return None
    n = len(dv)
    try:
        age = int(g.get("days_since_release") or 1)
    except (TypeError, ValueError):
        age = 1
    if age < 1:
        age = 1
    try:
        visits = int(g.get("visits") if g.get("visits") is not None else sum(dv))
    except (TypeError, ValueError):
        visits = int(sum(dv))
    nad = min(age, n)
    if nad <= 0 or age > MAX_AGE:
        return None
    act = dv[n - nad:]
    fav = float(g.get("favorites") or 0) / max(1, visits)
    try:
        sess = float(g.get("avg_session_min") or 0)
    except (TypeError, ValueError):
        sess = 0.0
    last1 = act[-1]
    last3 = mean(act[-3:])
    base = median(act[-min(7, nad):])
    h = nad // 2
    med1 = median(act[:h]) if h > 0 else act[0]
    med2 = median(act[h:]) if nad - h > 0 else act[-1]
    gf_raw = (med2 / med1) if med1 > 0 else 1.0
    up = sum(1 for a, b in zip(act, act[1:]) if b > a)
    upfrac = up / max(1, nad - 1)
    run = best = 0
    for a, b in zip(act, act[1:]):
        run = run + 1 if b > a else 0
        best = max(best, run)
    med = median(act)
    peak = max(act)
    spike = (peak / med) if med > 0 else (peak / max(1.0, base))
    imax = act.index(peak)
    faded = (nad - 1 - imax >= 3) and last3 < 0.5 * peak
    ramp = last1 / max(1.0, act[0])
    gf = clamp(gf_raw, 0.85, GF_CAP)
    proj = 0.0
    rate = base
    for _ in range(4):
        proj += rate * 7
        rate *= gf
    proj += rate * 2
    proj_ratio = proj / max(1.0, TARGET_VISITS - visits)
    return {
        "id": gid, "nad": nad, "age": age, "last1": last1, "base": base,
        "upfrac": upfrac, "run": best, "spike": spike, "faded": faded,
        "ramp": ramp, "fav": fav, "sess": sess, "proj_ratio": proj_ratio,
    }


def steady_score(f):
    s = math.log2(max(f["proj_ratio"], 0.01))
    s += UP_W * (f["upfrac"] - 0.5)
    s += RUN_W * min(f["run"], 6) / 6.0
    if f["spike"] > 4:
        s -= SPIKE_W * math.log2(f["spike"] / 4.0)
    if f["faded"]:
        s -= FADED_W
    s += FAV_W * clamp(math.log2(max(f["fav"], 0.005) / 0.05), -1, 1)
    s += SESS_W * clamp((f["sess"] - 14) / 10.0, -1, 1)
    return s


def new_score(f):
    s = math.log2(max(f["last1"], 1)) + math.log2(max(f["ramp"], 0.05))
    s += 0.5 * clamp((f["sess"] - 14) / 10.0, -1, 1)
    s += 0.3 * clamp(math.log2(max(f["fav"], 0.005) / 0.05), -1, 1)
    return s


def forecast(snapshot):
    games = snapshot.get("games") or []
    elig = []
    seen = set()
    for g in games:
        if not isinstance(g, dict):
            continue
        try:
            visits = int(g.get("visits") if g.get("visits") is not None
                         else sum(g.get("daily_visits") or []))
        except (TypeError, ValueError):
            continue
        if visits < ELIGIBLE_VISITS and g.get("id") not in seen:
            seen.add(g.get("id"))
            elig.append(g)

    # Week-kind detection: median week-over-week growth of eligible
    # games, plus platform-wide drift as a second signal.
    ratios = []
    for g in elig:
        dv = g.get("daily_visits") or []
        n = len(dv)
        if n >= 4:
            m1 = mean(dv[:n // 2])
            m2 = mean(dv[n // 2:])
            if m1 > 0:
                ratios.append(m2 / m1)
    med = median(ratios) if ratios else 1.0

    drift = 1.0
    lengths = [len(g.get("daily_visits") or []) for g in games
               if g.get("daily_visits")]
    if lengths:
        L = max(set(lengths), key=lengths.count)
        agg = [0.0] * L
        for g in games:
            dv = g.get("daily_visits") or []
            for i, v in enumerate(dv[:L]):
                agg[i] += float(v)
        half = L // 2
        if half > 0 and mean(agg[:half]) > 0:
            drift = mean(agg[half:]) / mean(agg[:half])

    if med < NONE_MED and drift < NONE_DRIFT:
        return []
    if med >= VIRAL_MED:
        kind, cap = "viral", CAP_VIRAL
    elif med >= NORMAL_MED:
        kind, cap = "normal", CAP_NORMAL
    else:
        kind, cap = "quiet", CAP_QUIET

    steady, newl = [], []
    for g in elig:
        f = game_features(g)
        if f is None:
            continue
        if f["nad"] <= NEW_MAX_DAYS:
            newl.append((new_score(f), f["id"]))
        else:
            steady.append((steady_score(f), f["id"]))
    steady.sort(key=lambda t: (-t[0], t[1]))
    newl.sort(key=lambda t: (-t[0], t[1]))

    picks = []
    for s, gid in steady:
        if len(picks) >= cap or s < MIN_SCORE:
            break
        picks.append(gid)
    if kind in ("viral", "normal"):
        for s, gid in newl:
            if len(picks) >= cap or s < NEW_MIN_SCORE:
                break
            picks.append(gid)
    return picks[:10]


def main():
    in_dir = Path(os.environ.get("MAKEFUN_INPUT_DIR", "/input"))
    out_dir = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
    inputs = sorted(in_dir.glob("*.in")) if in_dir.is_dir() else []
    if not inputs:
        print("no .in file found in %s" % in_dir, file=sys.stderr)
        return 1
    in_path = inputs[0]
    try:
        snapshot = json.loads(in_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print("cannot read input: %s" % e, file=sys.stderr)
        return 1
    if not isinstance(snapshot, dict):
        snapshot = {"games": []}
    picks = forecast(snapshot)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / (in_path.stem + ".out")
    out_path.write_text(json.dumps({"ranked": picks},
                                   separators=(",", ":")) + "\n",
                        encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
