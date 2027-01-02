/* Bench Press live refresh: builds the same lineup data as benchpress.py, in the browser.
 *
 * The scheduled build publishes the slow-changing data to data/ next to this file
 * (player list, defense-vs-position ranks, each player's game log). A refresh then only
 * fetches this week's leagues, rosters, matchups, projections and live points from Sleeper,
 * and runs the same scoring, matchup adjustment, lineup fill and alerts as the Python.
 *
 * Keep this in step with benchpress.py and python-subscripts/analysis.py; the build's
 * parity check (tools/parity.js) compares the two on every run.
 *
 * Works in a browser (window.BenchPress) and in Node (module.exports) for the parity check.
 */
(function (root) {
  "use strict";

  const V1 = "https://api.sleeper.app/v1";
  const APP = "https://api.sleeper.com";
  const IDP_POS = ["DL", "LB", "DB"];
  const POSITIONS = ["QB", "RB", "WR", "TE", "K", "DEF"].concat(IDP_POS);
  const ALL_POS = POSITIONS;

  const SLOT_ELIG = {
    QB: ["QB"], RB: ["RB"], WR: ["WR"], TE: ["TE"], K: ["K"], DEF: ["DEF"],
    FLEX: ["RB", "WR", "TE"],
    WRRB_FLEX: ["RB", "WR"],
    REC_FLEX: ["WR", "TE"],
    SUPER_FLEX: ["QB", "RB", "WR", "TE"],
    DL: ["DL"], LB: ["LB"], DB: ["DB"],
    IDP_FLEX: ["DL", "LB", "DB"],
  };
  const SLOT_LABEL = { SUPER_FLEX: "SF", WRRB_FLEX: "W/R", REC_FLEX: "W/T", FLEX: "FLEX", IDP_FLEX: "IDP" };
  const OUT_STATUSES = new Set(["Out", "IR", "PUP", "Sus", "NA", "COV", "DNR"]);
  // injury tags a player can come back from by kickoff (a Return watch if Sleeper still projects him)
  const RETURN_STATUSES = new Set(["Out", "IR", "PUP"]);
  const PITTS_ID = "7553";  // Sleeper id of Kyle Pitts (TE), for the Kyle Pitts alert (BP-45)
  const HURT = new Set(["Out", "IR", "Doubtful", "PUP", "Sus"]);

  // ---- small helpers (Python equivalents in analysis.py) -------------------------

  const num = (x) => { const n = parseFloat(x); return Number.isFinite(n) ? n : 0; };
  // Python's round(): exact decimal value, ties to even (round(500.25, 1) == 500.2)
  function pyRound(x, n) {
    if (!Number.isFinite(x)) return x;
    const [ip, fp] = Math.abs(x).toFixed(80).split(".");
    const digits = ip + fp.slice(0, n), rest = fp.slice(n);
    const up = rest[0] > "5" || (rest[0] === "5" && (/[1-9]/.test(rest.slice(1)) || +digits[digits.length - 1] % 2 === 1));
    const v = Number(BigInt(digits) + (up ? 1n : 0n)) / Math.pow(10, n);
    return x < 0 ? -v : v;
  }
  const r1 = (x) => pyRound(x, 1);
  const r2 = (x) => pyRound(x, 2);
  const f1 = (x) => pyRound(x, 1).toFixed(1);  // Python "%.1f"
  const isAlpha = (s) => /^[A-Za-z]+$/.test(s || "");

  function score(stats, scoring) {
    let total = 0;
    for (const k in stats || {}) {
      const w = scoring[k], v = stats[k];
      if (w && typeof v === "number") total += v * w;
    }
    return r2(total);
  }

  function playerPos(pl) {
    if (!pl) return null;
    if (ALL_POS.includes(pl.position)) return pl.position;
    for (const p of pl.fantasy_positions || []) if (ALL_POS.includes(p)) return p;
    return pl.position || null;
  }

  // player_fpos() in analysis.py: some defenders can fill two IDP spots (DL and LB)
  function playerFpos(pl, pos) {
    if (!IDP_POS.includes(pos)) return [pos];
    return [pos].concat(((pl || {}).fantasy_positions || []).filter(p => IDP_POS.includes(p) && p !== pos));
  }

  function playerName(pid, pl) {
    if (!pl) return pid;
    return ((pl.first_name || "") + " " + (pl.last_name || "")).trim() || pid;
  }

  function ordinal(n) {
    const suf = (n % 100 >= 10 && n % 100 <= 20) ? "th" : ({ 1: "st", 2: "nd", 3: "rd" }[n % 10] || "th");
    return n + suf;
  }

  function matchupText(pos, row) {
    if (!row) return "";
    const r = row.rank, of = row.of;
    if (pos === "DEF" || IDP_POS.includes(pos)) {
      return r <= of / 2 ? ordinal(r) + "-toughest offense for " + pos + "s" : ordinal(of - r + 1) + "-friendliest offense for " + pos + "s";
    }
    return r <= of / 2 ? ordinal(r) + "-toughest vs " + pos : ordinal(of - r + 1) + "-easiest vs " + pos;
  }

  const SKILL_POS = ["QB", "RB", "WR", "TE"];

  // teammate_notes() in analysis.py: hurt offensive teammates (RB out = more carries for the other RBs,
  // top WR/TE out = more targets for the other receivers, fewer weapons for the QB)
  function teammateNotes(pid, pos, team, inj) {
    if (!team || !SKILL_POS.includes(pos)) return [];
    const hurt = ((inj[team] || {}).off || []).filter(x => x.id !== pid && HURT.has(x.status));
    const names = xs => xs.slice(0, 2).map(x => (x.base || x.pos) + " " + x.name + " (" + x.status + ")").join(", ");
    const top = hurt.filter(x => (x.base === "WR" || x.base === "TE") && x.order === 1);
    if (pos === "RB") {
      const rbs = hurt.filter(x => x.base === "RB");
      return rbs.length ? ["More carries: teammate " + names(rbs)] : [];
    }
    if (pos === "WR" || pos === "TE") return top.length ? ["More targets: teammate " + names(top)] : [];
    return top.length ? ["Fewer weapons: " + names(top)] : [];
  }

  // matchup_mult() in analysis.py: a tough-matchup penalty, partly waived for players who hold up
  function matchupMult(row, hold) {
    let mult = row ? row.mult : 1.0;
    if (mult < 1 && hold) mult = pyRound(1 - (1 - mult) * (1 - hold), 3);
    return mult;
  }

  // team defenses ranked by season points per game in one league's scoring; rank 1 = best (def_ranks)
  function defRanks(logs, scoring) {
    const avgs = {};
    for (const pid in logs) {
      const log = logs[pid];
      if (!isAlpha(pid) || !log || !log.length) continue;
      avgs[pid] = log.reduce((a, s) => a + score(s, scoring), 0) / log.length;
    }
    const order = Object.keys(avgs).sort((a, b) => (avgs[b] - avgs[a]) || (a < b ? -1 : a > b ? 1 : 0));
    const out = {};
    order.forEach((t, i) => { out[t] = { rank: i + 1, of: order.length, avg: pyRound(avgs[t], 1) }; });
    return out;
  }

  // why a starting defense is worth replacing: bottom-n on the season, or facing a top-n offense (def_swap_reason)
  function defSwapReason(p, ranks, n) {
    const why = [];
    const r = ranks[p.team];
    if (r && r.of >= 2 * n && r.rank > r.of - n) why.push("is the " + ordinal(r.of - r.rank + 1) + "-worst defense this season (" + f1(r.avg) + " pts a game)");
    if (p.rank && (p.of || 0) >= 2 * n && p.rank <= n) why.push("faces " + p.opp + " (the " + p.matchup + ")");
    return why.join(" and ");
  }

  function parseDate(s) {
    const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s || "");
    return m ? new Date(+m[1], +m[2] - 1, +m[3]) : null;
  }

  function dayLabel(s) {
    const d = parseDate(s);
    return d ? ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"][d.getDay()] : "";
  }

  // today: "YYYY-MM-DD"
  function gameState(game, today) {
    if (!game) return null;
    const status = String(game.status || "").toLowerCase();
    const playedBefore = !!game.date && parseDate(game.date) && game.date < today;
    if (status === "complete" || ((status === "pre_game" || status === "") && playedBefore)) return "final";
    if (status !== "pre_game" && status !== "") return "live";
    return "pre";
  }

  // US Eastern date and minutes past midnight for a moment in time
  function easternClock(now) {
    try {
      const p = {};
      new Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", year: "numeric", month: "2-digit", day: "2-digit",
        hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).formatToParts(now).forEach(x => { p[x.type] = x.value; });
      return { date: p.year + "-" + p.month + "-" + p.day, min: (+p.hour % 24) * 60 + (+p.minute) };
    } catch (e) {
      return { date: localISODate(now), min: now.getHours() * 60 + now.getMinutes() };
    }
  }

  // game_left() in analysis.py: rough share of a game still to play, from the usual kickoff slots
  function gameLeft(game, gstate, clock) {
    if (gstate === "final") return 0;
    if (gstate !== "live") return 1;
    const gd = parseDate(game.date), cd = parseDate(clock.date);
    if (!gd || !cd) return 0.5;
    const mins = Math.round((Date.UTC(cd.getFullYear(), cd.getMonth(), cd.getDate()) - Date.UTC(gd.getFullYear(), gd.getMonth(), gd.getDate())) / 86400000) * 1440 + clock.min;
    let kick;
    if (gd.getDay() === 1 || gd.getDay() === 4) kick = 20 * 60 + 15;
    else if (mins - 13 * 60 < 210) kick = 13 * 60;
    else if (mins < 20 * 60 + 20) kick = 16 * 60 + 15;
    else kick = 20 * 60 + 20;
    return Math.min(1, Math.max(0.05, 1 - (mins - kick) / 195));
  }

  function fmtG(x) { return String(Number(Number(x).toPrecision(2))); }

  function leagueFormat(lg) {
    const ss = lg.scoring_settings || {};
    const rp = lg.roster_positions || [];
    const ppr = num(ss.rec);
    const fmt = { 1: "PPR", 0.5: "Half PPR", 0: "Standard" }[ppr] || fmtG(ppr) + " PPR";
    const bits = [{ 0: "Redraft", 1: "Keeper", 2: "Dynasty" }[(lg.settings || {}).type] || "League",
      (lg.total_rosters || 0) + " teams", fmt];
    if (rp.includes("SUPER_FLEX")) bits.push("Superflex");
    if (num(ss.bonus_rec_te)) bits.push("TE +" + fmtG(num(ss.bonus_rec_te)));
    if (num(ss.pass_td) !== 4) bits.push(String(num(ss.pass_td)) + " pt pass TD");
    return bits.join(" · ");
  }

  // ---- schedule ---------------------------------------------------------------------

  function Schedule(games) {
    this.games = games || [];
    this.byWeek = {};
    for (const g of this.games) {
      const w = g.week;
      const wk = this.byWeek[w] || (this.byWeek[w] = {});
      wk[g.home] = { opp: g.away, home: true, date: g.date, status: g.status };
      wk[g.away] = { opp: g.home, home: false, date: g.date, status: g.status };
    }
  }
  Schedule.prototype.weeks = function () { return Object.keys(this.byWeek).map(Number).sort((a, b) => a - b); };
  // Sleeper's median game (settings.league_average_match): each regular-season week also counts a win for a top-half
  // score and a loss otherwise; roster wins/losses leave it out. Finished weeks are cached in storage (they don't change).
  async function medianRecords(src, lg, sched, currentWeek, storage) {
    const sett = lg.settings || {};
    if (!num(sett.league_average_match)) return {};  // (the reviews' weekly median results come from the build)
    const ps = num(sett.playoff_week_start) || 99, out = {};
    for (let w = 1; w < ps; w++) {
      if (!sched.weekComplete(w)) break;
      const key = "benchpress.mu." + lg.league_id + "." + w;
      let pts = null;
      try { pts = JSON.parse((storage && storage.getItem(key)) || "null"); } catch (e) { pts = null; }
      if (!pts) {
        const mu = (await src.v1("/league/" + lg.league_id + "/matchups/" + w)) || [];
        pts = {};
        mu.forEach(m => { pts[m.roster_id] = num(m.points); });
        if (w < currentWeek - 1 && storage) try { storage.setItem(key, JSON.stringify(pts)); } catch (e) { /* full */ }
      }
      const vals = Object.values(pts);
      if (!vals.length || !vals.some(Boolean)) continue;
      Object.entries(pts).forEach(([r, v]) => {
        const above = vals.filter(x => x > v).length;
        (out[r] = out[r] || [0, 0])[above < vals.length / 2 ? 0 : 1] += 1;
      });
    }
    return out;
  }
  function recStr(st, med) {
    const m = med || [0, 0], w = num(st.wins) + m[0], l = num(st.losses) + m[1];
    return w + "-" + l + (st.ties ? "-" + st.ties : "");
  }

  Schedule.prototype.weekComplete = function (w) {
    const gs = this.games.filter(g => g.week === w);
    return gs.length > 0 && gs.every(g => g.status === "complete");
  };
  Schedule.prototype.targetWeek = function () {
    const ws = this.weeks();
    for (const w of ws) if (!this.weekComplete(w)) return w;
    return ws.length ? ws[ws.length - 1] : 1;
  };
  Schedule.prototype.game = function (w, t) { return (this.byWeek[w] || {})[t] || null; };
  Schedule.prototype.teams = function () {
    const s = new Set();
    for (const w in this.byWeek) for (const t in this.byWeek[w]) s.add(t);
    return s;
  };
  Schedule.prototype.byes = function (w) {
    const playing = this.byWeek[w] || {};
    return [...this.teams()].filter(t => !(t in playing)).sort();
  };

  // ---- auto-subs (auto_subs, sub_state, sub_can_score, sub_options in analysis.py) -------------

  const AUTO_SUB_KEYS = ["auto_subs", "autosubs", "auto_sub", "subs"];
  const STARTER_KEYS = ["starter", "starter_id", "player_id", "original", "from"];
  const SUB_KEYS = ["sub", "sub_id", "auto_sub", "substitute", "to"];
  const isObj = (v) => v && typeof v === "object" && !Array.isArray(v);

  function autoSubs(...objs) {
    for (const o of objs) {
      for (const where of [o || {}, (o || {}).metadata || {}, (o || {}).settings || {}]) {
        if (!isObj(where)) continue;
        for (const k of AUTO_SUB_KEYS) {
          const v = where[k];
          const out = {};
          if (isObj(v)) {
            for (const a in v) if (a && v[a] && String(v[a]) !== "0") out[String(a)] = String(v[a]);
          } else if (Array.isArray(v)) {
            for (const e of v) {
              let a, b;
              if (isObj(e)) {
                a = (STARTER_KEYS.find(x => e[x]) || null); a = a && e[a];
                b = (SUB_KEYS.find(x => e[x]) || null); b = b && e[b];
              } else if (Array.isArray(e) && e.length === 2) [a, b] = e;
              else continue;
              if (a && b && String(b) !== "0") out[String(a)] = String(b);
            }
          }
          if (Object.keys(out).length) return out;
        }
      }
    }
    return {};
  }

  function subState(s) {
    if (s.locked) return (!s.available || (s.game_state === "final" && !s.played)) ? "in" : "unused";
    if (!s.available) return "in";
    return s.status === "Doubtful" ? "doubtful" : "backup";
  }

  const subCanScore = (b) => (b.locked ? (b.played || b.game_state === "live") : b.available);

  function subOptions(slot, s, bench) {
    const elig = SLOT_ELIG[slot] || [];
    return bench.filter(b => b.available && !b.locked && b.date && s.date && b.date < s.date &&
      (b.fpos || [b.pos]).some(x => elig.includes(x)));
  }

  // played() in analysis.py, plus Sleeper's game-day actives flag
  function playedWeek(stats, pid) {
    const s = stats || {};
    return num(s.gp) > 0 || num(s.off_snp) > 0 || num(s.def_snp) > 0 || isAlpha(pid) || num(s.gms_active) > 0;
  }

  // ---- lineup optimizer (fill_lineup in analysis.py) ------------------------------------
  // pool is an array of [pid, info] in roster order, so ties break the same way as Python.

  function fillLineup(slots, pool, key, preset, exclude) {
    const order = slots.map((s, i) => i)
      .sort((a, b) => ((SLOT_ELIG[slots[a]] || []).length || 99) - ((SLOT_ELIG[slots[b]] || []).length || 99) || a - b);
    preset = preset || slots.map(() => null);
    const used = new Set([...preset.filter(Boolean), ...(exclude || [])]);
    const result = preset.slice();
    for (const i of order) {
      const elig = SLOT_ELIG[slots[i]];
      if (!elig || result[i]) continue;
      let best = null, bestVal = null;
      for (const [pid, p] of pool) {
        if (used.has(pid) || !(p.fpos || [p.pos]).some(x => elig.includes(x)) || !p.available) continue;
        if (best === null || p[key] > bestVal) { best = pid; bestVal = p[key]; }
      }
      if (best !== null) { used.add(best); result[i] = best; }
    }
    return result;
  }

  // ---- time stamp ("Sat Oct 17, 3:22 PM EDT") --------------------------------------------

  function easternStamp(now) {
    try {
      const parts = {};
      new Intl.DateTimeFormat("en-US", {
        timeZone: "America/New_York", weekday: "short", month: "short", day: "numeric",
        hour: "numeric", minute: "2-digit", timeZoneName: "short",
      }).formatToParts(now).forEach(p => { parts[p.type] = p.value; });
      return parts.weekday + " " + parts.month + " " + parts.day + ", " + parts.hour + ":" + parts.minute + " " +
        parts.dayPeriod + " " + parts.timeZoneName;
    } catch (e) {
      return now.toString();
    }
  }

  function localISODate(d) {
    const p = (n) => String(n).padStart(2, "0");
    return d.getFullYear() + "-" + p(d.getMonth() + 1) + "-" + p(d.getDate());
  }

  // ---- data access ------------------------------------------------------------------------

  // opts.fetchJSON(url) -> parsed JSON or null (404). opts.base: URL of the site root (data/ lives there).
  function makeSource(opts) {
    const fetchJSON = opts.fetchJSON || (async (url) => {
      const r = await fetch(url, { cache: "no-store" });
      if (r.status === 404) return null;
      if (!r.ok) throw new Error(url + " returned " + r.status);
      return r.json();
    });
    const site = (name) => fetchJSON(opts.base.replace(/\/?$/, "/") + "data/" + name);
    // Sleeper's app endpoints first; the build's copy if the browser can't reach them.
    async function app(url, mirror) {
      try {
        const d = await fetchJSON(url);
        if (d) return d;
      } catch (e) { /* fall through to the copy */ }
      if (!mirror) return null;
      try { return await site(mirror); } catch (e) { return null; }
    }
    return { v1: (path) => fetchJSON(V1 + path), app, site };
  }

  const posQuery = () => POSITIONS.map(p => "position[]=" + p).join("&");

  // ---- the build (main() in benchpress.py) ---------------------------------------------------

  async function build(opts) {
    const src = makeSource(opts);
    const now = opts.now || new Date();
    const today = opts.today || localISODate(now);
    const clock = easternClock(now);
    const [stat, players] = await Promise.all([src.site("static.json"), src.site("players.json")]);
    if (!stat || !players) throw new Error("The site's data files are missing. Wait for the next scheduled build.");

    const W = num(stat.matchup_weight === undefined ? 0.5 : stat.matchup_weight);
    const ownerName = String((stat.owner || {}).username || "").toLowerCase();
    const uname = String(opts.username || "").replace(/^@/, "");
    if (!uname) throw new Error("No Sleeper username given.");
    const other = uname.toLowerCase() !== ownerName;
    const nick = other ? {} : (stat.league_nicknames || {});

    const me = await src.v1("/user/" + encodeURIComponent(other ? uname : ((stat.owner || {}).user_id || uname)));
    if (!me) throw new Error("Couldn't find Sleeper user \"" + uname + "\".");
    const tag = String(me.username || uname).toLowerCase();
    const userId = me.user_id;
    const state = (await src.v1("/state/nfl")) || {};
    const season = String(stat.season || state.league_season || state.season);

    const sched = new Schedule(await src.app(APP + "/schedule/nfl/regular/" + season, "schedule.json") || []);
    const currentWeek = sched.targetWeek();
    const week = opts.week || currentWeek;
    // a week picked with the week buttons, not the one being played now
    const otherWeek = week !== currentWeek;
    const wk2 = String(week).padStart(2, "0");
    const q = "?season_type=regular&" + posQuery();

    const projList = await src.app(APP + "/projections/nfl/" + season + "/" + week + q, "projections_w" + wk2 + ".json") || [];
    const proj = {};
    for (const r of projList) if (r.player_id) proj[r.player_id] = r;
    const started = Object.keys(sched.byWeek[week] || {}).filter(t => gameState(sched.game(week, t), today) !== "pre");
    const liveStats = {};
    if (started.length) {
      const live = await src.app(APP + "/stats/nfl/" + season + "/" + week + q, "live_w" + wk2 + ".json") || [];
      for (const r of live) if (r.player_id) liveStats[r.player_id] = r.stats || {};
    }

    const dvp = stat.dvp || {};
    const tough = stat.tough || {};
    const smashGap = num(stat.smash_gap === undefined ? 3.0 : stat.smash_gap);
    const returnMin = num(stat.return_min === undefined ? 5.0 : stat.return_min);
    const defN = parseInt(stat.def_swap_ranks === undefined ? 8 : stat.def_swap_ranks, 10);
    const faMin = num(stat.fa_min === undefined ? 5.0 : stat.fa_min);
    const kpOn = stat.kp !== false;  // Kyle Pitts joke on/off (config kyle_pitts_alert)
    const logs = stat.logs || {};
    const inj = stat.injuries || {};
    const byesNow = sched.byes(week);

    function injuryOf(pid, gstate) {
      if (otherWeek && gstate === "final") return "";  // today's injury doesn't apply to a game already played
      const pr = proj[pid];
      if (pr && pr.player != null) return pr.player.injury_status || "";
      return (players[pid] || {}).injury_status || "";
    }

    let leagues = ((await src.v1("/user/" + userId + "/leagues/nfl/" + season)) || [])
      .filter(l => l.status !== "pre_draft")
      .filter(l => !(stat.ignore_leagues || []).includes(l.league_id));
    const order = stat.league_order || [];
    const rankOf = (l) => (order.includes(l.league_id) ? order.indexOf(l.league_id) : 99);
    leagues.sort((a, b) => rankOf(a) - rankOf(b) || (a.name < b.name ? -1 : a.name > b.name ? 1 : 0));

    const snapKey = "benchpress.snapshot." + tag;
    let oldSnap = {};
    try { oldSnap = JSON.parse((opts.storage && opts.storage.getItem(snapKey)) || "{}"); } catch (e) { oldSnap = {}; }
    const newSnap = {};
    const outLeagues = [];

    for (const lg of leagues) {
      const lid = lg.league_id;
      const short = nick[lid] || nick[lg.name] || lg.name;
      const ss = lg.scoring_settings || {};
      const rp = lg.roster_positions || [];
      const slots = rp.filter(s => s !== "BN" && s !== "IR" && s !== "TAXI");
      const [rosters, lusers, mu] = await Promise.all([
        src.v1("/league/" + lid + "/rosters"), src.v1("/league/" + lid + "/users"), src.v1("/league/" + lid + "/matchups/" + week)]);
      const users = {};
      for (const u of lusers || []) users[u.user_id] = u;
      const mine = (rosters || []).find(r => r.owner_id === userId || (r.co_owners || []).includes(userId));
      if (!mine) continue;
      const med = await medianRecords(src, lg, sched, currentWeek, opts.storage);  // median-game wins/losses (benchpress.py median_records)
      const rosterIds = {};
      for (const r of rosters) rosterIds[r.roster_id] = r;

      const mineMu = (mu || []).find(m => m.roster_id === mine.roster_id);
      // another week: the roster and starters Sleeper kept for that week (a past week shows who you really started)
      const weekMu = otherWeek && mineMu ? mineMu : null;
      const setStarters = (xs) => (xs || []).some(x => x && x !== "0");
      const allPids = ((weekMu && (weekMu.players || []).length ? weekMu : mine).players || []).filter(Boolean);
      const reserve = new Set(mine.reserve || []);
      const taxi = new Set(mine.taxi || []);

      // roster changes are only tracked for the week being played, so switching weeks doesn't trip them
      const prev = new Set(otherWeek ? [] : (oldSnap[lid] || []));
      const added = prev.size ? allPids.filter(p => !prev.has(p)) : [];
      const dropped = [...prev].filter(p => !allPids.includes(p));
      newSnap[lid] = allPids;

      function info(pid) {
        const pl = players[pid] || {};
        const pos = playerPos(pl) || (isAlpha(pid) ? "DEF" : "?");
        const team = pos === "DEF" ? pid : (pl.team || "");
        const pr = proj[pid];
        const game = team ? sched.game(week, team) : null;
        const gstate = gameState(game, today);
        const status = injuryOf(pid, gstate);
        const locked = gstate === "live" || gstate === "final";
        const actual = (locked && pid in liveStats) ? score(liveStats[pid], ss) : (locked ? 0 : null);
        let sleeperPts = score((pr || {}).stats, ss);
        if (IDP_POS.includes(pos) && !sleeperPts) {
          // no Sleeper projection for this defender: use his season average in this league's scoring
          const past = (logs[pid] || []).map(s => score(s, ss));
          sleeperPts = past.length ? past.reduce((a, b) => a + b, 0) / past.length : 0;
        }
        const opp = game ? game.opp : null;
        const row = opp ? ((dvp[pos] || {})[opp] || null) : null;
        const tp = SKILL_POS.includes(pos) ? (tough[pid] || null) : null;
        const mult = matchupMult(row, tp ? tp.hold : 0);
        const easy = row ? (row.easy || 0) : 0;
        const adj = sleeperPts * (1 + W * (mult - 1) + easy);
        let why = "";
        if (!team) why = "Free agent / no team";
        else if (!game) why = "BYE";
        else if (OUT_STATUSES.has(status)) why = status;
        const factor = status === "Doubtful" ? 0.25 : 1.0;
        const pts = (logs[pid] || []).map(s => score(s, ss));
        const notes = [];
        if (opp && ["QB", "RB", "WR", "TE"].includes(pos)) {
          const hurt = ((inj[opp] || {}).def || []).filter(x => HURT.has(x.status));
          if (hurt.length) notes.push("Opp D banged up: " + hurt.slice(0, 4).map(x => x.pos + " " + x.name + " (" + x.status + ")").join(", "));
        }
        if (team && ["RB", "WR", "TE"].includes(pos)) {
          for (const x of (inj[team] || {}).off || []) {
            if (x.pos === "QB" && HURT.has(x.status)) notes.push("His QB " + x.name + " is " + x.status);
          }
        }
        if (gstate === "pre") notes.push(...teammateNotes(pid, pos, team, inj));  // hurt teammates: only useful before kickoff
        if (easy && sleeperPts) {
          const pct = pyRound(100 * (W * (mult - 1) + easy), 0);
          notes.push("W Feast: " + matchupText(pos, row) + ", projection boosted " + (pct >= 0 ? "+" : "") + pct + "%");
        } else if (row && row.feast && sleeperPts) {
          notes.push("W Feast: " + matchupText(pos, row));  // boost turned off (easy_matchup_boost 0): the label stays
        }
        if (tp && row && row.mult < 1) {
          notes.push("Handles tough Ds better than most " + pos + "s");
        }
        const last3 = pts.slice(-3);
        return {
          id: pid,
          name: pos !== "DEF" ? playerName(pid, players[pid]) : ((pl.first_name || pid) + " " + (pl.last_name || "")).trim(),
          pos, fpos: playerFpos(pl, pos), team, status,
          opp, home: game ? game.home : null, day: game ? dayLabel(game.date) : "",
          date: game ? game.date : null,
          sleeper: r2(sleeperPts * factor), adj: r2(adj * factor),
          raw_sleeper: r2(sleeperPts),
          mult, easy, hold: tp ? tp.hold : 0, prk: (stat.pos_rank || {})[pid] || null,
          rank: row ? row.rank : null, of: row ? row.of : null,
          matchup: matchupText(pos, row), available: why === "",
          why, notes,
          gp: pts.length, avg: pts.length ? r1(pts.reduce((a, b) => a + b, 0) / pts.length) : null,
          last3: pts.length ? r1(last3.reduce((a, b) => a + b, 0) / last3.length) : null,
          reserve: reserve.has(pid), taxi: taxi.has(pid),
          locked, game_state: gstate, actual,
          // took the field this week (Sleeper marks game-day actives with gms_active)
          played: locked && playedWeek(liveStats[pid], pid),
          left: gameLeft(game, gstate, clock),
        };
      }

      const pool = new Map(allPids.map(pid => [pid, info(pid)]));
      const startable = [...pool].filter(([, p]) => !p.reserve && !p.taxi);
      for (const [, p] of startable) {
        p.value_adj = p.available ? p.adj : -1;
        p.value_sleeper = p.available ? p.sleeper : -1;
      }
      const cur = ((weekMu && setStarters(weekMu.starters) ? weekMu.starters : mine.starters) || []).slice();
      while (cur.length < slots.length) cur.push(null);
      const preset = cur.map(c => (c && c !== "0" && pool.has(c) && pool.get(c).locked) ? c : null);
      const frozen = startable.filter(([, p]) => p.locked).map(([pid]) => pid);
      const rec = fillLineup(slots, startable, "value_adj", preset, frozen);
      const recSleeper = fillLineup(slots, startable, "value_sleeper", preset, frozen);

      const P = (pid) => (!pid || pid === "0") ? null : (pool.get(pid) || info(pid));

      const recSet = new Set(rec.filter(Boolean));
      const curSet = new Set(cur.filter(x => x && x !== "0"));

      // ---- auto-subs: {starter: bench player whose points count if the starter doesn't play} ----
      const subs = {};
      for (const [a, b] of Object.entries(autoSubs(mineMu, mine))) if (curSet.has(a) && pool.has(b) && !curSet.has(b)) subs[a] = b;
      // projected final: real points so far plus the projection for what's left of the game
      const ptsOf = (p, key) => (p.locked ? (p.actual || 0) + p[key] * p.left : p[key]);
      // slot_pts() in benchpress.py: a starter's points, counting his auto-sub when the sub isn't also starting
      function slotPts(x, key, ids) {
        const b = subs[x];
        if (!b || ids.has(b)) return ptsOf(P(x), key);
        const p = P(x), q = P(b);
        const st = subState(p);
        const sub = subCanScore(q) ? ptsOf(q, key) : 0;
        if (st === "in") return sub;
        if (st === "doubtful") return ptsOf(p, key) + 0.75 * sub;  // a Doubtful starter counts 25%; the sub covers the rest
        return ptsOf(p, key);
      }
      function slotLive(x) {
        const p = P(x), b = subs[x];
        if (b && subState(p) === "in") return P(b).locked ? (P(b).actual || 0) : 0;
        return p.locked ? (p.actual || 0) : 0;
      }

      const lineup = slots.map((s, i) => {
        const rId = SLOT_ELIG[s] ? rec[i] : (cur[i] !== "0" ? cur[i] : null);
        const entry = { slot: s, label: SLOT_LABEL[s] || s, rec: P(rId), cur: P(cur[i]), sleeper: P(recSleeper[i]) };
        if (cur[i] in subs) {
          entry.autosub = { player: P(subs[cur[i]]), state: subState(P(cur[i])),
            adj: r2(slotPts(cur[i], "adj", new Set())), sleeper: r2(slotPts(cur[i], "sleeper", new Set())) };
        }
        return entry;
      });
      const byName = (a, b) => (a.name < b.name ? -1 : a.name > b.name ? 1 : 0);
      const bench = [...pool].filter(([pid, p]) => !recSet.has(pid) && !p.reserve && !p.taxi).map(([, p]) => p)
        .sort((a, b) => (b.adj - a.adj) || byName(a, b));
      const stash = [...pool.values()].filter(p => p.reserve || p.taxi).sort(byName);

      // ---- alerts ----
      const alerts = [];
      slots.forEach((s, i) => {
        const c = P(cur[i]);
        const lbl = SLOT_LABEL[s] || s;
        if (c && c.locked) return;
        const b = P(subs[cur[i]]);
        let ok = false;
        if (b) {
          // this starter has an auto-sub: say who covers him, and flag a sub that can't
          ok = subCanScore(b);
          if (!ok) {
            alerts.push({ level: "bad", text: c.name + "'s auto-sub " + b.name + " " + (b.locked ? "didn't play" : "is " + (b.why !== "BYE" ? b.why : "on a bye")) + ". Pick a different auto-sub." });
          } else if (!b.locked && b.date && c.date && b.date > c.date) {
            alerts.push({ level: "bad", text: c.name + "'s auto-sub " + b.name + " plays after him (" + b.day + " vs " + c.day + "), so the sub can't kick in." });
          } else if (!c.available) {
            alerts.push({ level: "warn", text: c.name + " is " + (c.why !== "BYE" ? c.why : "on a bye") + " at " + lbl + "; his auto-sub " + b.name + " scores for him (" + f1(ptsOf(b, "sleeper")) + ")." });
            return;
          } else if (c.status === "Doubtful") {
            alerts.push({ level: "warn", text: c.name + " is Doubtful (" + (c.day || "?") + " game); auto-sub " + b.name + " (" + (b.day || "?") + ") covers him if he sits." });
            return;
          }
          if (ok && c.available) {
            alerts.push({ level: "info", text: "Auto-sub set: " + b.name + " (" + (b.day || "?") + ", " + f1(ptsOf(b, "sleeper")) + ") covers " + c.name + " (" + (c.day || "?") + ")" +
              (c.status === "Questionable" ? " if he's ruled out" : "") + "." });
          }
          if (c.status === "Questionable" && ok) return;  // covered: no need to watch the inactives
        }
        if (!c) alerts.push({ level: "bad", text: "Empty " + lbl + " slot in your Sleeper lineup." });
        else if (!c.available) alerts.push({ level: "bad", text: c.name + " is starting at " + lbl + " but is " + (c.why !== "BYE" ? c.why : "on a bye") + "." });
        else if (c.status === "Doubtful") alerts.push({ level: "bad", text: c.name + " is Doubtful and in your lineup." });
        else if (c.status === "Questionable") {
          const opts = b ? [] : subOptions(s, c, bench.filter(p => !curSet.has(p.id)));
          alerts.push({ level: "warn", text: c.name + " is Questionable (" + (c.day || "?") + " game). Check the inactives before kickoff" +
            (opts.length ? ", or set an auto-sub: " + opts[0].name + " (" + opts[0].day + ", " + f1(opts[0].sleeper) + ") plays earlier" : "") + "." });
        }
        else if (c.raw_sleeper === 0 && c.pos !== "DEF") alerts.push({ level: "warn", text: c.name + " is starting with a 0.0 Sleeper projection." });
      });
      const ins = rec.filter(x => x && !curSet.has(x)).map(P);
      const outs = cur.filter(x => x && x !== "0" && !recSet.has(x)).map(P);
      if (ins.length || outs.length) {
        // a benched starter with an auto-sub was worth his sub's points, not nothing
        const gain = ins.reduce((a, p) => a + p.adj, 0) -
          outs.filter(p => p.available || p.id in subs).reduce((a, p) => a + (p.id in subs ? slotPts(p.id, "adj", curSet) : p.adj), 0);
        alerts.push({ level: "change", text: "Lineup change: start " + (ins.map(p => p.name + " (" + f1(p.adj) + ")").join(", ") || "-") +
          "; sit " + (outs.map(p => p.name + " (" + (p.available ? f1(p.adj) : p.why) + ")").join(", ") || "-") +
          " (about " + (gain >= 0 ? "+" : "") + f1(gain) + " pts)." });
      }
      const recSleeperSet = new Set(recSleeper);
      const aOnly = rec.filter(x => x && !recSleeperSet.has(x));
      const sOnly = recSleeper.filter(x => x && !recSet.has(x));
      if (aOnly.length || sOnly.length) {
        const d = (x) => P(x).name + " (" + f1(P(x).sleeper) + ", " + (P(x).matchup || "no data") + ")";
        alerts.push({ level: "call", text: "Matchup call: Sleeper's projections alone would start " + sOnly.map(d).join(", ") +
          "; the matchup data prefers " + aOnly.map(d).join(", ") + ". Close one, your call." });
      }
      // smash spots on the bench that came close: worth a look even with a lower number
      for (const p of bench) {
        if (!p.easy || !p.available || p.locked) continue;
        const spots = slots.map((s, i) => [i, s]).filter(([i, s]) => rec[i] && !P(rec[i]).locked &&
          (p.fpos || [p.pos]).some(x => (SLOT_ELIG[s] || []).includes(x)));
        if (!spots.length) continue;
        let [i] = spots[0];
        for (const [j] of spots) if (P(rec[j]).adj < P(rec[i]).adj) i = j;
        const q = P(rec[i]);
        if (q.adj - p.adj <= smashGap) {
          alerts.push({ level: "call", text: "W Feast: " + p.name + " (" + f1(p.adj) + ") faces " + p.opp + ", the " + p.matchup +
            ". Worth a look over " + q.name + " (" + f1(q.adj) + ") at " + (SLOT_LABEL[slots[i]] || slots[i]) + "." });
        }
      }
      // Out (or IR) right now, but Sleeper still projects him over a starter: he may be cleared by kickoff
      for (const p of bench.concat(stash.filter(q => q.reserve)).sort((a, b) => (b.adj - a.adj) || byName(a, b))) {
        if (!RETURN_STATUSES.has(p.status) || p.locked || !p.date || p.adj < returnMin) continue;
        const spots = slots.map((s, i) => [i, s]).filter(([i, s]) => rec[i] && !P(rec[i]).locked &&
          (p.fpos || [p.pos]).some(x => (SLOT_ELIG[s] || []).includes(x)));
        if (!spots.length) continue;
        let [i] = spots[0];
        for (const [j] of spots) if (P(rec[j]).adj < P(rec[i]).adj) i = j;
        const q = P(rec[i]);
        if (p.adj > q.adj) {
          alerts.push({ level: "return", text: p.name + " is " + p.status + " right now, but Sleeper still projects him for " + f1(p.adj) +
            ", more than " + q.name + " (" + f1(q.adj) + ") at " + (SLOT_LABEL[slots[i]] || slots[i]) + ". Check his status before his " +
            (p.day || "?") + " game; if he's cleared, start him" + (p.reserve ? " (he's in your IR slot, so activate him first)" : "") + "." });
        }
      }
      // Defense check: the defense in the lineup is one of the worst this season, or faces one of the best offenses
      let defRanksL = null;
      slots.forEach((s, i) => {
        const p = s === "DEF" ? P(rec[i]) : null;
        if (!p || p.locked || !p.available) return;
        defRanksL = defRanksL || defRanks(logs, ss);
        const why = defSwapReason(p, defRanksL, defN);
        if (why) alerts.push({ level: "warn", text: "Defense check: " + p.name + " " + why + ". Consider swapping your defense this week." });
      });
      // Waivers: a starter (or defense) projected under faMin. The recommendation already took the best bench option,
      // so nothing on the roster beats him; point to free agency (no specific pickups)
      const weak = [];
      slots.forEach((s, i) => {
        const p = rec[i] ? P(rec[i]) : null;
        if (p && !p.locked && p.adj < faMin) weak.push(p.name + " (" + f1(p.adj) + ") at " + (SLOT_LABEL[s] || s));
      });
      if (weak.length) {
        const list = weak.length > 1 ? weak.slice(0, -1).join(", ") + " and " + weak[weak.length - 1] : weak[0];
        alerts.push({ level: "wire", text: list + " " + (weak.length === 1 ? "projects" : "project") + " under " + String(faMin) +
          ", and nothing on your bench does better. Check free agency for a better option." });
      }
      // Kyle Pitts alert (BP-45, a joke): any roster with Kyle Pitts gets one. It counts in the red bubble like a swap
      // (benched, playable and projected over the TE in the current lineup); otherwise it's "quiet" (shown, no bubble)
      const kp = pool.get(PITTS_ID);
      const teI = slots.indexOf("TE");
      if (kpOn && kp && teI >= 0) {
        const te = P(cur[teI]);
        const diff = kp.adj - (te ? te.adj : 0.0);
        const lead = "We see you have Kyle Pitts Sr. on your team. We never recommend playing him in any situation whatsoever, ";
        let text;
        if (curSet.has(PITTS_ID) && kp.locked) {  // his game has started (or is over): too late to sit him
          text = "We see you played Kyle Pitts Sr. Good luck with that.";
        } else if (curSet.has(PITTS_ID)) {
          text = lead + "and yet there he is in your lineup, projected for " + f1(kp.adj) + ". Bold move.";
        } else if (diff > 0) {
          text = lead + "but he is projected to score " + f1(diff) + " more than your current tight end" +
            (te ? " (" + te.name + ", " + f1(te.adj) + ")" : " (your TE slot is empty)") + ".";
        } else {
          text = lead + "and for once the numbers agree: he is projected to score " + f1(-diff) + " less than your current tight end (" +
            te.name + ", " + f1(te.adj) + ").";
        }
        const quiet = curSet.has(PITTS_ID) || diff <= 0 || kp.locked || !kp.available || !!kp.reserve || !!kp.taxi || !!(te && te.locked);
        alerts.push({ level: "pitts", text, quiet });
      }
      for (const x of rec) {
        const p = P(x);
        if (p && p.locked) continue;
        if (p && p.rank && p.rank <= 3 && p.pos !== "DEF") {
          const tp = p.hold ? tough[p.id] : null;
          alerts.push({ level: "info", text: p.name + " faces " + p.opp + " (" + p.matchup + ")." + (tp ? " He handles tough defenses better than most, so the matchup counts against him less." : "") });
        }
        if (p) {
          const qb = p.notes.find(n => n.startsWith("His QB"));
          if (qb) alerts.push({ level: "warn", text: p.name + ": " + qb });
        }
      }
      const early = rec.filter(x => x && !P(x).locked && ["Thu", "Fri", "Wed"].includes(P(x).day)).map(P);
      const done = cur.filter(x => x && x !== "0" && P(x).locked).map(P);
      if (done.length) alerts.push({ level: "info", text: "Already played (locked): " + done.map(p => p.name + " " + f1(p.actual || 0) + (p.game_state === "live" ? " live" : "")).join(", ") });
      if (early.length) alerts.push({ level: "info", text: "Plays before Sunday (lock early): " + early.map(p => p.name + " (" + p.day + ")").join(", ") });
      for (const [a, b] of Object.entries(subs)) {
        if (recSet.has(b) && !P(b).locked) alerts.push({ level: "info", text: "The recommendation starts " + P(b).name + ", your auto-sub for " + P(a).name + ". Pick a new auto-sub after the swap." });
      }
      const irSlots = parseInt((lg.settings || {}).reserve_slots || 0, 10) || 0;
      if (irSlots && reserve.size < irSlots) {
        const canIr = bench.filter(p => ["IR", "Out", "PUP", "Doubtful", "Sus"].includes(p.status));
        if (canIr.length) alerts.push({ level: "info", text: "Open IR spot (" + reserve.size + "/" + irSlots + " used). Eligible: " + canIr.map(p => p.name + " (" + p.status + ")").join(", ") + "." });
      }
      if (added.length || dropped.length) {
        alerts.push({ level: "info", text: "Roster changes since last refresh: " +
          (added.length ? "added " + added.map(p => playerName(p, players[p])).join(", ") : "") +
          (dropped.length ? "; dropped " + dropped.map(p => playerName(p, players[p])).join(", ") : "") });
      }

      // ---- fantasy opponent ----
      let oppInfo = null;
      if (mineMu && mineMu.matchup_id != null) {
        const o = mu.find(m => m.matchup_id === mineMu.matchup_id && m.roster_id !== mine.roster_id);
        if (o) {
          const oro = rosterIds[o.roster_id] || {};
          const ou = users[oro.owner_id] || {};
          let oProj = 0, oLive = 0, oStarted = false;
          // opp_player() in benchpress.py: [projected final, real points so far, game started, sub_state fields]
          const oppPlayer = (pid) => {
            const opl = players[pid] || {};
            const oteam = isAlpha(pid) ? pid : opl.team;
            const og = oteam ? sched.game(week, oteam) : null;
            const gs = gameState(og, today);
            const pj = score((proj[pid] || {}).stats, ss);
            const locked = gs === "live" || gs === "final";
            const st = injuryOf(pid, gs);
            const fields = { locked, game_state: gs, status: st, available: !!og && !OUT_STATUSES.has(st),
              played: locked && playedWeek(liveStats[pid], pid) };
            if (locked) {
              const a = score(liveStats[pid] || {}, ss);
              return [a + pj * gameLeft(og, gs, clock), a, true, fields];
            }
            return [pj, 0, false, fields];
          };
          // their auto-subs count once it's clear the starter isn't playing (same rule as for you)
          const oStarters = (o.starters || []).filter(x => x && x !== "0");
          const oSubs = {};
          for (const [a, b] of Object.entries(autoSubs(o, oro))) if (oStarters.includes(a) && !oStarters.includes(b)) oSubs[a] = b;
          const oSubsIn = [];
          for (const pid of oStarters) {
            let [pj, nowPts, began, fields] = oppPlayer(pid);
            if (oSubs[pid] && subState(fields) === "in") {
              const [spj, snow, sbegan, sfields] = oppPlayer(oSubs[pid]);
              [pj, nowPts] = subCanScore(sfields) ? [spj, snow] : [0, 0];
              began = began || sbegan;
              oSubsIn.push(playerName(oSubs[pid], players[oSubs[pid]]) + " for " + playerName(pid, players[pid]));
            }
            oProj += pj;
            oLive += nowPts;
            oStarted = oStarted || began;
          }
          const ost = oro.settings || {};
          oppInfo = {
            team: (ou.metadata || {}).team_name || ou.display_name || "Opponent",
            owner: ou.display_name || "",
            proj: r1(oProj),
            live: r1(oLive), started: oStarted,
            subs_in: oSubsIn,
            record: recStr({ wins: ost.wins, losses: ost.losses }, med[oro.roster_id]),
          };
        }
      }
      const st = mine.settings || {};
      const meU = users[userId] || {};
      const sum = (xs) => xs.reduce((a, b) => a + b, 0);
      outLeagues.push({
        id: lid, name: lg.name, short, format: leagueFormat(lg),
        team_name: (meU.metadata || {}).team_name || meU.display_name || "",
        record: recStr(st, med[mine.roster_id]),
        pf: r1(num(st.fpts) + num(st.fpts_decimal) / 100),
        // a past week can't be changed any more, so only its notes are kept
        lineup, bench, stash, alerts: week < currentWeek ? alerts.filter(a => a.level === "info" || a.level === "pitts") : alerts, opponent: oppInfo,
        // an auto-sub counts for its starter wherever that starter is still in the lineup
        proj_rec: r1(sum(rec.filter(Boolean).map(x => slotPts(x, "adj", recSet)))),
        proj_rec_sleeper: r1(sum(rec.filter(Boolean).map(x => slotPts(x, "sleeper", recSet)))),
        proj_cur: r1(sum(cur.filter(x => x && x !== "0").map(x => slotPts(x, "sleeper", curSet)))),
        any_locked: cur.some(x => x && x !== "0" && P(x).locked),
        live_pts: r1(sum(cur.filter(x => x && x !== "0").map(slotLive))),
        scoring: Object.fromEntries(["rec", "pass_td", "bonus_rec_te", "pass_int", "fum_lost"].map(k => [k, ss[k] === undefined ? null : ss[k]])),
        ss: Object.fromEntries(Object.entries(ss).filter(([, v]) => v)),  // full scoring, for the player pop-up's stat lines
        // the league allows auto-subs, but Sleeper's API doesn't say who anyone picked
        auto_subs: num((lg.settings || {}).max_subs) > 0,
      });
    }

    try { if (opts.storage && !otherWeek) opts.storage.setItem(snapKey, JSON.stringify(newSnap)); } catch (e) { /* private mode */ }

    return {
      generated: easternStamp(now),
      owner: me.display_name || uname, is_me: !other,
      sample: false,
      user_sheets: "data/sheets/" + tag + "/",
      season, week, byes: byesNow, matchup_weight: W, fa_min: faMin, kp: kpOn,
      // for the week buttons: the week being played now, every week on the schedule, and
      // whether Sleeper had projections for the picked week (the build only copies the current one)
      current_week: currentWeek, weeks: sched.weeks(), week_over: sched.weekComplete(week), no_proj: !projList.length,
      stats_weeks: stat.stats_weeks || [], leagues: outLeagues,
      username: tag, live: true, built_at: now.getTime() / 1000,
    };
  }

  const api = { build, score, fillLineup, gameState, leagueFormat, matchupText, Schedule, easternStamp };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.BenchPress = api;
})(typeof window !== "undefined" ? window : this);
