# Undervisited Radar — Roblox Breakout Forecaster

A Python 3 stdlib-only program that reads one Roblox snapshot (games under
25,000 visits, 14 days of daily visits each) and ranks the games most likely
to pass 100,000 visits within the next 30 days.

It detects the kind of week from platform-wide growth drift (viral weeks get
10 picks, normal 8, quiet 2, and a week with no breakouts gets an empty
list), scores steady growers on a robust 30-day projection (median recent
level × capped weekly growth, adjusted for consistency, spikes, fading
peaks, favorites share and session length), and lets strong new launches
fill leftover slots in viral/normal weeks. Games older than 60 days are
never picked — none broke out in the practice data (0/868).

Dev phase on the 13 public examples: **100/100 points** (13/13 cases pass;
mean breakout-week score 0.67).

[![make.fun · u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/Iyannn11/roblox-radar/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/Iyannn11/roblox-radar/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

Bounty: https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4
