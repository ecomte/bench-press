"""Week recaps: how a finished week went for each of your teams (BP-32).

Built at build time, once every game of an NFL week is final (Sleeper's schedule marks them
"complete", usually by 1 AM ET Tuesday after Monday night). For each league it compares your
starters' real points with Sleeper's projection and Bench Press's matchup-adjusted one, shows how
each player did against the defense he faced, works out the best lineup you could have set
(bench included) and your efficiency (your points / that best total), ranks every manager in the
league by efficiency, and writes short notes: bench players who outscored a starter, calls Bench
Press got wrong, players on a hot or cold run.

Recaps are saved in data/recaps/<user>/<season>_wNN.json. A finished week is built once and kept;
only the most recent finished week is rebuilt on every run, so Sleeper's stat corrections
(Tuesday to Thursday) land in it.
"""

import datetime as dt
import json
import os

import analysis as A

VERSION = 7  # bump to rebuild every saved recap after a change to what's in them

HOT_MIN = 10.0       # a hot run needs at least this many points a game over the last 3
MISS_MIN = 8.0       # a "missed call" needs a projection of at least this much...
MISS_SHARE = 0.5     # ...and a score at or under this share of it
BOOM_GAP = 8.0       # a big game beats the projection by this many points and by half again


def _name(pid, pl):
    if pid.isalpha():  # team defense: "Dallas Cowboys"
        return ((pl or {}).get("first_name", pid) + " " + (pl or {}).get("last_name", "")).strip()
    return A.player_name(pid, pl)


def _pos(pid, pl):
    return A.player_pos(pl) or ("DEF" if pid.isalpha() else None)


def best_lineup(slots, pids, players, pts):
    """Highest-scoring legal lineup from pids for these slots, using real points. Same greedy fill as
    the recommendation (most restrictive slot first), which is exact for Sleeper's slot types."""
    pool = {}
    for pid in pids:
        pl = players.get(pid) or {}
        pos = _pos(pid, pl)
        if pos:
            pool[pid] = {"pos": pos, "fpos": A.player_fpos(pl, pos), "available": True, "pts": pts.get(pid, 0.0)}
    return A.fill_lineup(slots, pool, "pts")


def team_week(m, slots, players, taxi):
    """(points, best possible points) for one team's matchup entry. Taxi players can't start, so they
    don't count toward the best lineup."""
    pp = {k: A.num(v) for k, v in (m.get("players_points") or {}).items()}
    sp = m.get("starters_points") or []
    got = A.num(m.get("points")) if m.get("points") is not None else sum(A.num(x) for x in sp)
    pids = [p for p in (m.get("players") or []) if p and p not in taxi]
    best = best_lineup(slots, pids, players, pp)
    opt = sum(pp.get(x, 0.0) for x in best if x)
    return round(got, 2), round(max(opt, got), 2)


def _eff(got, opt):
    return round(100.0 * got / opt, 1) if opt > 0 else 100.0


