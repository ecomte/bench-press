"""Small Sleeper API client with on-disk caching (standard library only).

Documented API:   https://api.sleeper.app/v1/...  (users, leagues, rosters, matchups, players)
Undocumented API: https://api.sleeper.com/...     (weekly stats, projections, schedule)
The undocumented endpoints are what the Sleeper app itself uses. They are not
officially supported, so if Sleeper changes them this file is the one to fix.
"""

import json
import os
import ssl
import sys
import time
import urllib.error
import urllib.request

V1 = "https://api.sleeper.app/v1"
APP = "https://api.sleeper.com"
POSITIONS = ["QB", "RB", "WR", "TE", "K", "DEF", "DL", "LB", "DB"]

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # the fantasy-football folder
CACHE = os.path.join(ROOT, "data", "cache")

# Set FF_FIXTURES=/path/to/dir to read canned responses instead of the network (testing).
FIXTURES = os.environ.get("FF_FIXTURES")
# Set FF_RECORD=/path/to/dir to save every response under its fixture name (the build's
# Python vs JavaScript parity check replays them).
RECORD = os.environ.get("FF_RECORD")


def _fixture_name(url):
    return url.split("://", 1)[1].replace("/", "_").replace("?", "_").replace("&", "_").replace("[]", "") + ".json"


def _fetch(url, tries=3):
    if FIXTURES:
        path = os.path.join(FIXTURES, _fixture_name(url))
        if not os.path.exists(path):
            raise RuntimeError("missing fixture " + path)
        with open(path) as f:
            return json.load(f)
    req = urllib.request.Request(url, headers={"User-Agent": "ecomte-fantasy-tools/1.0"})
    last = None
    for i in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            last = e
            if e.code == 429:
                time.sleep(5 * (i + 1))
                continue
            if e.code == 404:
                return None
            time.sleep(1 + i)
        except urllib.error.URLError as e:
            last = e
            if isinstance(getattr(e, "reason", None), ssl.SSLError):
                sys.exit(
                    "SSL certificate error talking to Sleeper. Run this script with /usr/bin/python3, "
                    "or run 'Install Certificates.command' from your Python folder in Applications."
                )
            time.sleep(1 + i)
    raise RuntimeError("Could not reach %s (%s)" % (url, last))


def get(url, cache_file=None, max_age_hours=None):
    """GET JSON. With cache_file, reuse the saved copy if it's younger than max_age_hours
    (None = keep forever). Falls back to a stale cached copy if the network fails."""
    data = _get(url, cache_file, max_age_hours)
    if RECORD and data is not None:
        os.makedirs(RECORD, exist_ok=True)
        with open(os.path.join(RECORD, _fixture_name(url)), "w") as f:
            json.dump(data, f)
    return data


def _get(url, cache_file, max_age_hours):
    path = os.path.join(CACHE, cache_file) if cache_file else None
    if path and os.path.exists(path):
        age_h = (time.time() - os.path.getmtime(path)) / 3600.0
        if max_age_hours is None or age_h < max_age_hours:
            with open(path) as f:
                return json.load(f)
    try:
        data = _fetch(url)
    except Exception:
        if path and os.path.exists(path):
            print("  ! network failed for %s, using cached copy" % url)
            with open(path) as f:
                return json.load(f)
        raise
    if path and data is not None:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            json.dump(data, f)
    return data



# ---- documented endpoints -------------------------------------------------

def user(name_or_id):
    return get("%s/user/%s" % (V1, name_or_id))


def nfl_state():
    return get("%s/state/nfl" % V1)


def leagues(user_id, season):
    return get("%s/user/%s/leagues/nfl/%s" % (V1, user_id, season)) or []


def rosters(league_id):
    return get("%s/league/%s/rosters" % (V1, league_id)) or []


def league_users(league_id):
    return get("%s/league/%s/users" % (V1, league_id)) or []


def matchups(league_id, week, done=False):
    """Every team's matchup for a week (starters, players_points). done=True keeps it for good (a finished week
    doesn't change), otherwise it's fetched fresh."""
    if done:
        return get("%s/league/%s/matchups/%s" % (V1, league_id, week), "mu/%s_%s.json" % (league_id, week)) or []
    return get("%s/league/%s/matchups/%s" % (V1, league_id, week)) or []


def losers_bracket(league_id):
    """Consolation / toilet bowl bracket, same match shape as winners_bracket."""
    return get("%s/league/%s/losers_bracket" % (V1, league_id)) or []


def winners_bracket(league_id):
    """Playoff bracket: matches with r (round), m, t1/t2 (roster ids), w/l (winner/loser) and p (the place the match decides)."""
    return get("%s/league/%s/winners_bracket" % (V1, league_id)) or []


def transactions(league_id, week, done=False):
    """A week's waiver claims, free-agent adds and trades: type, status, adds {player_id: roster_id}. Kept 12 hours, or for
    good once the week is long over (done=True: nothing new lands in an old week)."""
    return get("%s/league/%s/transactions/%s" % (V1, league_id, week), "tx/%s_%s.json" % (league_id, week),
               max_age_hours=None if done else 12) or []


def traded_picks(league_id):
    """Future draft picks that changed hands: season, round, roster_id (the original owner), owner_id (who has it now). Kept 12 hours."""
    return get("%s/league/%s/traded_picks" % (V1, league_id), "tx/picks_%s.json" % league_id, max_age_hours=12) or []


def draft(draft_id):
    """A draft: season, status, start_time and last_picked (ms). Kept a day."""
    return get("%s/draft/%s" % (V1, draft_id), "drafts/draft_%s.json" % draft_id, max_age_hours=24) or {}


def draft_picks(draft_id):
    """Every pick of a draft: player_id, picked_by (user id), round, pick_no. Kept a day once fetched."""
    return get("%s/draft/%s/picks" % (V1, draft_id), "drafts/picks_%s.json" % draft_id, max_age_hours=24) or []


def players():
    """~5MB map of every player. Sleeper asks that this be pulled at most once a day."""
    return get("%s/players/nfl" % V1, "players.json", max_age_hours=20)


# ---- undocumented app endpoints ---------------------------------------------

def _pos_query():
    return "&".join("position[]=%s" % p for p in POSITIONS)


def week_stats(season, week, final=True, max_age_hours=6):
    """Actual stats for every player-game in a week. Finished weeks are cached for good;
    the most recent week is refreshed every few hours (stat corrections land Tue/Wed), and the
    week in progress is refreshed on almost every run (max_age_hours=0.1) for live/final points."""
    url = "%s/stats/nfl/%s/%s?season_type=regular&%s" % (APP, season, week, _pos_query())
    # "_idp": caches from before IDP support only hold offense and team defenses
    return get(url, "stats_%s_w%02d_idp.json" % (season, week), max_age_hours=None if final else max_age_hours) or []


def week_projections(season, week, max_age_hours=1):
    """Sleeper's projections for a week. A finished week's never change, so the player cards keep them
    for good (max_age_hours=None)."""
    url = "%s/projections/nfl/%s/%s?season_type=regular&%s" % (APP, season, week, _pos_query())
    return get(url, "proj_%s_w%02d_idp.json" % (season, week), max_age_hours=max_age_hours) or []


def schedule(season):
    return get("%s/schedule/nfl/regular/%s" % (APP, season), "schedule_%s.json" % season, max_age_hours=1) or []
