"""Undervisited Radar: rank the next Roblox breakout.

Method
------
From one snapshot of game records, pick the eligible games (total visits
under 25,000, released at most 60 days ago) most likely to pass 100,000
visits within the 30 days after the snapshot.

1. Week kind.  For every game, compare the sum of its last 7 daily visits
   with the sum of the 7 before them.  The median of that ratio over the
   eligible games (and, for drift, over all games) tells what kind of week
   the snapshot is: a no-breakout week (median ratio below 0.95 and drift
   below 1.10) gets the empty list; otherwise the pick budget is 2 (quiet),
   8 (normal) or 10 (viral).

2. Steady growers (6+ days of history).  Recent level is the median of the
   last 7 daily counts.  Weekly growth is estimated from the trend of the
   log daily counts over the active window (ordinary least squares slope,
   times 7 days), capped at 3.5x per week; the 4-week projection ratio is
   growth to the fourth power, and below 0.5 a game is never picked.  The
   30-day projection is the recent level grown week by week for 30 days,
   added to the visits already banked, and compared with the 100,000 bar:
   projA = (visits + projected next-30-days visits) / 100,000.  The score
   is log(projA) adjusted for recent consistency (fraction of up-days over
   the last 7 days, weight 1.2; longest up-run in days over the last 7,
   weight 0.6), with an anti-spike penalty (0.8 * log2(spike / 4) when the
   max/median ratio tops 4), a faded-peak penalty (1.5 when the peak was
   3+ days ago and the recent level is under half the peak), and small
   staying-power terms (favorites / visits against the 0.05 baseline,
   weight 0.3; average session minutes against the 13.8 baseline,
   weight 0.2).  Only scores of 0.5 or more are picked.

3. New launches (5 or fewer days of history) have no usable growth trend,
   so they are ranked only by last-day level times ramp times session and
   favorite quality, and only fill leftover slots in viral or normal weeks,
   with a high bar (score 11.0 or more).

Variants (why these, not the first-draft formulas).  The week ratio sums
the last 7 daily counts over the 7 before instead of comparing the two
7-day medians: young games have several zero days, so a 7-day median is
often 0 or a single spike day, while the summed ratio stays defined and
uses all 14 days.  Weekly growth is the ordinary-least-squares slope of
the log daily counts over the active window (times 7 days), not a median
of the second half over a median of the first half: one spike day cannot
flip it, and a short history still yields a trend.  Both stay under the
specified caps and gates (growth 3.5x/week, projection ratio 0.5,
score 0.5).

Deterministic: no randomness, ties broken by game id.  Standard library
only.  Reads one snapshot from MAKEFUN_INPUT_DIR/<id>.in (default /input)
and writes {"ranked": [...]} to MAKEFUN_OUTPUT_DIR/<id>.out (default
/output).
"""

import json
import math
import os
import sys
from pathlib import Path

ELIGIBLE_VISITS = 25000
MAX_AGE_DAYS = 60
GROWTH_CAP = 3.5
PROJECTION_WEEKS = 4
MIN_PROJECTION = 0.5
MIN_SCORE = 0.5
NEW_LAUNCH_MIN_SCORE = 11.0
BUDGET_QUIET = 2
BUDGET_NORMAL = 8
BUDGET_VIRAL = 10
NO_BREAKOUT_RATIO = 0.95
NO_BREAKOUT_DRIFT = 1.10
VIRAL_RATIO = 1.20
NORMAL_RATIO = 1.02
SPIKE_THRESHOLD = 4.0
FADED_DAYS = 3
FADED_FRACTION = 0.5
FAVORITE_BASELINE = 0.05
SESSION_BASELINE = 13.8


def median(values):
    """Median of a non-empty sequence of numbers."""
    ordered = sorted(values)
    n = len(ordered)
    mid = n // 2
    if n % 2:
        return float(ordered[mid])
    return (ordered[mid - 1] + ordered[mid]) / 2.0


def daily_window(game):
    """The 14 daily counts, oldest first, left-padded with zeros."""
    raw = game.get("daily_visits") or []
    if not isinstance(raw, list):
        raw = []
    counts = [int(v) if isinstance(v, (int, float)) else 0 for v in raw]
    if len(counts) > 14:
        counts = counts[-14:]
    elif len(counts) < 14:
        counts = [0] * (14 - len(counts)) + counts
    return counts


def week_ratio(game):
    """Sum of last 7 daily visits over sum of the 7 before, or None."""
    counts = daily_window(game)
    before = sum(counts[:7])
    after = sum(counts[7:])
    if before <= 0:
        return None
    return after / before


def week_kind(eligible, all_games):
    """Return (budget, is_no_breakout_week)."""
    ratios = [r for r in (week_ratio(g) for g in eligible) if r is not None]
    drifts = [r for r in (week_ratio(g) for g in all_games) if r is not None]
    ratio = median(ratios) if ratios else 1.0
    drift = median(drifts) if drifts else 1.0
    if ratio < NO_BREAKOUT_RATIO and drift < NO_BREAKOUT_DRIFT:
        return 0, True
    if ratio >= VIRAL_RATIO:
        return BUDGET_VIRAL, False
    if ratio >= NORMAL_RATIO:
        return BUDGET_NORMAL, False
    return BUDGET_QUIET, False


