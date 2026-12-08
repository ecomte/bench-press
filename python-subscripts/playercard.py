"""Player cards (BP-41): what the pop-up shows when you tap a player on the lineup page.

Cards hold stat lines, not points, so one card works in every league: fantasy scoring is a sum of
stat x points-per-stat, so the page scores a card (and any total of stat lines) with the league's own
scoring_settings. That keeps cards free of anyone's rosters or leagues, so the hosted site publishes one
file per player (data/cards/<pid>.json) that every page can load, including live/?u= pages for people
who aren't tracked. The local page (data/lineups/) embeds the cards for its own players instead.

A card:
  season  the season it was built for
  wk   one row per finished week this season:
       [week, opponent, home (1/0), his team's result ("W 27-20"), stat line, Sleeper's projected stat line,
        his rank that week among players at his position (half PPR, or default IDP scoring for defenders)]
       The stat line is 0 for a game his team played without him (once he's played this season, or while
       Sleeper projected him), and the projection is null when Sleeper had none. A bye week is just [week].
  ps   past seasons from data/history/stats/: [[season, games, stat totals]], newest first.
  d    stat totals against the toughest, middle and easiest third of defenses vs his position this season:
       [[games, totals] x 3]. dc: the same over this season plus the past seasons (each ranked on its own).
  rk   his rank at his position on season points so far (same scoring as the weekly ranks).
  vs   past seasons against the teams he can still face (and the last two weeks, for the week buttons):
       {opp: [games, totals, season, week, stat line of the last meeting]}.
"""

import json
import os

import analysis as A
import sitedata as SD

# the same stat keys the site's live data keeps (sitedata.py), plus whatever the build's own leagues score
# plus volume stats that no league scores but the pop-up's per-game table shows (carries, targets, attempts...)
STAT_KEYS = ["pass_att", "pass_cmp", "rush_att", "rec_tgt", "fga", "xpa", "pts_allow", "yds_allow"]
BASE_KEYS = SD.BASE_SCORING_KEYS + STAT_KEYS


def slim(stats, keys):
    return {k: round(v, 2) for k, v in (stats or {}).items() if k in keys and isinstance(v, (int, float)) and v}


def add(tot, stats):
    for k, v in stats.items():
        tot[k] = round(tot.get(k, 0) + v, 2)
    return tot


def team_points(weekly):
    """{(week, team): points the team gave up}, from each team defense's pts_allow. A team's own score is
    what its opponent gave up."""
    out = {}
    for w, rows in weekly.items():
        for r in rows or []:
            pid = r.get("player_id") or ""
            s = r.get("stats") or {}
            if pid.isalpha() and "pts_allow" in s:
                out[(w, r.get("team") or pid)] = s["pts_allow"]
    return out


def result(allowed, w, team, opp):
    mine, theirs = allowed.get((w, opp)), allowed.get((w, team))
    if mine is None or theirs is None:
        return None
    return "%s %d-%d" % ("W" if mine > theirs else "L" if mine < theirs else "T", mine, theirs)


def third(e):
    if not e["opp_rank"] or not e["opp_of"]:
        return None
    q = e["opp_rank"] / float(e["opp_of"])
    return 0 if q <= 1 / 3.0 else 2 if q > 2 / 3.0 else 1


def pos_ranks(logs, pos_of):
    """({(week, pid): rank}, {pid: season rank}) at each player's position, on half-PPR points (default IDP
    scoring for defenders: analysis.week_pts). Sleeper's own pos_rank_* fields only exist for some rows."""
    week_pts, season = {}, {}
    for pid, log in logs.items():
        pos = pos_of(pid)
        if not pos:
            continue
        for e in log:
            week_pts.setdefault((e["week"], pos), []).append((e["pts_half"], pid))
            season.setdefault(pos, {}).setdefault(pid, 0.0)
            season[pos][pid] += e["pts_half"]
    wr, sr = {}, {}
    for (w, pos), xs in week_pts.items():
        for i, (pts, pid) in enumerate(sorted(xs, key=lambda t: -t[0])):
            wr[(w, pid)] = i + 1
    for pos, tot in season.items():
        for i, pid in enumerate(sorted(tot, key=lambda q: -tot[q])):
            sr[pid] = i + 1
    return wr, sr


