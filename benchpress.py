#!/usr/bin/env python3
"""Bench Press: fantasy football lineup helper for my Sleeper leagues.

Syncs my rosters, pulls Sleeper stats + projections, ranks every defense against
each position, recommends a lineup per league, and flags byes, injuries and empty slots.

examples:
  python3 benchpress.py                next week with games left, for me (EComte)
  python3 benchpress.py --open         same, then open data/lineups/lineups-ecomte.html in the browser
  python3 benchpress.py -w 8           look ahead to week 8
  python3 benchpress.py -u SomeFriend  run it for a friend -> data/lineups/lineups-somefriend.html
  python3 benchpress.py -u SomeFriend -w 8 -o
  python3 batchbenchpress.py           me + every friend in config batch_users
  python3 benchpress.py --site site    also write site/<user>/index.html (the GitHub Pages copy)

what it writes (under data/ in this folder):
  data/lineups/lineups-<user>.html  tabbed lineup page, one tab per team (mine: data/lineups/lineups-ecomte.html)
  data/reports/<season>_weekNN.md   weekly report: give this to Claude
  data/sheets/*.csv                 QB/RB/WR/TE/K/DEF/IDP + DEF_vs_POS, shared by everyone
                                    (rostered_by column says whose team each player is on)
  data/sheets/<user>/               that person's lineups.csv and game_log.csv
  data/cache/, data/*.json          API cache and roster snapshots
  <site>/<user>/index.html          with --site: the hosted page (loads photos from Sleeper's CDN)
  (a friend's run uses data/lineups/lineups-<user>.html and data/reports/<user>/)

after a run:
  - Make the swaps in the Sleeper app (the API is read-only).
  - Phone: the GitHub Pages site (https://ecomte.github.io/bench-press/<user>/) rebuilds on its own schedule.
  - Deeper look: paste docs/ANALYZE-PROMPT.md into a Claude chat.

best times to run: Tue/Wed after waivers, and Sunday morning for late injury news.
settings (username, league nicknames, tab order, matchup weight): config/config.json
"""

import argparse
import csv
import datetime as dt
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
# helper modules live in python-subscripts/, settings + page template in config/
sys.path.insert(0, os.path.join(HERE, "python-subscripts"))

import analysis as A  # noqa: E402
import history as H  # noqa: E402
import playercard as PC  # noqa: E402
import recap as R  # noqa: E402
import sleeper as S  # noqa: E402

DATA = os.path.join(HERE, "data")  # everything a run writes; only data/history/ is tracked by git
SHEETS = os.path.join(DATA, "sheets")
REPORTS = os.path.join(DATA, "reports")
LINEUPS = os.path.join(DATA, "lineups")  # local lineup pages, one per person


def load_config():
    path = os.path.join(HERE, "config", "config.json")
    with open(path) as f:
        return json.load(f)


def eastern_stamp(now):
    """Run time for the pages and report, shown in US Eastern time with its label
    (EDT in summer, EST in winter), e.g. "Sat Oct 17, 3:22 PM EDT"."""
    try:
        from zoneinfo import ZoneInfo
        when = now.astimezone(ZoneInfo("America/New_York"))
    except Exception:  # no time zone data: fall back to this Mac's local time
        when = now.astimezone()
    return when.strftime("%a %b %d, %I:%M %p %Z").replace(" 0", " ")