def weekly_growth(active):
    """Weekly growth factor from the log-trend over the active window."""
    n = len(active)
    if n < 2:
        return 1.0
    xs = list(range(n))
    ys = [math.log(v) if v > 0 else 0.0 for v in active]
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    denom = sum((x - mean_x) ** 2 for x in xs)
    if denom == 0:
        return 1.0
    slope = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys)) / denom
    return math.exp(7.0 * slope)


def quality_terms(game):
    """Small staying-power adjustment from favorites and session length."""
    visits = game.get("visits") or 0
    favorites = game.get("favorites") or 0
    fav_ratio = (favorites / visits) if visits > 0 else 0.0
    session = game.get("avg_session_min") or 0
    fav_term = 0.3 * math.log(max(fav_ratio, 1e-4) / FAVORITE_BASELINE)
    session_term = 0.2 * math.log(max(session, 0.5) / SESSION_BASELINE)
    return fav_term + session_term


def steady_score(game, active):
    """Score a game with 6+ days of history, or None if it cannot break out."""
    level = median(active[-7:])
    growth = min(weekly_growth(active), GROWTH_CAP)
    proj = growth ** PROJECTION_WEEKS
    if proj < MIN_PROJECTION:
        return None
    future = level * sum(growth ** (t / 7.0) for t in range(1, 31))
    projected = ((game.get("visits") or 0) + future) / 100000.0
    recent = active[-7:]
    ups = 0
    longest_run = 0
    run = 0
    for i in range(1, len(recent)):
        if recent[i] > recent[i - 1]:
            ups += 1
            run += 1
            longest_run = max(longest_run, run)
        else:
            run = 0
    upfrac = ups / (len(recent) - 1) if len(recent) > 1 else 0.0
    score = math.log(max(projected, 1e-9))
    score += 1.2 * upfrac + 0.6 * (longest_run / 7.0)
    score += quality_terms(game)
    peak = max(active)
    if level > 0:
        spike = peak / level
        if spike > SPIKE_THRESHOLD:
            score -= 0.8 * math.log2(spike / SPIKE_THRESHOLD)
    last_peak = len(active) - 1 - active[::-1].index(peak)
    if len(active) - 1 - last_peak >= FADED_DAYS and level < FADED_FRACTION * peak:
        score -= 1.5
    return score


def new_launch_score(game, active):
    """Score a game with 5 or fewer days of history."""
    last = active[-1]
    prior = active[:-1]
    if prior:
        base = median(prior)
        ramp = (last / base) if base > 0 else 1.0
    else:
        ramp = 1.0
    score = math.log2(max(last * ramp, 1.0))
    score += quality_terms(game)
    return score


def rank_games(games):
    """Return the ranked list of game ids, at most 10."""
    eligible = []
    visits_eligible = []
    for game in games:
        if not isinstance(game, dict):
            continue
        # A record without a string id can never be named in the answer,
        # so it is skipped here: a missing field must not crash the run.
        game_id = game.get("id")
        if not isinstance(game_id, str):
            continue
        visits = game.get("visits")
        if not isinstance(visits, (int, float)) or visits >= ELIGIBLE_VISITS:
            continue
        visits_eligible.append(game)
        age = game.get("days_since_release")
        if not isinstance(age, (int, float)) or age > MAX_AGE_DAYS:
            continue
        eligible.append(game)
    budget, _ = week_kind(visits_eligible, games)
    if budget == 0:
        return []
    steady = []
    new = []
    for game in eligible:
        counts = daily_window(game)
        age = game.get("days_since_release") or 0
        history = min(int(age), 14) if age > 0 else 0
        active = counts[14 - history:] if history > 0 else counts
        if history >= 6:
            score = steady_score(game, active)
            if score is not None and score >= MIN_SCORE:
                steady.append((score, game["id"]))
        else:
            score = new_launch_score(game, active)
            if score >= NEW_LAUNCH_MIN_SCORE:
                new.append((score, game["id"]))
    steady.sort(key=lambda item: (-item[0], item[1]))
    ranked = [game_id for _, game_id in steady[:budget]]
    if len(ranked) < budget and budget >= BUDGET_NORMAL:
        new.sort(key=lambda item: (-item[0], item[1]))
        for _, game_id in new:
            if len(ranked) >= budget:
                break
            ranked.append(game_id)
    return ranked[:10]


def main():
    input_dir = Path(os.environ.get("MAKEFUN_INPUT_DIR", "/input"))
    output_dir = Path(os.environ.get("MAKEFUN_OUTPUT_DIR", "/output"))
    inputs = sorted(input_dir.glob("*.in"))
    if not inputs:
        return 1
    source = inputs[0]
    try:
        snapshot = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 1
    if not isinstance(snapshot, dict):
        snapshot = {"games": []}
    games = snapshot.get("games") or []
    if not isinstance(games, list):
        games = []
    ranked = rank_games(games)
    output_dir.mkdir(parents=True, exist_ok=True)
    target = output_dir / (source.stem + ".out")
    target.write_text(
        json.dumps({"ranked": ranked}, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