def league_week(w, lg, mine, rosters, users, slots, ctx):
    """Recap of week w in one league for the roster `mine`, or None without a matchup that week."""
    lid = lg["league_id"]
    ss = lg.get("scoring_settings") or {}
    players, sched = ctx["players"], ctx["sched"]
    mu = ctx["matchups"](lid, w)
    by_rid = {m.get("roster_id"): m for m in mu or []}
    me_m = by_rid.get(mine["roster_id"])
    if not me_m or not me_m.get("players"):
        return None
    taxi_of = {r["roster_id"]: set(r.get("taxi") or []) for r in rosters}
    owner_of = {r["roster_id"]: r.get("owner_id") for r in rosters}

    def team_name(rid):
        u = users.get(owner_of.get(rid), {})
        return (u.get("metadata") or {}).get("team_name") or u.get("display_name") or "Team %s" % rid

    # ---- every manager's efficiency, for the league comparison -------------------------------
    teams = []
    for rid, m in by_rid.items():
        if not m.get("players"):
            continue
        got, opt = team_week(m, slots, players, taxi_of.get(rid, set()))
        teams.append({"rid": rid, "pts": got, "opt": opt, "eff": _eff(got, opt)})
    me_t = next(t for t in teams if t["rid"] == mine["roster_id"])
    by_eff = sorted(teams, key=lambda t: -t["eff"])
    by_pts = sorted(teams, key=lambda t: -t["pts"])
    lg_sum = {
        "n": len(teams),
        "avg_eff": round(sum(t["eff"] for t in teams) / len(teams), 1),
        "eff_rank": 1 + sum(1 for t in teams if t["eff"] > me_t["eff"]),
        "pts_rank": 1 + sum(1 for t in teams if t["pts"] > me_t["pts"]),
        "top_team": team_name(by_pts[0]["rid"]), "top_pts": by_pts[0]["pts"],
        "top_eff_team": team_name(by_eff[0]["rid"]), "top_eff": by_eff[0]["eff"],
    }

    # ---- opponent -------------------------------------------------------------------------------
    opp = None
    if me_m.get("matchup_id") is not None:
        o = next((m for m in mu if m.get("matchup_id") == me_m["matchup_id"] and m.get("roster_id") != mine["roster_id"]), None)
        if o:
            ot = next((t for t in teams if t["rid"] == o["roster_id"]), None)
            ou = users.get(owner_of.get(o["roster_id"]), {})
            opp = {"team": team_name(o["roster_id"]), "owner": ou.get("display_name", ""),
                   "pts": ot["pts"] if ot else A.num(o.get("points")), "opt": ot["opt"] if ot else None}
    res = None
    if opp:
        res = "W" if me_t["pts"] > opp["pts"] else "L" if me_t["pts"] < opp["pts"] else "T"

    # ---- what Bench Press expected going in -------------------------------------------------------
    # defense ranks from the weeks before this one: the same numbers the page showed that week
    dvp = ctx["dvp_before"](w)
    proj = ctx["proj"](w)
    stat_w = {r.get("player_id"): r for r in ctx["weekly"].get(w) or [] if r.get("player_id")}
    logs, tough, W = ctx["logs"], ctx["tough"], ctx["W"]
    pp = {k: A.num(v) for k, v in (me_m.get("players_points") or {}).items()}
    taxi = taxi_of.get(mine["roster_id"], set())

    def info(pid):
        pl = players.get(pid) or {}
        pos = _pos(pid, pl)
        rec = stat_w.get(pid) or {}
        team = pid if pos == "DEF" else (rec.get("team") or pl.get("team") or "")
        game = sched.game(w, team) if team else None
        opp_t = rec.get("opponent") or (game["opp"] if game else None)
        sl = A.score((proj.get(pid) or {}).get("stats"), ss)
        if pos in A.IDP_POS and not sl:
            past = [A.score(e["stats"], ss) for e in logs.get(pid, []) if e["week"] < w]
            sl = sum(past) / len(past) if past else 0.0
        row = dvp.get(pos, {}).get(opp_t) if (opp_t and pos) else None
        tp = tough.get(pid) if pos in A.SKILL_POS else None
        mult = A.matchup_mult(row, tp["hold"] if tp else 0)
        easy = row.get("easy", 0) if row else 0
        adj = sl * (1 + W * (mult - 1) + easy)
        return {"id": pid, "name": _name(pid, pl), "pos": pos or "?", "team": team, "opp": opp_t,
                "home": game["home"] if game else None, "sl": round(sl, 2), "adj": round(adj, 2),
                "pts": round(pp.get(pid, 0.0), 1), "rank": row["rank"] if row else None,
                "of": row["of"] if row else None, "mu": A.matchup_text(pos, row), "easy": bool(easy or (row and row.get("feast"))),
                "played": bool(rec) and A.played(rec)}

    starters = me_m.get("starters") or []
    st = []
    for i, s in enumerate(slots):
        pid = starters[i] if i < len(starters) else None
        e = info(pid) if pid and pid != "0" else None
        st.append({"slot": s, "label": A.SLOT_LABEL.get(s, s), "p": e})
    start_ids = set(x for x in starters if x and x != "0")
    bench_ids = [p for p in me_m["players"] if p and p not in start_ids and p not in taxi]
    bn = sorted((info(p) for p in bench_ids), key=lambda e: -e["pts"])
    best = set(x for x in best_lineup(slots, [p for p in me_m["players"] if p not in taxi], players, pp) if x)
    for e in bn:
        e["best"] = e["id"] in best

    # ---- bench players who outscored a starter they could have replaced ----------------------------
    beat, used = [], set()
    for b in bn:
        elig = [(i, s) for i, s in enumerate(st) if s["p"] and i not in used and b["pts"] > s["p"]["pts"]
                and (A.SLOT_ELIG.get(s["slot"]) or set()).intersection(A.player_fpos(players.get(b["id"]), b["pos"]))]
        if not elig:
            continue
        i, s = min(elig, key=lambda t: t[1]["p"]["pts"])
        used.add(i)
        beat.append({"b": b["name"], "bp": b["pts"], "s": s["p"]["name"], "sp": s["p"]["pts"], "slot": s["label"],
                     "gain": round(b["pts"] - s["p"]["pts"], 2)})
    beat = beat[:5]

    # ---- the lineups Bench Press and Sleeper's projections alone would have set -------------------
    # Rebuilt from that week's projections: a player with no game, or projected 0 (ruled out), can't start.
    every = [s["p"] for s in st if s["p"]] + bn
    pool = {e["id"]: {"pos": e["pos"], "fpos": A.player_fpos(players.get(e["id"]), e["pos"]),
                      "available": bool(e["opp"]) and e["sl"] > 0, "adj": e["adj"], "sl": e["sl"]} for e in every}
    by_id = {e["id"]: e for e in every}
    rec = A.fill_lineup(slots, pool, "adj")
    rec_sl = A.fill_lineup(slots, pool, "sl")
    bp_pts = round(sum(pp.get(x, 0.0) for x in rec if x), 2)
    sl_pts = round(sum(pp.get(x, 0.0) for x in rec_sl if x), 2)

    # "Told ya": Bench Press said to start him, you didn't, and he outscored a starter he'd have replaced
    told, used, told_b = [], set(), set()
    benched = [by_id[x] for x in rec if x and x not in start_ids]
    for b in sorted(benched, key=lambda e: -e["pts"]):
        elig = [(i, s) for i, s in enumerate(st) if s["p"] and i not in used and s["p"]["id"] not in rec
                and b["pts"] > s["p"]["pts"]
                and (A.SLOT_ELIG.get(s["slot"]) or set()).intersection(A.player_fpos(players.get(b["id"]), b["pos"]))]
        if not elig:
            continue
        i, s = min(elig, key=lambda t: t[1]["p"]["pts"])
        used.add(i)
        told.append({"k": "told", "t": "Bench Press said to start %s (%.1f projected) over %s (%.1f). %s scored %.1f, %s scored %.1f." % (
            b["name"], b["adj"], s["p"]["name"], s["p"]["adj"], b["name"], b["pts"], s["p"]["name"], s["p"]["pts"])})
        told_b.add(b["id"])
    # "You were right" (BP-42): Bench Press said to start him, you kept your starter instead, and your starter did better
    used_r = set()
    for b in sorted(benched, key=lambda e: -e["adj"]):
        if b["id"] in told_b:
            continue
        elig = [(i, s) for i, s in enumerate(st) if s["p"] and i not in used_r and s["p"]["id"] not in rec
                and s["p"]["pts"] > b["pts"]
                and (A.SLOT_ELIG.get(s["slot"]) or set()).intersection(A.player_fpos(players.get(b["id"]), b["pos"]))]
        if not elig:
            continue
        i, s = max(elig, key=lambda t: t[1]["p"]["pts"])
        used_r.add(i)
        told.append({"k": "right", "t": "Bench Press said to start %s (%.1f projected) over %s (%.1f), and you kept %s. %s scored %.1f, %s only %.1f." % (
            b["name"], b["adj"], s["p"]["name"], s["p"]["adj"], s["p"]["name"], s["p"]["name"], s["p"]["pts"], b["name"], b["pts"])})

    # ---- notes -----------------------------------------------------------------------------------
    notes = []
    sts = [s["p"] for s in st if s["p"]]
    if opp and res == "L" and me_t["opt"] > opp["pts"]:
        notes.append({"k": "bad", "t": "Your best possible lineup (%.1f) would have beaten %s (%.1f). The bench cost you this one." % (
            me_t["opt"], opp["team"], opp["pts"])})
    elif opp and res == "W" and me_t["pts"] - opp["pts"] < 5:
        notes.append({"k": "good", "t": "Survived by %.1f. Every point in the lineup mattered." % (me_t["pts"] - opp["pts"])})
    notes += told
    # "Kyle Pitts, Really?!" (BP-47): you started Kyle Pitts and someone on your bench who could have played his slot
    # outscored him (TE slot: any TE; FLEX: any RB/WR/TE; Superflex: QBs too, per SLOT_ELIG; BP-49)
    kp_slot = next((s["slot"] for s in st if s["p"] and s["p"]["id"] == A.PITTS_ID), None) if ctx.get("kp", True) else None
    kp = by_id.get(A.PITTS_ID) if kp_slot else None
    if kp:
        elig = A.SLOT_ELIG.get(kp_slot) or {"TE"}
        better = [b for b in bn if b["pts"] > kp["pts"] and elig.intersection(A.player_fpos(players.get(b["id"]), b["pos"]))]
        if better:
            names = [b["name"] for b in better]  # points are in the bench list above
            notes.insert(0, {"k": "pitts", "t": "We told you not to play Kyle Pitts Sr. and look what happened... he scored less than %s on your bench." % (
                " and ".join([", ".join(names[:-1]), names[-1]] if len(names) > 1 else names))})
        else:  # nobody on the bench who could play his slot beat him (BP-49): same dark orange, "Kyle Pitts Alert!" label
            notes.insert(0, {"k": "pittsok", "t": "You lucked out, he actually played pretty good. Nobody in your bench outperformed him."})
    # one note per starter at most, the most telling one first
    mvp = max(sts, key=lambda e: e["pts"]) if sts else None
    if mvp:
        notes.append({"k": "good", "t": "%s led your team with %.1f (projected %.1f)." % (mvp["name"], mvp["pts"], mvp["adj"])})
    for e in sts:
        if e is mvp:
            continue
        # tough / soft matchup notes only for QB, RB, WR and TE (kickers and defenses have their own ranks)
        q = e["rank"] / float(e["of"]) if e["rank"] and e["pos"] in A.SKILL_POS else 0.5
        if not e["opp"]:
            notes.append({"k": "bad", "t": "%s was in your lineup on his bye week: a zero at %s." % (e["name"], e["pos"])})
        elif not e["played"] and e["pts"] == 0:
            notes.append({"k": "bad", "t": "%s didn't play (projected %.1f): a zero in your lineup." % (e["name"], e["adj"])})
        elif e["adj"] >= MISS_MIN and e["pts"] <= MISS_SHARE * e["adj"]:
            why = (" in a W Feast spot vs %s (%s)" % (e["opp"], e["mu"])) if e["easy"] else (" vs %s (%s)" % (e["opp"], e["mu"]) if e["mu"] else "")
            notes.append({"k": "miss", "t": "Our prediction was wrong: Bench Press had %s at %.1f%s, and he scored %.1f." % (
                e["name"], e["adj"], why, e["pts"])})
        elif e["pts"] >= e["adj"] + BOOM_GAP and e["pts"] >= 1.5 * e["adj"]:
            notes.append({"k": "good", "t": "%s smashed his projection: %.1f vs %.1f expected%s." % (
                e["name"], e["pts"], e["adj"], (" against a tough defense (%s)" % e["mu"]) if q <= 0.25 else "")})
        elif q <= 0.25 and e["pts"] >= max(e["adj"], 8):
            notes.append({"k": "good", "t": "%s beat a tough defense: %.1f vs %s (%s)." % (e["name"], e["pts"], e["opp"], e["mu"])})
        elif q > 0.75 and e["adj"] >= 6 and e["pts"] < 0.6 * e["adj"]:
            notes.append({"k": "bad", "t": "%s didn't cash in a soft matchup: %.1f vs %s (%s)." % (e["name"], e["pts"], e["opp"], e["mu"])})
    # Bench Press's adjusted projection vs Sleeper's own, starter by starter (kept in the saved recap, not shown on pages)
    acc = None
    pairs = [e for e in sts if e["sl"] > 0 and e["played"]]  # a player who sat says nothing about the projection
    if pairs:
        closer = sum(1 for e in pairs if abs(e["adj"] - e["pts"]) < abs(e["sl"] - e["pts"]))
        worse = sum(1 for e in pairs if abs(e["adj"] - e["pts"]) > abs(e["sl"] - e["pts"]))
        acc = {"n": closer + worse, "closer": closer, "worse": worse, "same": len(pairs) - closer - worse,
               "mae_bp": round(sum(abs(e["adj"] - e["pts"]) for e in pairs) / len(pairs), 2),
               "mae_sl": round(sum(abs(e["sl"] - e["pts"]) for e in pairs) / len(pairs), 2)}

    # ---- hot and cold runs (through this week, in this league's scoring) ----------------------------
    trends = []
    for pid in list(start_ids) + bench_ids:
        pl = players.get(pid) or {}
        pos = _pos(pid, pl)
        if pos not in A.SKILL_POS:
            continue
        games = [e for e in logs.get(pid, []) if e["week"] <= w]
        if len(games) < 4 or games[-1]["week"] < w - 1:
            continue  # too few games, or not playing lately
        pts = [A.score(e["stats"], ss) for e in games]
        avg, l3 = sum(pts) / len(pts), sum(pts[-3:]) / 3.0
        started = pid in start_ids
        name = _name(pid, pl)
        if l3 >= HOT_MIN and l3 >= 1.25 * avg and l3 - avg >= 3:
            trends.append({"k": "hot", "id": pid, "name": name, "pos": pos, "l3": round(l3, 1), "avg": round(avg, 1),
                           "t": "%s is on a good run: %.1f a game over his last 3 (season %.1f). %s" % (
                               name, l3, avg, "Keep him in." if started else "Consider playing him.")})
        elif started and avg >= 8 and l3 <= 0.65 * avg:
            trends.append({"k": "cold", "id": pid, "name": name, "pos": pos, "l3": round(l3, 1), "avg": round(avg, 1),
                           "t": "%s is cooling off: %.1f a game over his last 3 (season %.1f). Check his role before you start him again." % (
                               name, l3, avg)})
    trends.sort(key=lambda t: (t["k"] != "hot", -abs(t["l3"] - t["avg"])))

    # the page only needs these fields, and bench players who scored (or belonged in the lineup)
    keep = ("id", "name", "pos", "team", "opp", "home", "sl", "adj", "pts", "rank", "of", "mu")

    def slim(e, extra=()):
        return {k: e[k] for k in keep + tuple(extra) if e.get(k) not in (None, "", False)} if e else None

    for s in st:
        s["p"] = slim(s["p"])
    bn = [slim(e, ("best",)) for e in bn if e["pts"] > 0 or e["best"]][:12]
    return {
        "w": w, "res": res, "pts": me_t["pts"], "opt": me_t["opt"], "eff": me_t["eff"],
        "left": round(me_t["opt"] - me_t["pts"], 2), "opp": opp, "lg": lg_sum,
        # how the lineup Bench Press recommended, and the one Sleeper's projections alone would pick, would have done
        "bp": {"pts": bp_pts, "eff": _eff(bp_pts, me_t["opt"])}, "sl": {"pts": sl_pts, "eff": _eff(sl_pts, me_t["opt"])},
        "st": st, "bn": bn, "beat": beat, "notes": notes, "acc": acc, "trends": trends[:6],
        # every manager's efficiency, best first, for the league table
        "teams": [{"team": team_name(t["rid"]), "eff": t["eff"], "pts": t["pts"], "me": t["rid"] == mine["roster_id"]}
                  for t in by_eff],
    }