def write_csv(path, rows, cols=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if not rows:
        cols = cols or ["(no rows)"]
    cols = cols or list(rows[0].keys())
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def median_records(lid, lg, sched, current_week):
    """Leagues with Sleeper's median game (settings.league_average_match): every regular-season week also counts a win
    for a team scoring in the top half of the league and a loss otherwise. Sleeper's roster wins/losses already include
    them, but the weekly recaps are head-to-head only, so the reviews need each week's median result: ({roster_id: [wins, losses]}, {roster_id: {week: "W"/"L"}})
    (both empty for other leagues)."""
    sett = lg.get("settings") or {}
    if not num(sett.get("league_average_match")):
        return {}, {}
    ps = int(num(sett.get("playoff_week_start"))) or 99
    out, by_wk = {}, {}
    for w in range(1, ps):
        if not sched.week_complete(w):
            break
        try:
            pts = {m.get("roster_id"): num(m.get("points")) for m in S.matchups(lid, w, done=w < current_week - 1) or []}
        except Exception:
            break
        if not pts or not any(pts.values()):
            continue
        n = len(pts)
        for r, v in pts.items():
            above = sum(1 for x in pts.values() if x > v)
            win = above < n / 2.0
            out.setdefault(r, [0, 0])[0 if win else 1] += 1
            by_wk.setdefault(r, {})[w] = "W" if win else "L"
    return out, by_wk


def rec_str(st):
    """'W-L[-T]' from Sleeper roster settings (median games already included)."""
    w, l = num(st.get("wins")), num(st.get("losses"))
    return "%d-%d%s" % (w, l, ("-%d" % st["ties"]) if st.get("ties") else "")


def main():
    ap = argparse.ArgumentParser(prog="benchpress.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-w", "--week", type=int, metavar="N",
                    help="week to set lineups for (default: the next week with games left)")
    ap.add_argument("-o", "--open", action="store_true",
                    help="open the lineup page in your browser when done")
    ap.add_argument("-u", "--user", metavar="USERNAME",
                    help="run for a different Sleeper username, e.g. a friend (a leading @ is fine). "
                         "Output goes to data/lineups/lineups-<username>.html, data/reports/<username>/ and data/sheets/<username>/")
    ap.add_argument("--site", metavar="DIR",
                    help="also write the page to DIR/<username>/index.html for the hosted site")
    args = ap.parse_args()

    cfg = load_config()
    W = float(cfg.get("matchup_weight", 0.5))
    # smash spots: the easiest few defenses vs a position add up to this much on top of the matchup
    EASY = float(cfg.get("easy_matchup_boost", 0.30))
    EASY_RANKS = int(cfg.get("easy_matchup_ranks", 3))
    SMASH_GAP = float(cfg.get("smash_alert_gap", 3.0))  # flag a benched smash spot this close to a starter
    RETURN_MIN = float(cfg.get("return_watch_min", 5.0))  # an Out player projected at least this much can get a Return watch
    DEF_N = int(cfg.get("def_swap_ranks", 8))  # a bottom-8 defense, or one facing a top-8 offense, gets a Defense check warning
    KP_ON = bool(cfg.get("kyle_pitts_alert", True))  # the Kyle Pitts joke (alert, recap note, player card note); false turns it all off
    FA_MIN = float(cfg.get("fa_check_min", 5.0))  # a starter projected under this, with nothing better on the bench, gets a Waivers nudge
    HISTORY = int(cfg.get("history_seasons", 5))  # past seasons used to spot players who beat tough defenses
    DECAY = float(cfg.get("history_decay", 0.7))  # each season back counts this much less (0.7, 0.49, ...)
    nick = cfg.get("league_nicknames", {}) if not (args.user and args.user.lstrip("@").lower() != cfg["username"].lower()) else {}
    now = dt.datetime.now()

    # ---- who am I, what week is it ------------------------------------------------
    print("Sleeper: looking up %s" % (args.user or cfg["username"]))
    other = args.user and args.user.lstrip("@").lower() != cfg["username"].lower()
    if other:
        uname = args.user.lstrip("@")
        me = S.user(uname)
    else:
        uname = cfg["username"]
        me = S.user(cfg.get("user_id") or uname)
    if not me:
        sys.exit("Couldn't find Sleeper user %r" % uname)
    tag = me.get("username") or uname.lower()
    tag = tag.lower()
    # Position sheets + DEF_vs_POS are shared by everyone (data/sheets/); lineups and game log are per person.
    USER_SHEETS = os.path.join(SHEETS, tag)
    REPORTS = os.path.join(DATA, "reports", tag) if other else os.path.join(DATA, "reports")
    if other:
        print("Running for %s (not you): output goes to data/lineups/lineups-%s.html" % (me.get("display_name") or uname, tag))
    user_id = me["user_id"]
    state = S.nfl_state() or {}
    season = str(cfg.get("season") or state.get("league_season") or state.get("season"))
    sched_raw = S.schedule(season)
    sched = A.Schedule(sched_raw)
    current_week = sched.target_week()
    week = args.week or current_week
    other_week = week != current_week  # -w for a week other than the one being played now
    print("Season %s, setting lineups for week %d" % (season, week))

    # ---- shared data ----------------------------------------------------------------
    print("Players database (refreshed at most once a day)...")
    players = S.players() or {}
    weekly = {}
    for w in range(1, week):
        if not sched.week_complete(w) and w != week - 1:
            continue
        weekly[w] = S.week_stats(season, w, final=(w < week - 1))
    print("Stats: weeks %s" % (", ".join(str(w) for w in sorted(weekly)) or "none yet"))
    proj_list = S.week_projections(season, week)
    proj = {r["player_id"]: r for r in proj_list if r.get("player_id")}
    print("Projections: %d players for week %d" % (len(proj), week))
    today = dt.date.today()
    try:
        from zoneinfo import ZoneInfo
        now_et = now.astimezone(ZoneInfo("America/New_York"))
    except Exception:
        now_et = now
    started = [t for t in sched.by_week.get(week, {}) if A.game_state(sched.game(week, t), today) != "pre"]
    live_stats = {}
    live_list = []
    if started:
        live_list = S.week_stats(season, week, final=False, max_age_hours=0.1)
        for r in live_list:
            if r.get("player_id"):
                live_stats[r["player_id"]] = r.get("stats") or {}
        print("Week %d games already started for %d teams; pulled their points" % (week, len(started)))

    dvp = A.defense_vs_position(weekly)
    logs, meta = A.build_player_logs(weekly, dvp)
    for pos in A.SKILL_POS:
        for row in dvp.get(pos, {}).values():
            row["easy"] = A.easy_bonus(row, EASY, EASY_RANKS)
            row["feast"] = row["of"] - row["rank"] + 1 <= EASY_RANKS  # W Feast label, even with the boost off

    # Past seasons give players enough games against tough defenses to tell who holds up against
    # them. They come from data/history/stats/ in the repo (tools/stats_backfill.py), or from Sleeper
    # for a season not saved there yet. Each season's toughness ranks come from that season, and
    # older seasons count less.
    log_sets, weights, hist_meta = [logs], [1.0], {}
    hist_logs = []  # [(season, logs)], newest first, for the player cards
    for back in range(1, HISTORY + 1):
        past_season = str(int(season) - back)
        past = H.load(past_season)
        if not past:
            for w in range(1, 19):
                try:
                    rows = S.week_stats(past_season, w, final=True)
                except Exception:
                    break
                if rows:
                    past[w] = rows
        if past:
            past_logs, past_meta = A.build_player_logs(past, A.defense_vs_position(past))
            log_sets.append(past_logs)
            hist_logs.append((past_season, past_logs))
            weights.append(DECAY ** back)
            for pid, m in past_meta.items():
                hist_meta.setdefault(pid, m)
            print("History: %s season, %d weeks (weight %.2f)" % (past_season, len(past), DECAY ** back))
    tough = A.tough_profile(log_sets, {pid: players.get(pid) or meta.get(pid) or hist_meta.get(pid)
                                       for pid in set().union(*log_sets)}, weights=weights)
    # only players still in the league can be in a lineup, so retired ones stay out of the site data
    tough = {pid: row for pid, row in tough.items() if (players.get(pid) or {}).get("team")}
    inj = A.team_injuries(players)
    # season rank at each position on total points so far (half PPR; default IDP scoring for defenders), shown by
    # each player's name ("RB4") and in the player pop-up
    _, pos_rank = PC.pos_ranks(logs, lambda pid: A.player_pos(players.get(pid) or meta.get(pid)) or ("DEF" if pid.isalpha() else None))
    byes_now = sched.byes(week)

    def injury_of(pid, gstate=None):
        if other_week and gstate == "final":
            return ""  # today's injury doesn't apply to a game already played
        pr = proj.get(pid)
        if pr and pr.get("player") is not None:
            return (pr["player"].get("injury_status") or "")
        return (players.get(pid) or {}).get("injury_status") or ""

    # ---- leagues ------------------------------------------------------------------------
    leagues = [l for l in S.leagues(user_id, season) if l.get("status") not in ("pre_draft",)]
    leagues = [l for l in leagues if l["league_id"] not in cfg.get("ignore_leagues", [])]
    order = cfg.get("league_order") or []
    leagues.sort(key=lambda l: (order.index(l["league_id"]) if l["league_id"] in order else 99, l["name"]))
    print("Leagues: %s" % ", ".join(l["name"] for l in leagues))

    snapshot_path = os.path.join(DATA, "rosters_snapshot%s.json" % (("_" + tag) if other else ""))
    old_snap = {}
    if os.path.exists(snapshot_path):
        with open(snapshot_path) as f:
            old_snap = json.load(f)
    new_snap = {}

    owned = {}  # pid -> [league short names]
    out_leagues = []
    med_by_lid = {}  # your median-game result per regular-season week, per league (reviews add them to records)

    # ---- week recaps: every finished week gets one, built once and kept in data/recaps/<user>/ ----
    # Only the latest finished week is rebuilt each run (stat corrections). A run for another week
    # (-w) only reads the saved ones.
    done_weeks = [] if other_week else [w for w in sorted(weekly) if sched.week_complete(w)]
    if not other_week and sched.week_complete(week) and live_list:  # the season's last week, once it's over
        weekly_r = dict(weekly)
        weekly_r[week] = live_list
        done_weeks.append(week)
    else:
        weekly_r = weekly
    recap_saved = {w: R.load(DATA, tag, season, w) for w in done_weeks}
    recap_new = {w: {} for w in done_weeks}
    recap_ctx = None
    if done_weeks:
        memo = {}

        def dvp_before(w):
            if ("dvp", w) not in memo:
                d = A.defense_vs_position({x: v for x, v in weekly_r.items() if x < w})
                for pos in A.SKILL_POS:
                    for row in d.get(pos, {}).values():
                        row["easy"] = A.easy_bonus(row, EASY, EASY_RANKS)
                        row["feast"] = row["of"] - row["rank"] + 1 <= EASY_RANKS  # W Feast label, even with the boost off
                memo[("dvp", w)] = d
            return memo[("dvp", w)]

        def proj_of(w):
            if ("proj", w) not in memo:
                memo[("proj", w)] = {r["player_id"]: r for r in S.week_projections(season, w) if r.get("player_id")}
            return memo[("proj", w)]

        r_logs = logs
        if weekly_r is not weekly:
            r_logs, _ = A.build_player_logs(weekly_r, dvp)
        recap_ctx = {"players": players, "sched": sched, "weekly": weekly_r, "logs": r_logs, "tough": tough, "W": W, "kp": KP_ON,
                     "dvp_before": dvp_before, "proj": proj_of, "matchups": S.matchups}

    for lg in leagues:
        lid = lg["league_id"]
        short = nick.get(lid) or nick.get(lg["name"]) or lg["name"]
        ss = lg.get("scoring_settings") or {}
        rp = lg.get("roster_positions") or []
        slots = [s for s in rp if s not in ("BN", "IR", "TAXI")]
        rosters = S.rosters(lid)
        users = {u["user_id"]: u for u in S.league_users(lid)}
        mine = next((r for r in rosters if r.get("owner_id") == user_id or user_id in (r.get("co_owners") or [])), None)
        if not mine:
            print("  ! couldn't find my roster in %s" % lg["name"])
            continue
        med_w = median_records(lid, lg, sched, current_week)[1]  # weekly median results for the reviews, {} if none
        if med_w.get(mine.get("roster_id")):
            med_by_lid[lid] = med_w[mine.get("roster_id")]
        roster_ids = {r["roster_id"]: r for r in rosters}

        mu = S.matchups(lid, week)
        mine_mu = next((m for m in mu if m.get("roster_id") == mine["roster_id"]), None)
        # another week: the roster and starters Sleeper kept for that week (a past week shows who you really started)
        week_mu = mine_mu if other_week else None
        all_pids = [p for p in ((week_mu if week_mu and week_mu.get("players") else mine).get("players") or []) if p]
        reserve = set(mine.get("reserve") or [])
        taxi = set(mine.get("taxi") or [])
        for pid in all_pids:
            owned.setdefault(pid, []).append(short)

        # roster changes since last run (only tracked for the week being played)
        prev = set() if other_week else set(old_snap.get(lid, []))
        added = [p for p in all_pids if prev and p not in prev]
        dropped = [p for p in prev if p not in set(all_pids)]
        new_snap[lid] = all_pids

        def info(pid):
            pl = players.get(pid) or (meta.get(pid) or {})
            pos = A.player_pos(pl) or ("DEF" if pid.isalpha() else "?")
            team = pid if pos == "DEF" else (pl.get("team") or "")
            pr = proj.get(pid)
            game = sched.game(week, team) if team else None
            gstate = A.game_state(game, today)
            status = injury_of(pid, gstate)
            locked = gstate in ("live", "final")
            actual = A.score(live_stats[pid], ss) if (locked and pid in live_stats) else (0.0 if locked else None)
            sleeper_pts = A.score((pr or {}).get("stats"), ss)
            if pos in A.IDP_POS and not sleeper_pts:
                # no Sleeper projection for this defender: use his season average in this league's scoring
                past = [A.score(e["stats"], ss) for e in logs.get(pid, [])]
                sleeper_pts = sum(past) / len(past) if past else 0.0
            opp = game["opp"] if game else None
            row = dvp.get(pos, {}).get(opp) if opp else None
            tp = tough.get(pid) if pos in A.SKILL_POS else None
            mult = A.matchup_mult(row, tp["hold"] if tp else 0)
            easy = row.get("easy", 0) if row else 0
            adj = sleeper_pts * (1 + W * (mult - 1) + easy)
            why = ""
            if not team:
                why = "Free agent / no team"
            elif not game:
                why = "BYE"
            elif status in A.OUT_STATUSES:
                why = status
            factor = 0.25 if status == "Doubtful" else 1.0
            lg_log = logs.get(pid, [])
            pts = [A.score(e["stats"], ss) for e in lg_log]
            notes = []
            if opp and pos in ("QB", "RB", "WR", "TE"):
                hurt = [x for x in inj.get(opp, {}).get("def", []) if x["status"] in ("Out", "IR", "Doubtful", "PUP", "Sus")]
                if hurt:
                    notes.append("Opp D banged up: " + ", ".join("%s %s (%s)" % (x["pos"], x["name"], x["status"]) for x in hurt[:4]))
            if team and pos in ("RB", "WR", "TE"):
                for x in inj.get(team, {}).get("off", []):
                    if x["pos"] == "QB" and x["status"] in ("Out", "IR", "Doubtful", "PUP", "Sus"):
                        notes.append("His QB %s is %s" % (x["name"], x["status"]))
            if gstate == "pre":  # hurt teammates: only useful before kickoff
                notes += A.teammate_notes(pid, pos, team, inj)
            if easy and sleeper_pts:
                notes.append("W Feast: %s, projection boosted %+d%%" % (A.matchup_text(pos, row), round(100 * (W * (mult - 1) + easy))))
            elif row and row.get("feast") and sleeper_pts:  # boost turned off (easy_matchup_boost 0): the label stays
                notes.append("W Feast: %s" % A.matchup_text(pos, row))
            if tp and row and row["mult"] < 1:
                notes.append("Handles tough Ds better than most %ss" % pos)
            return {
                "id": pid, "name": A.player_name(pid, pl) if pos != "DEF" else (pl.get("first_name", pid) + " " + pl.get("last_name", "")).strip(),
                "pos": pos, "fpos": A.player_fpos(pl, pos), "team": team, "status": status,
                "opp": opp, "home": game["home"] if game else None, "day": A.day_label(game["date"]) if game else "",
                "date": game["date"] if game else None,
                "sleeper": round(sleeper_pts * factor, 2), "adj": round(adj * factor, 2),
                "raw_sleeper": round(sleeper_pts, 2),
                "mult": mult, "easy": easy, "hold": tp["hold"] if tp else 0, "prk": pos_rank.get(pid),
                "rank": row["rank"] if row else None, "of": row["of"] if row else None,
                "matchup": A.matchup_text(pos, row), "available": why == "",
                "why": why, "notes": notes,
                "gp": len(pts), "avg": round(sum(pts) / len(pts), 1) if pts else None,
                "last3": round(sum(pts[-3:]) / len(pts[-3:]), 1) if pts else None,
                "reserve": pid in reserve, "taxi": pid in taxi,
                "locked": locked, "game_state": gstate, "actual": actual,
                # took the field this week (Sleeper marks game-day actives with gms_active)
                "played": locked and (A.played({"stats": live_stats.get(pid) or {}, "player_id": pid})
                                      or A.num((live_stats.get(pid) or {}).get("gms_active")) > 0),
                "left": A.game_left(game, gstate, now_et),
            }

        pool = {pid: info(pid) for pid in all_pids}
        startable = {pid: p for pid, p in pool.items() if not p["reserve"] and not p["taxi"]}
        for p in startable.values():
            p["value_adj"] = p["adj"] if p["available"] else -1
            p["value_sleeper"] = p["sleeper"] if p["available"] else -1
        set_starters = week_mu and any(x and x != "0" for x in (week_mu.get("starters") or []))
        cur = list((week_mu if set_starters else mine).get("starters") or [])
        cur += [None] * (len(slots) - len(cur))
        # players whose game has started can't move: starters stay put, bench stays benched
        preset = [c if (c and c != "0" and c in pool and pool[c]["locked"]) else None for c in cur]
        frozen = set(pid for pid, p in startable.items() if p["locked"])
        rec = A.fill_lineup(slots, startable, "value_adj", preset, frozen)
        rec_sleeper = A.fill_lineup(slots, startable, "value_sleeper", preset, frozen)

        def P(pid):
            if not pid or pid == "0":
                return None
            return pool.get(pid) or info(pid)

        rec_set = set(x for x in rec if x)
        cur_set = set(x for x in cur if x and x != "0")

        # ---- auto-subs: {starter: bench player whose points count if the starter doesn't play} ----
        subs = {a: b for a, b in A.auto_subs(mine_mu, mine).items() if a in cur_set and b in pool and b not in cur_set}

        def pts(p, key):  # projected final: real points so far plus the projection for what's left of the game
            return (p["actual"] or 0) + p[key] * p["left"] if p["locked"] else p[key]

        def slot_pts(x, key, ids):
            """A starter's projected points, counting his auto-sub when the sub isn't also starting."""
            b = subs.get(x)
            if not b or b in ids:
                return pts(P(x), key)
            p, q = P(x), P(b)
            st = A.sub_state(p)
            sub = pts(q, key) if A.sub_can_score(q) else 0.0
            if st == "in":
                return sub
            if st == "doubtful":  # a Doubtful starter counts 25% of his projection; the sub covers the rest
                return pts(p, key) + 0.75 * sub
            return pts(p, key)

        def slot_live(x):
            """Real points so far in a starter's slot (his auto-sub's, once it's clear he isn't playing)."""
            p, b = P(x), subs.get(x)
            if b and A.sub_state(p) == "in":
                return (P(b)["actual"] or 0) if P(b)["locked"] else 0.0
            return (p["actual"] or 0) if p["locked"] else 0.0

        lineup = []
        for i, s in enumerate(slots):
            r_id = rec[i] if A.SLOT_ELIG.get(s) else (cur[i] if cur[i] != "0" else None)
            entry = {"slot": s, "label": A.SLOT_LABEL.get(s, s), "rec": P(r_id), "cur": P(cur[i]),
                     "sleeper": P(rec_sleeper[i])}
            if cur[i] in subs:
                entry["autosub"] = {"player": P(subs[cur[i]]), "state": A.sub_state(P(cur[i])),
                                    "adj": round(slot_pts(cur[i], "adj", ()), 2),
                                    "sleeper": round(slot_pts(cur[i], "sleeper", ()), 2)}
            lineup.append(entry)
        bench = sorted([p for pid, p in pool.items() if pid not in rec_set and not p["reserve"] and not p["taxi"]],
                       key=lambda p: (-p["adj"], p["name"]))
        stash = sorted([p for p in pool.values() if p["reserve"] or p["taxi"]], key=lambda p: p["name"])

        # ---- alerts -------------------------------------------------------------------
        alerts = []
        for i, s in enumerate(slots):
            c = P(cur[i])
            if c is not None and c["locked"]:
                continue  # game already started, nothing to do
            b = P(subs.get(cur[i]))
            if b is not None:
                # this starter has an auto-sub: say who covers him, and flag a sub that can't
                lbl = A.SLOT_LABEL.get(s, s)
                ok = A.sub_can_score(b)
                if not ok:
                    alerts.append({"level": "bad", "text": "%s's auto-sub %s %s. Pick a different auto-sub." % (
                        c["name"], b["name"], "didn't play" if b["locked"] else "is " + (b["why"] if b["why"] != "BYE" else "on a bye"))})
                elif not b["locked"] and b["date"] and c["date"] and b["date"] > c["date"]:
                    alerts.append({"level": "bad", "text": "%s's auto-sub %s plays after him (%s vs %s), so the sub can't kick in." % (
                        c["name"], b["name"], b["day"], c["day"])})
                elif not c["available"]:
                    alerts.append({"level": "warn", "text": "%s is %s at %s; his auto-sub %s scores for him (%.1f)." % (
                        c["name"], c["why"] if c["why"] != "BYE" else "on a bye", lbl, b["name"], pts(b, "sleeper"))})
                    continue
                elif c["status"] == "Doubtful":
                    alerts.append({"level": "warn", "text": "%s is Doubtful (%s game); auto-sub %s (%s) covers him if he sits." % (
                        c["name"], c["day"] or "?", b["name"], b["day"] or "?")})
                    continue
                if ok and c["available"]:
                    alerts.append({"level": "info", "text": "Auto-sub set: %s (%s, %.1f) covers %s (%s)%s." % (
                        b["name"], b["day"] or "?", pts(b, "sleeper"), c["name"], c["day"] or "?",
                        " if he's ruled out" if c["status"] == "Questionable" else "")})
                if c["status"] == "Questionable" and ok:
                    continue  # covered: no need to watch the inactives
            if c is None:
                alerts.append({"level": "bad", "text": "Empty %s slot in your Sleeper lineup." % A.SLOT_LABEL.get(s, s)})
            elif not c["available"]:
                alerts.append({"level": "bad", "text": "%s is starting at %s but is %s." % (c["name"], A.SLOT_LABEL.get(s, s), c["why"] if c["why"] != "BYE" else "on a bye")})
            elif c["status"] == "Doubtful":
                alerts.append({"level": "bad", "text": "%s is Doubtful and in your lineup." % c["name"]})
            elif c["status"] == "Questionable":
                opts = [] if b is not None else A.sub_options(s, c, [p for p in bench if p["id"] not in cur_set])
                alerts.append({"level": "warn", "text": "%s is Questionable (%s game). Check the inactives before kickoff%s." % (
                    c["name"], c["day"] or "?",
                    ", or set an auto-sub: %s (%s, %.1f) plays earlier" % (opts[0]["name"], opts[0]["day"], opts[0]["sleeper"]) if opts else "")})
            elif c["raw_sleeper"] == 0 and c["pos"] != "DEF":
                alerts.append({"level": "warn", "text": "%s is starting with a 0.0 Sleeper projection." % c["name"]})
        ins = [P(x) for x in rec if x and x not in cur_set]
        outs = [P(x) for x in cur if x and x != "0" and x not in rec_set]
        if ins or outs:
            # a benched starter with an auto-sub was worth his sub's points, not nothing
            gain = sum(p["adj"] for p in ins) - sum(slot_pts(p["id"], "adj", cur_set) if p["id"] in subs else p["adj"]
                                                    for p in outs if p["available"] or p["id"] in subs)
            alerts.append({"level": "change", "text": "Lineup change: start %s; sit %s (about %+.1f pts)." % (
                ", ".join("%s (%.1f)" % (p["name"], p["adj"]) for p in ins) or "-",
                ", ".join("%s (%s)" % (p["name"], ("%.1f" % p["adj"]) if p["available"] else p["why"]) for p in outs) or "-", gain)})
        a_only = [x for x in rec if x and x not in set(rec_sleeper)]
        s_only = [x for x in rec_sleeper if x and x not in rec_set]
        if a_only or s_only:
            alerts.append({"level": "call", "text": "Matchup call: Sleeper's projections alone would start %s; the matchup data prefers %s. Close one, your call." % (
                ", ".join("%s (%.1f, %s)" % (P(x)["name"], P(x)["sleeper"], P(x)["matchup"] or "no data") for x in s_only),
                ", ".join("%s (%.1f, %s)" % (P(x)["name"], P(x)["sleeper"], P(x)["matchup"] or "no data") for x in a_only))})
        # smash spots on the bench that came close: worth a look even with a lower number
        for p in bench:
            if not p["easy"] or not p["available"] or p["locked"]:
                continue
            spots = [(i, P(rec[i])) for i, s in enumerate(slots) if rec[i] and not P(rec[i])["locked"]
                     and (A.SLOT_ELIG.get(s) or set()).intersection(p.get("fpos") or [p["pos"]])]
            if not spots:
                continue
            i, q = min(spots, key=lambda t: (t[1]["adj"], t[0]))
            if q["adj"] - p["adj"] <= SMASH_GAP:
                alerts.append({"level": "call", "text": "W Feast: %s (%.1f) faces %s, the %s. Worth a look over %s (%.1f) at %s." % (
                    p["name"], p["adj"], p["opp"], p["matchup"], q["name"], q["adj"], A.SLOT_LABEL.get(slots[i], slots[i]))})
        # Out (or IR) right now, but Sleeper still projects him over a starter: he may be cleared by kickoff
        for p in sorted(bench + [q for q in stash if q["reserve"]], key=lambda p: (-p["adj"], p["name"])):
            if p["status"] not in A.RETURN_STATUSES or p["locked"] or not p["date"] or p["adj"] < RETURN_MIN:
                continue
            spots = [(i, P(rec[i])) for i, s in enumerate(slots) if rec[i] and not P(rec[i])["locked"]
                     and (A.SLOT_ELIG.get(s) or set()).intersection(p.get("fpos") or [p["pos"]])]
            if not spots:
                continue
            i, q = min(spots, key=lambda t: (t[1]["adj"], t[0]))
            if p["adj"] > q["adj"]:
                alerts.append({"level": "return", "text": "%s is %s right now, but Sleeper still projects him for %.1f, more than %s (%.1f) at %s. "
                               "Check his status before his %s game; if he's cleared, start him%s." % (
                                   p["name"], p["status"], p["adj"], q["name"], q["adj"], A.SLOT_LABEL.get(slots[i], slots[i]),
                                   p["day"] or "?", " (he's in your IR slot, so activate him first)" if p["reserve"] else "")})
        # Defense check: the defense in the lineup is one of the worst this season, or faces one of the best offenses
        def_ranks = None
        for i, s in enumerate(slots):
            p = P(rec[i]) if s == "DEF" else None
            if p is None or p["locked"] or not p["available"]:
                continue
            def_ranks = def_ranks or A.def_ranks(logs, ss)
            why = A.def_swap_reason(p, def_ranks, DEF_N)
            if why:
                alerts.append({"level": "warn", "text": "Defense check: %s %s. Consider swapping your defense this week." % (p["name"], why)})
        # Waivers: a starter (or defense) projected under FA_MIN. The recommendation already took the best bench option,
        # so nothing on the roster beats him; point to free agency (no specific pickups)
        weak = []
        for i, s in enumerate(slots):
            p = P(rec[i]) if rec[i] else None
            if p and not p["locked"] and p["adj"] < FA_MIN:
                weak.append("%s (%.1f) at %s" % (p["name"], p["adj"], A.SLOT_LABEL.get(s, s)))
        if weak:
            alerts.append({"level": "wire", "text": "%s %s under %g, and nothing on your bench does better. Check free agency for a better option." % (
                " and ".join([", ".join(weak[:-1]), weak[-1]] if len(weak) > 1 else weak), "projects" if len(weak) == 1 else "project", FA_MIN)})
        # Kyle Pitts alert (BP-45, a joke): any roster with Kyle Pitts gets one. It counts in the red bubble like a swap
        # (benched, playable and projected over the TE in the current lineup); otherwise it's "quiet" (shown, no bubble)
        kp = pool.get(A.PITTS_ID)
        te_i = slots.index("TE") if "TE" in slots else None
        if KP_ON and kp and te_i is not None:
            te = P(cur[te_i])
            diff = kp["adj"] - (te["adj"] if te else 0.0)
            lead = "We see you have Kyle Pitts Sr. on your team. We never recommend playing him in any situation whatsoever, "
            if A.PITTS_ID in cur_set and kp["locked"]:  # his game has started (or is over): too late to sit him
                text = "We see you played Kyle Pitts Sr. Good luck with that."
            elif A.PITTS_ID in cur_set:
                text = lead + "and yet there he is in your lineup, projected for %.1f. Bold move." % kp["adj"]
            elif diff > 0:
                text = lead + "but he is projected to score %.1f more than your current tight end%s." % (
                    diff, (" (%s, %.1f)" % (te["name"], te["adj"])) if te else " (your TE slot is empty)")
            else:
                text = lead + "and for once the numbers agree: he is projected to score %.1f less than your current tight end (%s, %.1f)." % (
                    -diff, te["name"], te["adj"])
            quiet = (A.PITTS_ID in cur_set or diff <= 0 or kp["locked"] or not kp["available"] or kp["reserve"] or kp["taxi"]
                     or bool(te and te["locked"]))
            alerts.append({"level": "pitts", "text": text, "quiet": quiet})
        for x in rec:
            p = P(x)
            if p and p["locked"]:
                continue
            if p and p["rank"] and p["rank"] <= 3 and p["pos"] != "DEF":
                tp = tough.get(p["id"]) if p["hold"] else None
                alerts.append({"level": "info", "text": "%s faces %s (%s).%s" % (p["name"], p["opp"], p["matchup"], (
                    " He handles tough defenses better than most, so the matchup counts against him less.") if tp else "")})
            if p and any(n.startswith("His QB") for n in p["notes"]):
                alerts.append({"level": "warn", "text": "%s: %s" % (p["name"], [n for n in p["notes"] if n.startswith("His QB")][0])})
        early = [P(x) for x in rec if x and not P(x)["locked"] and P(x)["day"] in ("Thu", "Fri", "Wed")]
        done = [P(x) for x in cur if x and x != "0" and P(x)["locked"]]
        if done:
            alerts.append({"level": "info", "text": "Already played (locked): " + ", ".join(
                "%s %.1f%s" % (p["name"], p["actual"] or 0, " live" if p["game_state"] == "live" else "") for p in done)})
        if early:
            alerts.append({"level": "info", "text": "Plays before Sunday (lock early): " + ", ".join("%s (%s)" % (p["name"], p["day"]) for p in early)})
        for a, b in subs.items():
            if b in rec_set and not P(b)["locked"]:
                alerts.append({"level": "info", "text": "The recommendation starts %s, your auto-sub for %s. Pick a new auto-sub after the swap." % (
                    P(b)["name"], P(a)["name"])})
        ir_slots = int((lg.get("settings") or {}).get("reserve_slots") or 0)
        if ir_slots and len(reserve) < ir_slots:
            can_ir = [p for p in bench if p["status"] in ("IR", "Out", "PUP", "Doubtful", "Sus")]
            if can_ir:
                alerts.append({"level": "info", "text": "Open IR spot (%d/%d used). Eligible: %s." % (len(reserve), ir_slots, ", ".join("%s (%s)" % (p["name"], p["status"]) for p in can_ir))})
        if added or dropped:
            alerts.append({"level": "info", "text": "Roster changes since last run: %s%s" % (
                ("added " + ", ".join(A.player_name(p, players.get(p)) for p in added)) if added else "",
                ("; dropped " + ", ".join(A.player_name(p, players.get(p)) for p in dropped)) if dropped else "")})

        # ---- week recaps for this league ------------------------------------------------
        for w in done_weeks:
            saved = recap_saved.get(w)
            if saved and w != done_weeks[-1] and lid in saved["leagues"]:
                recap_new[w][lid] = saved["leagues"][lid]
                continue
            try:
                recap_new[w][lid] = R.league_week(w, lg, mine, rosters, users, slots, recap_ctx)
            except Exception as e:  # a recap never stops the lineup page from building
                print("  ! week %d recap for %s failed: %s" % (w, short, e))
                if saved and lid in saved["leagues"]:
                    recap_new[w][lid] = saved["leagues"][lid]
            if recap_new[w].get(lid):  # the league's Sleeper name, for the owner's Admin Stats team list
                recap_new[w][lid].setdefault("league", lg.get("name") or "")

        # ---- fantasy opponent ---------------------------------------------------------
        opp_info = None
        if mine_mu and mine_mu.get("matchup_id") is not None:
            o = next((m for m in mu if m.get("matchup_id") == mine_mu["matchup_id"] and m.get("roster_id") != mine["roster_id"]), None)
            if o:
                oro = roster_ids.get(o["roster_id"], {})
                ou = users.get(oro.get("owner_id"), {})
                o_proj = 0.0
                o_live = 0.0  # real points so far from their starters whose games have started
                o_started = False

                def opp_player(pid):
                    """(projected final, real points so far, game started, sub_state fields) for one of their players."""
                    opl = players.get(pid) or {}
                    oteam = pid if pid.isalpha() else opl.get("team")
                    ogame = sched.game(week, oteam) if oteam else None
                    ostate = A.game_state(ogame, today)
                    pj = A.score((proj.get(pid) or {}).get("stats"), ss)
                    locked = ostate in ("live", "final")
                    stats = live_stats.get(pid) or {}
                    st = injury_of(pid, ostate)
                    fields = {"locked": locked, "game_state": ostate, "status": st,
                              "available": bool(ogame) and st not in A.OUT_STATUSES,
                              "played": locked and (A.played({"stats": stats, "player_id": pid}) or A.num(stats.get("gms_active")) > 0)}
                    if locked:
                        now_pts = A.score(stats, ss)
                        return now_pts + pj * A.game_left(ogame, ostate, now_et), now_pts, True, fields
                    return pj, 0.0, False, fields

                # their auto-subs count once it's clear the starter isn't playing (same rule as for you)
                o_starters = [x for x in (o.get("starters") or []) if x and x != "0"]
                o_subs = {a: b for a, b in A.auto_subs(o, oro).items() if a in o_starters and b not in o_starters}
                o_subs_in = []
                for pid in o_starters:
                    pj, now_pts, began, fields = opp_player(pid)
                    if pid in o_subs and A.sub_state(fields) == "in":
                        pj, now_pts, sub_began, sub_fields = opp_player(o_subs[pid])
                        if not A.sub_can_score(sub_fields):
                            pj = now_pts = 0.0
                        began = began or sub_began
                        o_subs_in.append("%s for %s" % (A.player_name(o_subs[pid], players.get(o_subs[pid])), A.player_name(pid, players.get(pid))))
                    o_proj += pj
                    o_live += now_pts
                    o_started = o_started or began
                ost = oro.get("settings") or {}
                opp_info = {
                    "team": (ou.get("metadata") or {}).get("team_name") or ou.get("display_name") or "Opponent",
                    "owner": ou.get("display_name", ""),
                    "proj": round(o_proj, 1),
                    "live": round(o_live, 1), "started": o_started,
                    "subs_in": o_subs_in,
                    "record": rec_str({"wins": ost.get("wins", 0), "losses": ost.get("losses", 0)}),
                }
        st = mine.get("settings") or {}
        me_u = users.get(user_id, {})
        out_leagues.append({
            "id": lid, "name": lg["name"], "short": short, "format": A.league_format(lg),
            "team_name": (me_u.get("metadata") or {}).get("team_name") or me_u.get("display_name") or "",
            "record": rec_str(st),
            "pf": round(num(st.get("fpts")) + num(st.get("fpts_decimal")) / 100, 1),
            # a past week can't be changed any more, so only its notes are kept
            "lineup": lineup, "bench": bench, "stash": stash, "opponent": opp_info,
            # past weeks keep only notes, plus the Kyle Pitts alert, which stays no matter what (BP-47)
            "alerts": [a for a in alerts if a["level"] in ("info", "pitts")] if week < current_week else alerts,
            # an auto-sub counts for its starter wherever that starter is still in the lineup
            "proj_rec": round(sum(slot_pts(x, "adj", rec_set) for x in rec if x), 1),
            "proj_rec_sleeper": round(sum(slot_pts(x, "sleeper", rec_set) for x in rec if x), 1),
            "proj_cur": round(sum(slot_pts(x, "sleeper", cur_set) for x in cur if x and x != "0"), 1),
            "any_locked": any(P(x)["locked"] for x in cur if x and x != "0"),
            # real points so far; locked starters are the same in every lineup view
            "live_pts": round(sum(slot_live(x) for x in cur if x and x != "0"), 1),
            "scoring": {k: ss.get(k) for k in ("rec", "pass_td", "bonus_rec_te", "pass_int", "fum_lost")},
            "ss": {k: v for k, v in ss.items() if v},  # full scoring, for the player pop-up's stat lines
            # the league allows auto-subs, but Sleeper's API doesn't say who anyone picked
            "auto_subs": num((lg.get("settings") or {}).get("max_subs")) > 0,
        })

    os.makedirs(DATA, exist_ok=True)
    if not other_week:
        with open(snapshot_path, "w") as f:
            json.dump(new_snap, f)
    for w, lw in recap_new.items():
        if lw:
            R.save(DATA, tag, season, w, lw)
    recaps = R.page_blob(DATA, tag, season, [L["id"] for L in out_leagues], owner=not other)
    # season review (BP-42). It's meant for after the fantasy season, once every league's championship is decided.
    # season_review_users (config) get it any time, to test it; season_review_all: true turns it on for everyone else,
    # but only once all of their leagues are done. The data below is built for both, and for every page with recaps,
    # since the weekly review's Trades tab uses the trades and waiver counts (txs) all season.
    early = tag in {str(u).lower() for u in cfg.get("season_review_users", [])}
    if recaps.get("weeks") and med_by_lid:
        recaps["med"] = med_by_lid
    if recaps.get("weeks"):
        # next season preview: league type (Sleeper settings.type: 0 redraft, 1 keeper, 2 dynasty) and rostered players' ages
        types = {lg["league_id"]: (lg.get("settings") or {}).get("type") for lg in leagues}
        recaps["ltype"] = {L["id"]: types.get(L["id"]) for L in out_leagues}
        # first playoff week per league: records everywhere are the regular season (weeks before it)
        recaps["pstart"] = {lg["league_id"]: (lg.get("settings") or {}).get("playoff_week_start") for lg in leagues if lg["league_id"] in recaps["ltype"]}
        pids = set()
        for L in out_leagues:
            for s in L["lineup"]:
                for k in ("rec", "cur", "sleeper"):
                    if s.get(k):
                        pids.add(s[k]["id"])
            for p in L["bench"] + L["stash"]:
                pids.add(p["id"])
        recaps["ages"] = {pid: {"age": players[pid].get("age"), "exp": players[pid].get("years_exp")}
                          for pid in pids if players.get(pid) and players[pid].get("age")}
        # final standings, playoff place and your draft picks, per league (BP-42 season review); never stops the build
        me_id = me.get("user_id")
        fin, picks, adds, firsts, txs, pstr = {}, {}, {}, {}, {}, {}
        pos_of = lambda pid: "DEF" if str(pid).isalpha() else A.player_pos(players.get(pid) or meta.get(pid))
        def name_of(pid):
            pl = players.get(pid) or meta.get(pid)
            if str(pid).isalpha():
                return ((pl or {}).get("first_name", pid) + " " + (pl or {}).get("last_name", "")).strip()
            return A.player_name(pid, pl)
        for lg in leagues:
            lid = lg["league_id"]
            if lid not in recaps["ltype"]:
                continue
            try:
                ros = S.rosters(lid)
                mr = next((r for r in ros if r.get("owner_id") == me_id or me_id in (r.get("co_owners") or [])), None)
                if not mr:
                    continue
                sett = lambda r: r.get("settings") or {}
                pf = lambda r: num(sett(r).get("fpts")) + num(sett(r).get("fpts_decimal")) / 100.0
                stand = sorted(ros, key=lambda r: (num(sett(r).get("wins")), -num(sett(r).get("losses")), pf(r)), reverse=True)
                rid = mr.get("roster_id")
                br = S.winners_bracket(lid)
                try:  # toilet bowl (Sleeper's losers bracket): your finished games there, for teams that missed the playoffs
                    lb = [m for m in S.losers_bracket(lid) if rid in (m.get("t1"), m.get("t2")) and m.get("w")]
                except Exception:
                    lb = []
                place = None
                for m in br:
                    if m.get("p") and m.get("w") and rid in (m.get("w"), m.get("l")):
                        place = m["p"] if m["w"] == rid else m["p"] + 1
                ms = sett(mr)
                # playoff weeks where this team had a real (winners-bracket) game; other playoff weeks (eliminated, missed
                # the playoffs, a bye) don't count in the season review (E, 2027-01-01). Sleeper playoff_round_type:
                # 0 = one week a round, 1 = two-week championship, 2 = two weeks a round.
                ps0 = int(num((lg.get("settings") or {}).get("playoff_week_start")))
                rtype = int(num((lg.get("settings") or {}).get("playoff_round_type")))
                last_r = max([int(num(m.get("r"))) for m in br] or [0])
                def r_weeks(r):
                    if rtype == 2:
                        return [ps0 + 2 * (r - 1), ps0 + 2 * (r - 1) + 1]
                    return [ps0 + r - 1, ps0 + r] if rtype == 1 and r == last_r else [ps0 + r - 1]
                pw_ = sorted({w for m in br if rid in (m.get("t1"), m.get("t2")) for w in r_weeks(int(num(m.get("r"))))}) if ps0 else []
                # is this team's season over? league decided, missed the playoffs, or no bracket game left for it
                by_id = {m.get("m"): m for m in br}
                def waits(m):  # an unfilled slot of match m that this team's result feeds
                    for k in ("t1", "t2"):
                        src = m.get(k + "_from") or {}
                        if m.get(k) is None and src:
                            s_ = by_id.get(src.get("w") or src.get("l"))
                            if s_ and rid in (s_.get("t1"), s_.get("t2")) and (s_.get("w") is None or s_.get("w" if "w" in src else "l") == rid):
                                return True
                    return False
                alive = any((rid in (m.get("t1"), m.get("t2")) and not m.get("w")) or waits(m) for m in br)
                league_done = any(m.get("p") == 1 and m.get("w") for m in br) or lg.get("status") == "complete"
                team_done = league_done or (bool(ps0) and current_week >= ps0 and bool(br) and not alive)
                # A toilet bowl can advance the LOSER, so Sleeper's bracket "w" isn't always who outscored whom: score each
                # game from the matchups of its round's weeks instead
                tw = tl = 0
                for m in lb:
                    opp = m["t2"] if m.get("t1") == rid else m.get("t1")
                    me_p = op_p = 0.0
                    for w in r_weeks(int(num(m.get("r")))):
                        try:
                            pts = {x.get("roster_id"): num(x.get("points")) for x in S.matchups(lid, w, done=w < current_week - 1) or []}
                        except Exception:
                            pts = {}
                        me_p += pts.get(rid, 0)
                        op_p += pts.get(opp, 0)
                    if me_p or op_p:
                        tw += me_p > op_p
                        tl += me_p < op_p
                fin[lid] = {"tw": tw, "tl": tl,
                            "pweeks": pw_, "cw": (r_weeks(last_r)[0] if ps0 and last_r else None), "done": team_done, "league_done": league_done,"place": place, "final": any(m.get("p") == 1 and m.get("w") for m in br),
                            "playoffs": any(rid in (m.get("t1"), m.get("t2")) for m in br),
                            # playoff games won and lost (winners bracket, incl. placement games)
                            "pw": sum(1 for m in br if m.get("w") == rid and rid in (m.get("t1"), m.get("t2"))),
                            "pl": sum(1 for m in br if m.get("l") == rid and rid in (m.get("t1"), m.get("t2"))),
                            "reg": stand.index(mr) + 1, "pf_rank": sorted(ros, key=pf, reverse=True).index(mr) + 1, "n": len(ros),
                            # knocked out of the title run: lost a winners-bracket game that wasn't a placement game
                            "title_out": any(m.get("l") == rid and not m.get("p") for m in br) or (team_done and not any(rid in (m.get("t1"), m.get("t2")) for m in br)),
                            "w": num(ms.get("wins")), "l": num(ms.get("losses")), "t": num(ms.get("ties")), "pf": round(pf(mr), 2)}
                # waiver claims and free-agent adds that landed on your roster, by the week of the add (first add wins),
                # plus every team's trades, claims, adds and FAAB spent (Trades & Waivers), and your trades in full
                got, trades = {}, []
                act = {r["roster_id"]: {"tr": 0, "wv": 0, "fa": 0, "faab": 0} for r in ros}
                dropped, picked, drop_wks = {}, {}, {}
                wk_me = {}  # week -> your trades, claims, adds, FAAB that week (weekly review Trades tab)
                wks = sorted(int(k) for k in recaps.get("weeks", {}))
                mus = {w: S.matchups(lid, w, done=w < current_week - 1) for w in wks}
                for w in wks:
                    for t in S.transactions(lid, w, done=w < current_week - 1):
                        if t.get("status") != "complete":
                            continue
                        ty, ta, td = t.get("type"), t.get("adds") or {}, t.get("drops") or {}
                        if ty in ("waiver", "free_agent"):
                            for r in set(ta.values()):
                                if r in act:
                                    act[r]["wv" if ty == "waiver" else "fa"] += 1
                                    if ty == "waiver":
                                        act[r]["faab"] += num((t.get("settings") or {}).get("waiver_bid"))
                                    if r == rid:
                                        m_ = wk_me.setdefault(w, {"tr": 0, "wv": 0, "fa": 0, "faab": 0})
                                        m_["wv" if ty == "waiver" else "fa"] += 1
                                        bid = num((t.get("settings") or {}).get("waiver_bid")) if ty == "waiver" else 0
                                        m_["faab"] += bid
                                        # your pickups that week: who, how, the bid and who you dropped (points since added below)
                                        drop = [name_of(p) for p, r3 in td.items() if r3 == rid]
                                        for p, r2 in ta.items():
                                            if r2 == rid:
                                                m_.setdefault("adds", []).append([str(p), name_of(p), pos_of(p), "wv" if ty == "waiver" else "fa", bid, ", ".join(drop)])
                            for pid, r in ta.items():
                                if r == rid and str(pid) not in got:
                                    got[str(pid)] = w
                            for pid, r in td.items():  # players you let go (last drop wins), for "players you dropped"
                                if r == rid:
                                    dropped[str(pid)] = w
                                    drop_wks.setdefault(str(pid), []).append(w)
                            for pid, r in ta.items():  # who picked them up later
                                if str(pid) in dropped and r != rid:
                                    picked[str(pid)] = r
                        elif ty == "trade":
                            rids = t.get("roster_ids") or []
                            for r in rids:
                                if r in act:
                                    act[r]["tr"] += 1
                            if rid in rids:
                                wk_me.setdefault(w, {"tr": 0, "wv": 0, "fa": 0, "faab": 0})["tr"] += 1
                            dp = t.get("draft_picks") or []
                            # every trade in the league (friends like to trade): what each team got, from whom
                            trades.append({"w": w, "ts": t.get("created"), "me": rid in rids, "sides": [{
                                "r": r, "got": [[str(p), name_of(p), pos_of(p), td.get(p)] for p, r2 in ta.items() if r2 == r],
                                "picks": [[d.get("season"), d.get("round"), d.get("previous_owner_id"), d.get("roster_id")] for d in dp if d.get("owner_id") == r],
                                "faab": sum(num(b.get("amount")) * (1 if b.get("receiver") == r else -1)
                                            for b in (t.get("waiver_budget") or []) if r in (b.get("sender"), b.get("receiver")))} for r in rids]})
                adds[lid] = got
                # trade scorecard: starter points after the trade, for you (players you got) and for the team that got
                # each player you sent
                start_pts, roster_pts = {}, {}  # (week, roster) -> {pid: pts as a starter} / {pid: pts on the roster, bench too}
                for w, mu in mus.items():
                    for m in mu:
                        pp = m.get("players_points") or {}
                        roster_pts[(w, m.get("roster_id"))] = {str(p): num(pp.get(p)) for p in (m.get("players") or []) if p}
                        start_pts[(w, m.get("roster_id"))] = {str(p): num(pp.get(p)) for p in (m.get("starters") or []) if p and p != "0"}
                for w0, m_ in wk_me.items():  # starter points for you while he was yours, and the week you dropped him (0 = kept)
                    for a_ in m_.get("adds", []):
                        dw = min([d for d in drop_wks.get(a_[0], []) if d >= w0] or [0])
                        a_.append(round(sum(start_pts.get((w, rid), {}).get(a_[0], 0) for w in wks if w >= w0 and (not dw or w < dw)), 2))
                        a_.append(dw)
                        a_.append(round(sum(roster_pts.get((w, rid), {}).get(a_[0], 0) for w in wks if w >= w0 and (not dw or w < dw)), 2))
                # trade scoring (BP-42 tweaks): draft picks earn points per week since the trade (1st 11, 2nd 6, 3rd 3,
                # 4th 2, config trade_pick_points). In dynasty leagues a player who was hurt when traded earns his average
                # from before the trade (config trade_injured_default, 6, with none) each week his NFL team plays until he
                # plays again. Sleeper only gives today's injury status, so "hurt when traded" = he missed his team's last
                # game before the trade week (no stat line that week while his team played).
                pick_val = [num(v) for v in cfg.get("trade_pick_points", [8, 4, 2, 1])]
                # a pick in the next draft after the trade gets full points; later drafts (2+ drafts away) get
                # trade_future_pick_factors: 75% for the draft after that, 50% for any later one. The next draft is this
                # season's if the trade came before it, else next season's.
                fut_f = [num(x) for x in cfg.get("trade_future_pick_factors", [0.75, 0.5])]
                pick_wks = num(cfg.get("trade_pick_weeks", 16))
                lg_season = int(num(lg.get("season") or season))
                try:
                    dr = S.draft(lg["draft_id"]) if lg.get("draft_id") else {}
                except Exception:
                    dr = {}
                dr_done = dr.get("status") == "complete"
                dr_at = num(dr.get("last_picked") or dr.get("start_time")) if dr_done else 0
                # used picks: who each pick of this season's draft became. A traded pick is (season, round, original
                # owner); the draft maps slots to original owners, and its picks list round + draft_slot + player.
                used = {}
                if dr_done:
                    s2r = {int(num(v)): int(num(k)) for k, v in (dr.get("slot_to_roster_id") or {}).items()}
                    try:
                        dps = S.draft_picks(lg["draft_id"])
                        per = int(num((dr.get("settings") or {}).get("teams"))) or len(s2r) or 1
                        for x in dps:
                            if x.get("player_id"):
                                # exact pick as round.pick, e.g. 1.03 (pick within the round from the overall pick_no)
                                rp = "%d.%02d" % (int(num(x.get("round"))), (int(num(x.get("pick_no"))) - 1) % per + 1)
                                used[(int(num(x.get("round"))), int(num(x.get("draft_slot"))))] = (str(x["player_id"]), x.get("roster_id"), rp)
                    except Exception:
                        used = {}
                def next_draft(ts):
                    return lg_season if (not dr_done or (dr_at and num(ts) and num(ts) < dr_at)) else lg_season + 1
                inj_def = num(cfg.get("trade_injured_default", 6))
                team_wks = {}
                for log_ in logs.values():
                    for e in log_:
                        team_wks.setdefault(e.get("team"), set()).add(e["week"])
                pid_wk_pts = {}  # (week, pid) -> league-scored points, whoever rostered him
                for (w, r), pts in roster_pts.items():
                    for p, v in pts.items():
                        pid_wk_pts[(w, p)] = v
                def hurt_credit(pid, tw):
                    log_ = logs.get(pid, [])
                    played = {e["week"] for e in log_}
                    tm = (players.get(pid) or {}).get("team") or (log_[-1].get("team") if log_ else None)
                    tplay = team_wks.get(tm, set())
                    prior = [w for w in sorted(tplay) if w < tw]
                    if not prior or prior[-1] in played:
                        return 0, 0
                    back = min([w for w in played if w >= tw] or [0])
                    out = [w for w in wks if w >= tw and (not back or w < back) and w in tplay]
                    pre = [pid_wk_pts[(w, pid)] for w in sorted(played) if w < tw and (w, pid) in pid_wk_pts]
                    avg = sum(pre) / len(pre) if pre else inj_def
                    return round(avg * len(out), 2), len(out)
                def age_at(pid, ts):  # the player's age on the trade date, 1 decimal (Sleeper birth_date; else his current age)
                    pl = players.get(pid) or {}
                    try:
                        b = dt.date.fromisoformat(str(pl.get("birth_date"))[:10])
                        d = dt.datetime.utcfromtimestamp(num(ts) / 1000.0).date() if num(ts) else dt.date.today()
                        return int((d - b).days / 365.25 * 10) / 10.0  # one decimal, rounded down (27.9 stays 27.9)
                    except (ValueError, TypeError, OverflowError, OSError):
                        return pl.get("age") or 0
                for tr in trades:
                    nw = sum(1 for w in wks if w >= tr["w"])
                    for sd in tr["sides"]:
                        for g in sd["got"]:
                            # total points since the trade for the team that got him (bench included, E 2027-01-01)
                            g.append(round(sum(roster_pts.get((w, sd["r"]), {}).get(g[0], 0) for w in wks if w >= tr["w"]), 2))
                            cr, n_ = hurt_credit(g[0], tr["w"]) if types.get(lid) == 2 and not str(g[0]).isalpha() else (0, 0)
                            g[4] = round(g[4] + cr, 2)
                            g.extend([cr, n_, 0 if str(g[0]).isalpha() else age_at(g[0], tr.get("ts"))])
                        for pk in sd["picks"]:
                            orig = pk.pop(3)
                            rd = int(num(pk[1]))
                            far = max(0, int(num(pk[0])) - next_draft(tr.get("ts")))  # drafts past the next one
                            # a pick this team used in a finished draft scores the drafted player's real points (bench too) for
                            # them since the trade; if they flipped it before the draft, it keeps the estimate
                            u = None
                            if dr_done and str(pk[0]) == str(lg_season) and num(tr.get("ts")) < dr_at:
                                u = used.get((rd, s2r.get(orig)))
                            if u and u[1] == sd["r"]:
                                pk.append(round(sum(roster_pts.get((w, sd["r"]), {}).get(u[0], 0) for w in wks if w >= tr["w"]), 2))
                                pk.extend([0, [u[0], name_of(u[0]), pos_of(u[0]), age_at(u[0], tr.get("ts")), u[2]]])
                            else:
                                # flat: the weekly rate x trade_pick_weeks (16, about a fantasy season), whenever the trade was
                                pk.append(round(pick_wks * (pick_val[rd - 1] if 1 <= rd <= len(pick_val) else 0) * ([1] + fut_f)[min(far, len(fut_f))], 2))
                                pk.extend([far, 0])
                lu = {u["user_id"]: u for u in S.league_users(lid)}
                tname = {r["roster_id"]: (((lu.get(r.get("owner_id")) or {}).get("metadata") or {}).get("team_name")
                                          or (lu.get(r.get("owner_id")) or {}).get("display_name") or "Team %s" % r["roster_id"]) for r in ros}
                for tr in trades:  # roster ids -> team names (and "me" on your side)
                    for sd in tr["sides"]:
                        sd["me"] = sd["r"] == rid
                        sd["team"] = tname.get(sd.pop("r"), "another team")
                        for g in sd["got"]:
                            g[3] = tname.get(g[3], "")
                        for pk in sd["picks"]:
                            pk[2] = tname.get(pk[2], "")
                # players you dropped and what they did after (half-PPR points in later weeks, any team or none), and
                # starter points for whoever picked them up
                drops = []
                for pid, w0 in dropped.items():
                    if pid in got and got[pid] > w0:
                        continue  # you picked him back up
                    later = [e for e in logs.get(pid, []) if e["week"] > w0]
                    pr_ = picked.get(pid)
                    drops.append([pid, name_of(pid), pos_of(pid), w0, round(sum(e["pts_half"] for e in later), 1), len(later),
                                  tname.get(pr_, "") if pr_ else "", round(sum(start_pts.get((w, pr_), {}).get(pid, 0) for w in wks if w > w0), 1) if pr_ else 0])
                drops.sort(key=lambda d: -d[4])
                rk = lambda f: 1 + sum(1 for r in act if f(act[r]) > f(act[rid]))
                txs[lid] = {"me": act.get(rid), "n": len(act), "trades": trades, "wk": wk_me, "drops": drops[:25],
                            "rank_tr": rk(lambda a: a["tr"]), "rank_add": rk(lambda a: a["wv"] + a["fa"]),
                            "avg_tr": round(sum(a["tr"] for a in act.values()) / max(1, len(act)), 1),
                            "avg_add": round(sum(a["wv"] + a["fa"] for a in act.values()) / max(1, len(act)), 1),
                            "avg_faab": round(sum(a["faab"] for a in act.values()) / max(1, len(act)), 1),
                            "budget": num((lg.get("settings") or {}).get("waiver_budget"))}
                # position strength: each team's starter points per week at each position; yours vs the league, ranked
                tot = {}
                for (w, r), pts in start_pts.items():
                    for pid, v in pts.items():
                        ps_ = pos_of(pid)
                        if ps_:
                            t_ = tot.setdefault(ps_, {}).setdefault(r, [0.0, set()])
                            t_[0] += v
                            t_[1].add(w)
                ps_out = {}
                for ps_, by in tot.items():
                    avg = {r: v[0] / max(1, len(v[1])) for r, v in by.items()}
                    if rid in avg:
                        ps_out[ps_] = [round(avg[rid], 2), round(sum(avg.values()) / len(avg), 2), 1 + sum(1 for r in avg if avg[r] > avg[rid]), len(avg)]
                pstr[lid] = ps_out
                # next season's 1st-round picks you own: your own (unless it was traded away) plus any you traded for
                if types.get(lid) in (1, 2):
                    nxt = str(int(lg.get("season") or season) + 1)
                    tp = [t for t in S.traded_picks(lid) if str(t.get("season")) == nxt and t.get("round") == 1]
                    own = not any(t.get("roster_id") == rid for t in tp) or any(t.get("roster_id") == rid and t.get("owner_id") == rid for t in tp)
                    extra = [t.get("roster_id") for t in tp if t.get("owner_id") == rid and t.get("roster_id") != rid]
                    firsts[lid] = {"season": nxt, "own": own, "n": int(own) + len(extra), "from": len(extra)}
                if lg.get("draft_id"):
                    picks[lid] = {str(x["player_id"]): [x.get("round"), x.get("pick_no")] for x in S.draft_picks(lg["draft_id"])
                                  if x.get("picked_by") == me_id and x.get("player_id")}
            except Exception as e:
                print("  ! season review data for %s failed: %s" % (lid, e))
        recaps["finish"], recaps["picks"], recaps["adds"], recaps["firsts"] = fin, picks, adds, firsts
        recaps["txs"], recaps["pstr"] = txs, pstr
        # Season Awards: each player's season rank at his position and overall (QB/RB/WR/TE together), half PPR like the
        # rank tags by names, and his NFL team (Favorite Team), for every player in your recaps
        rp = set()
        def walk(o):
            if isinstance(o, dict):
                if isinstance(o.get("id"), str) and o.get("name"):
                    rp.add(o["id"])
                for v in o.values():
                    walk(v)
            elif isinstance(o, list):
                for v in o:
                    walk(v)
        try:
            walk(recaps.get("weeks", {}))
        except RecursionError:
            pass
        tot_ = {}
        for pid, log in logs.items():
            pos = A.player_pos(players.get(pid) or meta.get(pid))
            if pos in ("QB", "RB", "WR", "TE"):
                tot_[pid] = sum(e["pts_half"] for e in log)
        ovr = {pid: i + 1 for i, pid in enumerate(sorted(tot_, key=lambda q: -tot_[q]))}
        pk_ids = {pid for lp in picks.values() for pid in lp}
        recaps["ranks"] = {pid: [pos_rank.get(pid), ovr.get(pid), pos_of(pid)] + ([name_of(pid), round(tot_.get(pid, 0), 1)] if pid in pk_ids else [])
                           for pid in rp | pids | pk_ids if pos_rank.get(pid)}
        recaps["teams"] = {pid: players[pid]["team"] for pid in rp | pids if (players.get(pid) or {}).get("team")}
        # a league is done once its championship has a winner (or Sleeper marks the league complete)
        status = {lg["league_id"]: lg.get("status") for lg in leagues}
        done = bool(recaps["ltype"]) and all((fin.get(lid) or {}).get("final") or status.get(lid) == "complete" for lid in recaps["ltype"])
        recaps["season_over"] = done
        # the review opens once ANY of your teams is done (E, 2027-01-01); it says it updates as the rest finish
        some_done = any((fin.get(lid) or {}).get("done") for lid in recaps["ltype"])
        # ...and for everyone once any league reaches its championship week (finish cw = first week of the bracket's last
        # round), still alive or not (E, 2027-01-01); the review keeps updating until every game is final
        some_done = some_done or any((fin.get(lid) or {}).get("cw") and current_week >= fin[lid]["cw"] for lid in recaps["ltype"])
        recaps["export"] = bool(cfg.get("season_review_export", True))  # "Save Current View" button on the season review
        # trade pick values for the trades legend (same config the build scores with)
        recaps["tp"] = {"pts": [num(v) for v in cfg.get("trade_pick_points", [8, 4, 2, 1])], "wks": num(cfg.get("trade_pick_weeks", 16)),
                        "fut": [num(x) for x in cfg.get("trade_future_pick_factors", [0.75, 0.5])]}
        # the "season review is in" pop-up stops a week after the Super Bowl (config super_bowl, season_prompt_days)
        try:
            sb_ = dt.date.fromisoformat(str(cfg.get("super_bowl", "")))
            recaps["sr_end"] = (sb_ + dt.timedelta(days=int(cfg.get("season_prompt_days", 7)))).isoformat()
        except ValueError:
            pass
        if early or ((done or some_done) and cfg.get("season_review_all")):
            recaps["season_review"] = True
        else:  # not over yet: keep the page small
            for k in ("ltype", "finish", "picks", "adds", "ages", "firsts", "ranks", "teams", "pstr"):
                recaps.pop(k, None)
    if done_weeks:
        print("Recaps: weeks %s" % ", ".join(sorted(recaps["weeks"], key=int)))

    # ---- ownership: remember whose rosters each player is on (one file per person) ----------
    owned_dir = os.path.join(DATA, "owned")
    os.makedirs(owned_dir, exist_ok=True)
    who = me.get("display_name") or uname
    with open(os.path.join(owned_dir, "%s.json" % tag), "w") as f:
        json.dump({"name": who, "updated": now.isoformat(timespec="minutes"), "players": owned}, f)
    rostered = {}  # pid -> ["EComte: Nyarsh, Ohio Fantasy", ...]
    for fn in sorted(os.listdir(owned_dir)):
        if not fn.endswith(".json"):
            continue
        try:
            with open(os.path.join(owned_dir, fn)) as f:
                o = json.load(f)
        except Exception:
            continue
        for pid, lgs in (o.get("players") or {}).items():
            rostered.setdefault(pid, []).append("%s: %s" % (o.get("name") or fn[:-5], ", ".join(lgs)))

    # ---- player cards for the pop-up (BP-41): stat lines per finished week, past seasons, defense splits ----
    # One card per player works in every league (the page scores it), so the hosted site gets a file per player
    # and the local page embeds its own players' cards.
    pcards, site_cards = None, None
    try:
        card_weekly = {w: rows for w, rows in weekly_r.items() if sched.week_complete(w)}
        card_logs = recap_ctx["logs"] if recap_ctx else logs
        card_proj = {}
        for w in card_weekly:
            card_proj[w] = {r["player_id"]: r.get("stats") for r in S.week_projections(season, w, max_age_hours=None) if r.get("player_id")}
        card_ctx = {"season": season, "players": players, "meta": meta, "sched": sched, "weekly": card_weekly,
                    "logs": card_logs, "hist": hist_logs, "proj": card_proj, "from_week": max(1, current_week - 2),
                    "keys": set(PC.BASE_KEYS) | set(k for lg in leagues for k, v in (lg.get("scoring_settings") or {}).items() if v)}
        pcards = {"cards": PC.build(owned, card_ctx)}
        if args.site:
            site_cards = PC.build(set(card_logs) | set(owned), card_ctx)
    except Exception as e:  # never stops the lineup page from building
        print("  ! player cards failed: %s" % e)

    # ---- sheets -----------------------------------------------------------------------
    print("Writing sheets...")
    proj_half = {pid: A.num((r.get("stats") or {}).get("pts_half_ppr")) for pid, r in proj.items()}
    proj_idp = {pid: A.score(r.get("stats"), A.IDP_SCORING) for pid, r in proj.items()}
    # one IDP sheet for DL, LB and DB: they share the same stats (pos column tells them apart)
    sheet_of = {p: ("IDP" if p in A.IDP_POS else p) for p in A.ALL_POS}
    sheet_rows = {p: [] for p in set(sheet_of.values())}
    pids = set(logs) | set(rostered)
    for pid in pids:
        pl = players.get(pid) or meta.get(pid) or {}
        pos = A.player_pos(pl) or ("DEF" if pid.isalpha() else None)
        if pos not in A.ALL_POS:
            continue
        team = pid if pos == "DEF" else pl.get("team") or ""
        game = sched.game(week, team) if team else None
        opp = game["opp"] if game else None
        row = dvp.get(pos, {}).get(opp) if opp else None
        tp = tough.get(pid) if pos in A.SKILL_POS else None
        mult = A.matchup_mult(row, tp["hold"] if tp else 0)
        easy = row.get("easy", 0) if row else 0
        pj = proj_idp.get(pid, 0) if pos in A.IDP_POS else proj_half.get(pid, 0)
        base = {
            "player": A.player_name(pid, pl), "pos": pos, "team": team,
            "rostered_by": "; ".join(rostered.get(pid, [])), "injury": injury_of(pid),
            "bye_week": sched.bye_week(team) if team else "",
        }
        base.update(A.summarize_player(logs.get(pid, []), pos))
        base.update({
            "next_opp": ("vs " if game and game["home"] else "@ ") + opp if opp else ("BYE" if team else "FA"),
            "next_game_day": A.day_label(game["date"]) if game else "",
            "opp_toughness_rank": row["rank"] if row else "",
            "opp_matchup": A.matchup_text(pos, row),
            "opp_multiplier": mult if row else "",
            "smash_boost": easy or "",
            "tough_d_hold": tp["hold"] if tp else "",
            "sleeper_proj_half": round(pj, 2),
            "matchup_adj_proj_half": round(pj * (1 + W * (mult - 1) + easy), 2),
            "player_id": pid,
        })
        if pos == "DEF":
            d = dvp.get("_def_detail", {}).get(team, {})
            g = d.get("games") or 0
            base.update({
                "pts_allow_pg": round(d.get("pts_allow", 0) / g, 1) if g else "",
                "yds_allow_pg": round(d.get("yds_allow", 0) / g, 1) if g else "",
                "sacks": d.get("sack", 0), "ints": d.get("int", 0), "fum_rec": d.get("fum_rec", 0),
            })
        if base["gp"] == 0 and not base["rostered_by"]:
            continue
        sheet_rows[sheet_of[pos]].append(base)

    head = ["player", "pos", "team", "rostered_by", "injury", "bye_week", "next_opp", "next_game_day",
            "opp_toughness_rank", "opp_matchup", "opp_multiplier", "smash_boost", "tough_d_hold", "sleeper_proj_half", "matchup_adj_proj_half",
            "gp", "avg_half_ppr", "avg_ppr", "last3_avg_half", "best", "worst",
            "avg_vs_top10_def", "games_vs_top10_def", "avg_vs_other_def", "snap_pct"]
    statcols = {
        "QB": ["pass_att", "pass_cmp", "pass_yd", "pass_td", "int", "rush_att", "rush_yd", "rush_td", "fum_lost"],
        "RB": ["rush_att", "rush_yd", "rush_td", "targets", "tgt_pg", "rec", "rec_yd", "rec_td", "fum_lost"],
        "WR": ["targets", "tgt_pg", "rec", "rec_yd", "rec_td", "rush_att", "rush_yd", "rush_td", "fum_lost"],
        "TE": ["targets", "tgt_pg", "rec", "rec_yd", "rec_td", "fum_lost"],
        "K": ["fgm", "fga", "fg_long", "xpm", "xpa"],
        "DEF": ["pts_allow_pg", "yds_allow_pg", "sacks", "ints", "fum_rec"],
        "IDP": [col for _, col in A.IDP_STATS],
    }
    # IDP points use A.IDP_SCORING, not half PPR, so those columns get their own names
    idp_names = {"sleeper_proj_half": "sleeper_proj_idp", "matchup_adj_proj_half": "matchup_adj_proj_idp",
                 "avg_half_ppr": "avg_idp_pts", "last3_avg_half": "last3_avg_idp"}
    idp_skip = {"avg_ppr", "avg_vs_top10_def", "games_vs_top10_def", "avg_vs_other_def"}
    for pos, rows in sheet_rows.items():
        rows.sort(key=lambda r: (r["rostered_by"] == "", -A.num(r["avg_half_ppr"])))
        cols = [c for c in head if not (pos in ("K", "DEF") and c == "snap_pct")] + statcols[pos] + ["player_id"]
        if pos == "IDP":
            rows = [{idp_names.get(k, k): v for k, v in r.items()} for r in rows]
            cols = [idp_names.get(c, c) for c in cols if c not in idp_skip]
        write_csv(os.path.join(SHEETS, "%s.csv" % pos), rows, cols)

    dv_rows = []
    for t in sorted(sched.teams()):
        r = {"team": t, "bye_week": sched.bye_week(t)}
        for pos in A.OFF_POS:
            x = dvp.get(pos, {}).get(t)
            r["%s_allowed_pg" % pos] = round(x["allowed_pg"], 2) if x else ""
            r["%s_last4_pg" % pos] = round(x["allowed_pg_recent"], 2) if x else ""
            r["%s_rank" % pos] = x["rank"] if x else ""
            r["%s_mult" % pos] = x["mult"] if x else ""
        x = dvp.get("DEF", {}).get(t)
        r["offense_gives_DEF_pg"] = round(x["allowed_pg"], 2) if x else ""
        r["offense_vs_DEF_rank"] = x["rank"] if x else ""
        for pos in A.IDP_POS:  # IDP points (A.IDP_SCORING) this offense gives up to each defender group
            x = dvp.get(pos, {}).get(t)
            r["offense_gives_%s_pg" % pos] = round(x["allowed_pg"], 2) if x else ""
            r["offense_vs_%s_rank" % pos] = x["rank"] if x else ""
        g = sched.game(week, t)
        r["week%d_opp" % week] = (("vs " if g["home"] else "@ ") + g["opp"]) if g else "BYE"
        dv_rows.append(r)
    write_csv(os.path.join(SHEETS, "DEF_vs_POS.csv"), dv_rows)

    gl = []
    for pid in owned:
        pl = players.get(pid) or meta.get(pid) or {}
        for e in logs.get(pid, []):
            s = e["stats"]
            gl.append({"player": A.player_name(pid, pl), "pos": A.player_pos(pl), "week": e["week"],
                       "team": e["team"], "opp": e["opp"], "opp_toughness_rank": e["opp_rank"] or "",
                       "pts_half_ppr": e["pts_half"], "pts_ppr": e["pts_ppr"],
                       "pass_yd": s.get("pass_yd", ""), "pass_td": s.get("pass_td", ""), "int": s.get("pass_int", ""),
                       "rush_att": s.get("rush_att", ""), "rush_yd": s.get("rush_yd", ""), "rush_td": s.get("rush_td", ""),
                       "targets": s.get("rec_tgt", ""), "rec": s.get("rec", ""), "rec_yd": s.get("rec_yd", ""),
                       "rec_td": s.get("rec_td", ""),
                       "tackles": s.get("idp_tkl", ""), "sacks": s.get("idp_sack", ""), "idp_int": s.get("idp_int", ""),
                       "snap_pct": round(100 * A.num(s.get("off_snp")) / A.num(s.get("tm_off_snp")), 1) if A.num(s.get("tm_off_snp")) else
                                   (round(100 * A.num(s.get("def_snp")) / A.num(s.get("tm_def_snp")), 1) if A.num(s.get("tm_def_snp")) else ""),
                       "leagues": "; ".join(owned[pid])})
    gl.sort(key=lambda r: (r["pos"] or "", r["player"], r["week"]))
    write_csv(os.path.join(USER_SHEETS, "game_log.csv"), gl)

    lu = []
    for L in out_leagues:
        for s in L["lineup"]:
            r, c = s["rec"], s["cur"]
            lu.append({"league": L["short"], "slot": s["label"],
                       "recommended": r["name"] if r else "", "rec_pos": r["pos"] if r else "",
                       "rec_opp": r["opp"] if r else "", "rec_matchup": r["matchup"] if r else "",
                       "rec_adj_proj": r["adj"] if r else "", "rec_sleeper_proj": r["sleeper"] if r else "",
                       "current": c["name"] if c else "(empty)", "current_sleeper_proj": c["sleeper"] if c else "",
                       "rec_game": (r["game_state"] or "") if r else "",
                       "rec_actual": r["actual"] if (r and r["actual"] is not None) else "",
                       "change": "SWAP" if (r and c and r["id"] != c["id"]) or (r and not c) else "",
                       "auto_sub": s["autosub"]["player"]["name"] if s.get("autosub") else ""})
    write_csv(os.path.join(USER_SHEETS, "lineups.csv"), lu)

    # tidy up sheets from the old layout (per-person copies of the shared sheets)
    stale = [os.path.join(USER_SHEETS, n + ".csv") for n in A.OFF_POS + ["DEF", "DEF_vs_POS", "my_game_log"]]
    if not other:
        stale += [os.path.join(SHEETS, "lineups.csv"), os.path.join(SHEETS, "my_game_log.csv")]
    for path in stale:
        if os.path.exists(path):
            os.remove(path)

    # ---- report + page --------------------------------------------------------------------
    payload = {
        "generated": eastern_stamp(now),
        "owner": me.get("display_name") or uname, "is_me": not other,
        "sample": bool(os.environ.get("FF_FIXTURES")),
        "user_sheets": "data/sheets/%s/" % tag,
        "season": season, "week": week, "byes": byes_now, "matchup_weight": W, "fa_min": FA_MIN, "kp": KP_ON,
        "current_week": current_week, "weeks": sched.weeks(), "week_over": sched.week_complete(week),
        "stats_weeks": sorted(weekly), "leagues": out_leagues,
        "username": tag,
        "built_at": now.timestamp(),
    }
    import render
    os.makedirs(REPORTS, exist_ok=True)
    rpath = os.path.join(REPORTS, "%s_week%02d.md" % (season, week))
    with open(rpath, "w") as f:
        f.write(render.report_md(payload, dvp))
    with open(os.path.join(DATA, "latest%s.json" % (("_" + tag) if other else "")), "w") as f:
        json.dump(payload, f, indent=1)
    os.makedirs(LINEUPS, exist_ok=True)
    hpath = os.path.join(LINEUPS, "lineups-%s.html" % tag)
    moved = os.path.join(HERE, "lineups-%s.html" % tag)  # pages used to sit in the main folder
    if os.path.exists(moved):
        os.remove(moved)
    old_page = os.path.join(HERE, "lineups.html")  # pre-rename name for my own page
    if not other and os.path.exists(old_page):
        os.remove(old_page)
    with open(hpath, "w") as f:
        f.write(render.page_html(payload, recaps=recaps, cards=pcards))
    if args.site:
        # hosted copy: same page, photos come straight from sleepercdn.com, plus the Refresh button
        site_dir = os.path.join(os.path.abspath(args.site), tag)
        os.makedirs(site_dir, exist_ok=True)
        with open(os.path.join(site_dir, "index.html"), "w") as f:
            f.write(render.page_html(payload, live=True, recaps=recaps))
        import sitedata
        scoring_keys = set(k for lg in leagues for k, v in (lg.get("scoring_settings") or {}).items() if v)
        sitedata.write(args.site, cfg, season, week, W, players, sched_raw, proj_list, live_list,
                       sorted(weekly), dvp, logs, inj, scoring_keys, tough, pos_rank)
        if site_cards:
            PC.write_site(args.site, site_cards)
            print("Cards:   %d players" % len(site_cards))
        print("Site:    %s" % os.path.join(site_dir, "index.html"))

    print("")
    for L in out_leagues:
        bad = sum(1 for a in L["alerts"] if a["level"] in ("bad", "change", "wire") or (a["level"] == "pitts" and not a.get("quiet")))
        back = sum(1 for a in L["alerts"] if a["level"] == "return")
        print("  %-34s %s  proj %.1f%s" % (L["short"][:34], ("!! %d to fix" % bad if bad else "ok      ") + ("  %d to watch" % back if back else ""), L["proj_rec"],
                                          ("  vs %s (%.1f)" % (L["opponent"]["team"], L["opponent"]["proj"])) if L["opponent"] else ""))
    print("\nSheets:  %s (shared) and %s" % (SHEETS, USER_SHEETS))
    print("Report:  %s" % rpath)
    print("Lineups: %s" % hpath)
    if args.open:
        subprocess.call(["open", hpath])


num = A.num

if __name__ == "__main__":
    main()
