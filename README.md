# Roblox Radar — Rank the Next Roblox Breakout

![make.fun](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)
![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/Iyannn11/roblox-radar/rank.svg)
![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/Iyannn11/roblox-radar/reward.svg)

Bounty: [Undervisited Radar: Rank the Next Roblox Breakout](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

## Method

From a single snapshot of game records, the forecaster first reads the kind of week from the median week-over-week growth ratio (sum of the last 7 daily visits over the sum of the 7 before, median across eligible games) and the platform drift: a no-breakout week (ratio below 0.95 and drift below 1.10) returns the empty list, otherwise the pick budget is 2 (quiet), 8 (normal) or 10 (viral); only games under 25,000 visits and at most 60 days old can be picked. Each steady grower (6+ days of history) is scored by the log of its 30-day projection — recent level (median of the last 7 days) grown at its weekly log-trend rate (capped at 3.5x) for 30 days, plus visits already banked, against the 100,000 bar — adjusted for recent consistency (up-day fraction and longest up-run over the last 7 days), an anti-spike penalty, a faded-peak penalty, and small staying-power terms from favorites share and session length; only scores of 0.5 or more are picked, games whose 4-week projection ratio is below 0.5 never are. New launches (5 or fewer days of history) have no usable trend, so they are ranked only by last-day level times ramp times session/favorite quality and only fill leftover slots in viral or normal weeks, with a high bar of 11.0. The program is deterministic (ties broken by game id), standard library only, reads one snapshot from `MAKEFUN_INPUT_DIR/<id>.in` and writes `{"ranked": [...]}` to `MAKEFUN_OUTPUT_DIR/<id>.out`.

## Practice results (dev, kit examples)

**100/100 dev points** — every one of the 13 public examples passes its bar (ex1 at 1.0, all 12 practice snapshots at 0.4 or better). Mean score over the 9 breakout weeks: **0.63**. Slowest practice run: **111 ms** (cap 2,000 ms).

| case | score | picks | case | score | picks |
| --- | --- | --- | --- | --- | --- |
| ex1 | 1.000 | 1 | p07 | 0.573 | 10 |
| p01 | 0.613 | 2 | p08 | 0.867 | 10 |
| p02 | 0.613 | 2 | p09 | 0.710 | 10 |
| p03 | 0.765 | 2 | p10 | 1.000 | 0 |
| p04 | 0.578 | 8 | p11 | 1.000 | 0 |
| p05 | 0.413 | 8 | p12 | 1.000 | 0 |
| p06 | 0.539 | 8 | | | |

## Run

```sh
MAKEFUN_INPUT_DIR=/input MAKEFUN_OUTPUT_DIR=/output python3 main.py
```

Requires Python 3.13, standard library only (`json`, `math`, `os`, `sys`, `pathlib`).