# ---------------------------------------------------------------------------
# Saved recaps

def _dir(data_dir, tag):
    return os.path.join(data_dir, "recaps", tag)


def _path(data_dir, tag, season, w):
    return os.path.join(_dir(data_dir, tag), "%s_w%02d.json" % (season, w))


def load(data_dir, tag, season, w):
    try:
        with open(_path(data_dir, tag, season, w)) as f:
            d = json.load(f)
        return d if d.get("v") == VERSION else None
    except (OSError, ValueError):
        return None


def save(data_dir, tag, season, w, leagues):
    os.makedirs(_dir(data_dir, tag), exist_ok=True)
    with open(_path(data_dir, tag, season, w), "w") as f:
        json.dump({"v": VERSION, "built": dt.datetime.now().isoformat(timespec="minutes"), "leagues": leagues}, f, separators=(",", ":"))


def page_blob(data_dir, tag, season, league_ids, owner=False):
    """Everything the page needs: {season, weeks: {w: {league: recap}}, trend: {league: [{w, eff, avg, pts, opt, res, bp, sl}]}}.
    The projection-accuracy counts ("acc") stay in the saved files and are left out of the page. owner: also adds
    "admin" (Bench Press lineup efficiency across every tracked team), which only the owner's page gets."""
    weeks, trend = {}, {lid: [] for lid in league_ids}
    for w in range(1, 23):
        d = load(data_dir, tag, season, w)
        if not d:
            continue
        lw = {lid: {k: v for k, v in r.items() if k != "acc"} for lid, r in (d.get("leagues") or {}).items()
              if lid in league_ids and r}
        if not lw:
            continue
        weeks[str(w)] = lw
        for lid, r in lw.items():
            trend[lid].append({"w": w, "eff": r["eff"], "avg": r["lg"]["avg_eff"], "pts": r["pts"], "opt": r["opt"],
                               "res": r["res"], "bp": r["bp"]["eff"], "sl": r["sl"]["eff"]})
    out = {"season": season, "weeks": weeks, "trend": trend}
    if owner:
        out["admin"] = admin_blob(data_dir, season)
    return out