def build(pids, ctx):
    """{pid: card}. ctx: season, keys (stat keys to keep), players, meta, sched, weekly (this season's
    finished weeks), logs (build_player_logs of them), hist [(season, logs)] newest first,
    proj {week: {pid: projected stats}}, from_week (first week whose opponents go in "vs")."""
    keys, sched, logs, hist, proj = set(ctx["keys"]), ctx["sched"], ctx["logs"], ctx["hist"], ctx["proj"]
    weeks = sorted(ctx["weekly"])
    allowed = team_points(ctx["weekly"])

    def pos_of(pid):
        pl = ctx["players"].get(pid) or ctx["meta"].get(pid) or {}
        return A.player_pos(pl) or ("DEF" if pid.isalpha() else None)
    wrank, srank = pos_ranks(logs, pos_of)
    upcoming = {}
    out = {}
    for pid in pids:
        pl = ctx["players"].get(pid) or ctx["meta"].get(pid) or {}
        pos = A.player_pos(pl) or ("DEF" if pid.isalpha() else None)
        if pos not in A.ALL_POS:
            continue
        team = pid if pos == "DEF" else (pl.get("team") or "")
        by_w = {e["week"]: e for e in logs.get(pid, [])}
        wk, seen = [], False
        split, career = [[0, {}] for _ in range(3)], [[0, {}] for _ in range(3)]
        for w in weeks:
            e = by_w.get(w)
            pj = slim((proj.get(w) or {}).get(pid), keys) or None
            t = (e or {}).get("team") or team
            g = sched.game(w, t) if t else None
            if e:
                seen = True
                st = slim(e["stats"], keys)
                wk.append([w, e["opp"], 1 if g and g["home"] else 0, result(allowed, w, t, e["opp"]), st, pj, wrank.get((w, pid))])
                b = third(e)
                if b is not None:
                    for s in (split, career):
                        s[b][0] += 1
                        add(s[b][1], st)
            elif t and not g:
                wk.append([w])  # bye
            elif g and (seen or pj):
                wk.append([w, g["opp"], 1 if g["home"] else 0, result(allowed, w, t, g["opp"]), 0, pj])
        if team not in upcoming:
            upcoming[team] = set(g["opp"] for w in sched.weeks() if w >= ctx["from_week"]
                                 for g in [sched.game(w, team)] if g) if team else set()
        ps, vs = [], {}
        for season, plogs in hist:
            log = plogs.get(pid) or []
            if not log:
                continue
            tot = {}
            for e in log:
                st = slim(e["stats"], keys)
                add(tot, st)
                b = third(e)
                if b is not None:
                    career[b][0] += 1
                    add(career[b][1], st)
                if e["opp"] in upcoming[team]:
                    v = vs.setdefault(e["opp"], [0, {}, 0, 0, None])
                    v[0] += 1
                    add(v[1], st)
                    if (int(season), e["week"]) > (v[2], v[3]):
                        v[2], v[3], v[4] = int(season), e["week"], st
            ps.append([season, len(log), tot])
        if not wk and not ps:
            continue
        card = {"season": ctx["season"], "wk": wk, "d": split}
        if pid in srank:
            card["rk"] = srank[pid]
        if ps:
            card.update({"ps": ps, "dc": career})
        if vs:
            card["vs"] = vs
        out[pid] = card
    return out


def write_site(site, cards):
    """One file per player under <site>/data/cards/, for pages to load when a player is tapped."""
    folder = os.path.join(os.path.abspath(site), "data", "cards")
    os.makedirs(folder, exist_ok=True)
    for pid, card in cards.items():
        with open(os.path.join(folder, "%s.json" % pid), "w") as f:
            json.dump(card, f, separators=(",", ":"))
