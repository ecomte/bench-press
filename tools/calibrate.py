#!/usr/bin/env python3
"""How good are Bench Press's matchup-adjusted projections compared with Sleeper's own?

For every finished week this season with Sleeper projections, it rebuilds the adjusted projection the
page would have shown before kickoff (defense ranks from the weeks before, W Feast bonus, tough-defense
hold) for every QB, RB, WR and TE Sleeper projected at least --min points, and compares both with what
the player really scored (half PPR). Then it tries other settings for matchup_weight and
easy_matchup_boost to see which would have been closest.

examples:
  python3 tools/calibrate.py               every finished week with projections (downloads what's missing)
  python3 tools/calibrate.py -w 6 7 8      only these weeks
  python3 tools/calibrate.py --min 8       only players projected 8+ (fantasy starters)

Run it on the Mac after a build (Sleeper blocks the cloud). Nothing is written; it only prints.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "python-subscripts"))
import analysis as A  # noqa: E402
import history as H  # noqa: E402
import sleeper as S  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-w", "--weeks", type=int, nargs="*", help="weeks to test (default: every finished week)")
    ap.add_argument("--min", type=float, default=5.0, help="only players Sleeper projected at least this much (default 5)")
    args = ap.parse_args()
    with open(os.path.join(HERE, "config", "config.json")) as f:
        cfg = json.load(f)
    W0, E0, RANKS = float(cfg.get("matchup_weight", 0.5)), float(cfg.get("easy_matchup_boost", 0.3)), int(cfg.get("easy_matchup_ranks", 3))
    season = str(cfg.get("season") or (S.nfl_state() or {}).get("league_season"))
    sched = A.Schedule(S.schedule(season))
    done = [w for w in sched.weeks() if sched.week_complete(w)]
    weekly = {w: S.week_stats(season, w, final=True) for w in done}
    weeks = args.weeks or done[1:]  # week 1 has no defense ranks yet
    players = S.players() or {}

    # past seasons for the tough-defense hold, same weights as the build
    past_sets, past_w = [], []
    for back in range(1, int(cfg.get("history_seasons", 5)) + 1):
        past = H.load(str(int(season) - back))
        if past:
            past_sets.append(A.build_player_logs(past, A.defense_vs_position(past))[0])
            past_w.append(float(cfg.get("history_decay", 0.7)) ** back)

    rows = []  # (sleeper, actual, mult, easy_rank_share, rank, of)
    for w in weeks:
        proj = {r["player_id"]: r for r in S.week_projections(season, w) if r.get("player_id")}
        if not proj:
            print("week %d: no projections, skipped" % w)
            continue
        before = {x: v for x, v in weekly.items() if x < w}
        dvp = A.defense_vs_position(before)
        logs, meta = A.build_player_logs(before, dvp)
        tough = A.tough_profile([logs] + past_sets, {p: players.get(p) or meta.get(p) for p in set(logs).union(*past_sets)},
                                weights=[1.0] + past_w)
        n = 0
        for r in weekly[w]:
            pid = r.get("player_id")
            pos = A.player_pos(r.get("player"))
            if pos not in A.SKILL_POS or not A.played(r) or pid not in proj:
                continue
            sl = A.num((proj[pid].get("stats") or {}).get("pts_half_ppr"))
            if sl < args.min:
                continue
            row = dvp.get(pos, {}).get(r.get("opponent"))
            if not row:
                continue
            tp = tough.get(pid)
            rows.append({"w": w, "sl": sl, "act": A.num((r.get("stats") or {}).get("pts_half_ppr")), "row": row,
                         "hold": tp["hold"] if tp else 0.0})
            n += 1
        print("week %d: %d players" % (w, n))
    if not rows:
        sys.exit("Nothing to test.")

    def adj(x, W, E, hold=True):
        mult = A.matchup_mult(x["row"], x["hold"] if hold else 0)
        return x["sl"] * (1 + W * (mult - 1) + A.easy_bonus(x["row"], E, RANKS))

    def mae(f):
        return sum(abs(f(x) - x["act"]) for x in rows) / len(rows)

    print("\n%d player-games (QB/RB/WR/TE projected %g+, half PPR)\n" % (len(rows), args.min))
    base = mae(lambda x: x["sl"])
    cur = mae(lambda x: adj(x, W0, E0))
    closer = sum(1 for x in rows if abs(adj(x, W0, E0) - x["act"]) < abs(x["sl"] - x["act"]))
    same = sum(1 for x in rows if abs(adj(x, W0, E0) - x["act"]) == abs(x["sl"] - x["act"]))
    print("Average miss  Sleeper %.2f   Bench Press now (weight %.2f, W Feast %.2f) %.2f" % (base, W0, E0, cur))
    print("Bench Press closer on %d of %d (%.0f%%), %d unchanged by the matchup\n" % (closer, len(rows) - same, 100.0 * closer / max(1, len(rows) - same), same))

    # how wrong each one is, by how tough the defense was (positive = scored more than projected)
    print("Average (real - projected) by matchup:")
    print("  %-26s %5s %9s %12s" % ("defense vs that position", "games", "Sleeper", "Bench Press"))
    buckets = [("toughest quarter", lambda q: q <= 0.25), ("middle half", lambda q: 0.25 < q <= 0.75),
               ("easiest quarter", lambda q: 0.75 < q and q < 1 - 3.0 / 32), ("3 easiest (W Feast)", lambda q: q >= 1 - 3.0 / 32)]
    for name, test in buckets:
        b = [x for x in rows if test((x["row"]["rank"] - 0.5) / x["row"]["of"])]
        if b:
            print("  %-26s %5d %+9.2f %+12.2f" % (name, len(b), sum(x["act"] - x["sl"] for x in b) / len(b),
                                                 sum(x["act"] - adj(x, W0, E0) for x in b) / len(b)))

    print("\nAverage miss with other settings (lower is better):")
    Ws, Es = [0.0, 0.1, 0.25, 0.5, 0.75, 1.0], [0.0, 0.1, 0.2, 0.3, 0.45]
    print("  %-18s" % "weight \\ W Feast" + "".join("%8.2f" % e for e in Es))
    best = None
    for Wt in Ws:
        line = "  %-18.2f" % Wt
        for E in Es:
            m = mae(lambda x: adj(x, Wt, E))
            best = min(best or (m, Wt, E), (m, Wt, E))
            line += "%8.2f" % m
        print(line)
    print("\nBest: matchup_weight %.2f, easy_matchup_boost %.2f -> %.2f (Sleeper %.2f, now %.2f)" % (best[1], best[2], best[0], base, cur))
    print("Without the tough-defense hold (current weights): %.2f" % mae(lambda x: adj(x, W0, E0, hold=False)))


if __name__ == "__main__":
    main()