def admin_blob(data_dir, season):
    """Bench Press lineup efficiency over every tracked person's teams (everyone with saved recaps in data/recaps/,
    i.e. batch_users): {weeks: {w: {bp, eff, teams}}, teams: [{user, team, league, weeks: {w: [bp, eff]}}]}. bp/eff in weeks
    are sums of per-team percentages (divide by teams for the average). Weeks without projections (bp 0) are left
    out. batchbenchpress.py builds the owner last, so everyone's latest week is in."""
    root = os.path.join(data_dir, "recaps")
    weeks, teams = {}, []
    for tag in sorted(os.listdir(root)) if os.path.isdir(root) else []:
        mine = {}
        for w in range(1, 23):
            d = load(data_dir, tag, season, w)
            for lid, r in ((d or {}).get("leagues") or {}).items():
                if not r or not (r.get("bp") or {}).get("pts"):
                    continue
                x = weeks.setdefault(str(w), {"bp": 0.0, "eff": 0.0, "teams": 0})
                x["bp"] = round(x["bp"] + r["bp"]["eff"], 2)
                x["eff"] = round(x["eff"] + r["eff"], 2)
                x["teams"] += 1
                t = mine.setdefault(lid, {"user": tag, "team": "", "league": "", "weeks": {}})
                t["league"] = r.get("league") or t["league"]
                t["team"] = next((e["team"] for e in r.get("teams") or [] if e.get("me")), t["team"])
                t["weeks"][str(w)] = [r["bp"]["eff"], r["eff"]]
        teams += list(mine.values())
    return {"weeks": weeks, "teams": teams}
