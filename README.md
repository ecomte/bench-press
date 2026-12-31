# Bench Press

[![Release](https://img.shields.io/badge/release-v2.4.0-green)](https://github.com/ecomte/bench-press/releases)

**Open Bench Press: [ecomte.github.io/bench-press](https://ecomte.github.io/bench-press/)**. Search your Sleeper username to see your lineups.

> Let's eat a W.

Fantasy football lineup suggestions for Sleeper leagues. Bench Press pulls your rosters from the Sleeper API, re-scores Sleeper's projections with each league's rules, adjusts them for the opposing defense, and recommends a starting lineup for every team you own. It flags byes, injuries, empty slots and close calls, then renders a tabbed, Sleeper-style lineup page.

This repository is the GitHub version of Bench Press. It began as a set of scripts run by hand on a Mac, with the pages shared by hand afterward. Here the same code is built and published automatically to a free GitHub Pages site, so anyone on the list can open their link and see a current lineup without the owner running anything.

## Releases

| Version | What it added |
|---|---|
| 0.1.0 (beta) | Scheduled GitHub Actions builds that deploy one lineup page per person to GitHub Pages (BP-1). |
| 1.0.0 | Live Refresh button, live scoreboard and win-probability bar, the landing-page username search and `live/?u=<name>` pages for anyone (BP-3). |
| 1.0.1 | Refreshed lineups survive a page reload; version and copyright in the footer (BP-5). |
| 1.1.0 | IDP support, phone alerts for new users, and a changelog link in the footer (BP-7). |
| 1.2.0 | Sleeper auto-subs (BP-9), case-insensitive usernames for live links and alerts (BP-9), and smash-spot and tough-defense matchup weighting (BP-10). |
| 1.3.0 | Smash spots renamed W Feast with a green note, and tough-defense notes in darker orange (BP-12). |
| 1.4.0 | Week buttons, green/red final scores and bye-only gray rows (BP-15), a 5-season tough-defense check and a notice that Sleeper doesn't share auto-subs (BP-14), and generated output and stats history moved under data/ (BP-16). |
| 1.4.1 | Patch for favicon addition (BP-18). |
| 1.4.2 | Patch for favicon in landing page and slight wording fix (BP-19). |
| 1.5.0 | Return watch alert for Out players still projected over a starter (BP-20), and auto-sub notes reworded now that Sleeper is known to swap the sub in after the starter's game. |
| 1.6.0 | Defense check warning when your starting defense is one of the 8 worst this season or faces one of the 8 toughest offenses for defenses (BP-22). |
| 1.7.0 | League buttons show your record under the league name and a green/red win-chance bar along the bottom that follows the lineup toggle (BP-24). |
| 1.7.1 | Patch so losing looks losing: league button meters sit inside the button and fill red to your chance of losing when you're the underdog, and the scoreboard bar shows only your red share under 50% like Sleeper (BP-26). |
| 1.7.2 | Red dots on the Fix and Swap alert lines inside a league, matching the red bubble on the league button, so you can see which alerts need a change in Sleeper (BP-28). |
| 1.8.0 | Waivers alert: when a starter or defense in the recommended lineup projects under 5 with nothing better on the bench, check free agency; it counts toward the league button's red bubble (BP-30). |
| 2.0.0 | Week recaps: a pop-up for every finished week with your efficiency, the best possible lineup, how Bench Press's lineup would have done (week and season), Told Ya and Missed call notes, player results vs projections and defenses, and an efficiency chart with hot and cold runs. Also teammate injury notes, an overnight Tuesday build, and a smaller matchup adjustment after calibration (BP-32). |
| 2.1.0 | Season lineup efficiency under the league buttons and under each team name, efficiency colors that compare you with the league average (red under 68%), green/red win and loss weeks on the recap chart, a single Projection per player in the recap, Admin Stats for every tracked team, and a subscriber note on pages without recaps (BP-34). |
| 2.1.1 | Patch: the owner's Admin Stats in the week recap are collapsed by default; tap the heading to open them (BP-36). |
| 2.2.0 | Efficiency colors scale with each league's average, so shallow-bench leagues need a higher efficiency for green (green within 2.5 points of the average, red more than 7.5 under); leagues averaging 75% or less keep the old colors. The season line under the league buttons now says "N total matchups" (BP-37). |
| 2.2.1 | Patch: an efficiency under the league average is never green; green starts at the average, orange covers up to 7.5 points under it, and red stays more than 7.5 under or below 68% (BP-39). |
| 2.3.0 | Player pop-up: tap any player for the call, a points-vs-projection chart with team wins and losses, top 5 weeks and missed games, a vs-projection read (Outperformer, Steady, Boom or bust...), a TD dependent warning, a Stats table by position, matchup splits, notes and past seasons. It works on every page, including live pages. Also position ranks and 🔥 by every name, alerts split into Needs Attention and Notes, and the Sleeper proj only view removed (BP-41). |
| 2.3.1 | Patch: a gold star outline marks a player's #1 week at his position on the Points by Week chart, the chart legend says Won and Lost, the Stats table reads Rec Yds and Rec TD with centered columns, and player initials only show when the photo doesn't load (BP-43). |
| 2.3.2 | Patch: a dark orange **Kyle Pitts Alert!** whenever Kyle Pitts is on your roster (it counts toward the red bubble only when he's benched and projected over your tight end), and a **Heads Up** note above the starters about Sleeper's API being slow to update (BP-45). |
| 2.3.4 | Patch: more Kyle Pitts (now correctly Kyle Pitts Sr.). The alert stays after his game and on past weeks ("We see you played Kyle Pitts Sr.... Good luck with that."), the week recap gets a "Kyle Pitts, Really?!" note when a bench TE outscored him, his player pop-up always has a "He's Kyle Pitts Sr." note, and the recap's bench lines are labeled "Bench:" (BP-47). |
| 2.3.5 | Patch: "We see you played Kyle Pitts Sr. Good luck with that." once his game starts, a "You lucked out" recap note when nobody on your bench who could have played his slot outscored him (the Really?! note now checks whoever could fill his TE, FLEX or Superflex slot), and a `kyle_pitts_alert` setting that turns the whole joke on or off (BP-49). |
| 2.4.0 | All-leagues weekly review: one "Week N Review" button (it follows the week you're viewing) opens every league's recap, with week arrows and a toggle per league; a new **Transactions** tab shows trades, your pickups (points while on your roster) and players you dropped (points since). Also the season review, for now only for testers (`season_review_users`, `season_review_all` off): final standings with crowns, next-year 1st-round picks, Season Awards, Efficiency and winning streaks, Trades & Waivers notes (Debord Award, Waiver hawk, Draft King, Let go), Luck, Draft Review, Roster Building, Boom or bust, Tips and Next Season, with foldable sections (BP-42). |

Release notes for each version are on the [Releases page](https://github.com/ecomte/bench-press/releases). The original design and trade-offs are in [docs/static-site-plan.md](docs/static-site-plan.md).

## How it's set up

```
Sleeper API ──► GitHub Actions (scheduled) ──► benchpress.py for each user ──► GitHub Pages
                                                                               └─ /<username>/
```

- **Hosting:** GitHub Pages, deployed from GitHub Actions. Each person gets `https://ecomte.github.io/bench-press/<username>/`, and each page keeps one tab per league.
- **Refresh button:** each hosted page has a **Refresh** button that rebuilds the lineup on the phone from live Sleeper data (`web/benchpress.js`). The scheduled build publishes the slow-changing data it needs (player list, defense-vs-position ranks, game logs) to `data/` on the site, so a tap only fetches this week's rosters, projections and live points. If a browser can't reach Sleeper's app endpoints, it uses the build's copies in `data/`.
- **Week buttons:** under Refresh, buttons switch the page between weeks 1–18. They show the picked week with two on each side, and ‹ › slide to earlier or later weeks; the current week has an orange outline. Refresh stays on the picked week, while reloading the page goes back to the current week (only the current week is saved for reloads). A past week shows the roster and lineup you actually had that week with final points (once a week is over, the winner's score is green and the loser's red), and keeps only its notes, since nothing can change. A future week shows Sleeper's early projections and that week's opponent, with today's injuries. The build only copies the current week's projections, so if a browser can't reach Sleeper directly, other weeks show 0 projected points and the page says so. Locally, `python3 benchpress.py -w N` does the same for one week. Only players with no game in the week on screen (bye or no team) are grayed out; Out, IR and Doubtful players keep normal rows with their red tag.
- **Landing page:** a Sleeper username search. A name with a built page links straight to it; any other name gets a link to `live/?u=<username>`, which builds that person's page on the spot.
- **New-user alerts:** the first time a device opens a live page from the search for a name with no saved page, the landing page quietly sends a phone notification through the free [ntfy](https://ntfy.sh) app (topic `ntfy_topic` in `config/config.json`; leave it empty to turn this off). The visitor sees no difference. Usernames ignore letter case (Natibuck and natibuck share one live link and one alert), and before pinging, the page checks ntfy's recent messages (kept about 12 hours) so looking a new user up on another device doesn't send a second alert. Anyone who knows the topic can post to it, so change it if it ever gets spammed.
- **Schedule (US Eastern):** hourly from 7 AM to midnight with one overnight build at 4 AM, and every 15 minutes during games: Sunday from noon to midnight, plus Monday and Thursday nights. A build can also be started by hand from the Actions tab.
- **Secrets:** none. Sleeper's API is public and read-only, and everything in this repo is already public on Sleeper.
- **Users:** the people built on each run are listed in `batch_users` in `config/config.json`. Adding a friend is a one-line change.
- **Parity check:** every build replays its Sleeper responses through the JavaScript and compares lineups, totals and alerts with the Python. It's non-blocking, so a mismatch shows as a warning on the run without stopping the pages from updating.
- **Workflow:** `.github/workflows/build.yml`. Builds run on any branch so a feature branch can be checked from the Actions tab; only `main` deploys.
- **Branches:** `main` is what's deployed. Work happens on `feature/BP-<n>-...` branches and merges through `develop`.

## Run it locally

Python 3 with the standard library only. No installs needed.

```
python3 benchpress.py --open            # my leagues, next week with games left
python3 benchpress.py -w 8              # look ahead to week 8
python3 benchpress.py -u SomeFriend     # someone else's Sleeper username
python3 batchbenchpress.py              # everyone in batch_users
python3 batchbenchpress.py --no-open    # same, without opening browser tabs
python3 batchbenchpress.py --no-open --site site   # build the hosted site into site/ (what Actions runs)
python3 test-website.py                 # build the site into data/test-website/ and serve it at http://localhost:8000
```

To check the hosted site before pushing, run `python3 test-website.py`. It runs the same build as Actions into `data/test-website/` (git ignores it), then serves it at http://localhost:8000 until you press Ctrl+C. Extra arguments go to `batchbenchpress.py`, so `python3 test-website.py -w 8` builds week 8.

The first run takes about 20 seconds, because it downloads Sleeper's 5 MB player list, which is then cached for a day. Output goes under `data/`, which git ignores (except `data/history/`):

| Path | What it is |
|---|---|
| `data/lineups/lineups-<username>.html` | The tabbed lineup page, which opens offline. Toggle between **Recommended** and **Current in Sleeper** (the **Sleeper proj only** view was dropped in BP-41, since Bench Press follows Sleeper's projections closely). |
| `data/reports/<season>_weekNN.md` | The same information as text, including alerts, lineup tables, injury context, and the toughest and easiest defenses by position. |
| `data/sheets/*.csv` | Position sheets (QB, RB, WR, TE, K, DEF, and IDP for every DL, LB and DB) and `DEF_vs_POS.csv`, shared by everyone who was run. IDP points in the sheets use a typical IDP scoring (`IDP_SCORING` in `analysis.py`); lineups always use each league's own. |
| `data/sheets/<username>/` | That person's `lineups.csv` and `game_log.csv`. |
| `data/cache/`, `data/*.json` | API cache and roster snapshots. Safe to delete; they rebuild themselves. |

`docs/ANALYZE-PROMPT.md` is a prompt for getting a second opinion from Claude on the weekly report.

## How the recommendation works

1. **Projection.** Sleeper's weekly projection, re-scored with each league's scoring (half or full PPR, 6-point passing TDs, TE premium).
2. **Matchup adjustment.** Each defense's points allowed to the position, compared with the league average and shrunk toward average for small samples. The projection moves 10% of the way toward that, set by `matchup_weight` in `config/config.json`. It was 50% until BP-32: `tools/calibrate.py` showed over weeks 2-12 of 2026 (1,852 player-games) that Sleeper already prices in the matchup, so a bigger move made projections less accurate (average miss 5.27 vs Sleeper's 5.20), and 10% keeps the matchup as a tiebreaker at no cost (5.20).
   - **W Feast (smash spots).** Projections tend to undersell a player facing one of the very easiest defenses for his position, so QBs, RBs, WRs and TEs facing the 3 easiest (`easy_matchup_ranks`) get an extra boost on top: up to `easy_matchup_boost` against the easiest (0.3 until BP-32, now 0: off, since W Feast players scored about 3 points under the boosted projection over weeks 2-12, while Sleeper alone was only 0.5 high), two thirds of that against the 2nd-easiest and one third against the 3rd, scaled down early in the season when the defense has played only a few games. A lower-projected player in a smash spot can now win a slot over a higher-projected one, and a smash-spot player left on the bench within 3 points (`smash_alert_gap`) of a starter he could replace gets a **Your call** alert. On the page these are labeled **W Feast** and the player note shows in green.
   - **Players who handle tough defenses.** For each skill player, his points against the toughest third of defenses are compared with his points against everyone else, using this season plus the last five (`history_seasons`), with each older season counting less (`history_decay`). Most players drop off against tough defenses; one who drops off less than is typical for his position, or not at all, gets part of a tough-matchup penalty waived (all of it with enough games and no drop-off). His player note (in darker orange on the page) and the tough-matchup alert say so. Past seasons are read from `data/history/stats/` in the repo, so this is worked out once in the build (about a second) and the page only gets the result per player.
3. **Availability.** Players on BYE or listed Out, IR, PUP or suspended are excluded. Doubtful players count at 25%, and Questionable players count in full but get flagged.
4. **Filling slots.** Fixed positions are filled first, then FLEX, then Superflex, each with the best available player. IDP slots (DL, LB, DB and IDP flex) are filled the same way; a defender Sleeper lists at two spots (DL and LB) can fill either. A defender with no Sleeper projection uses his season average in that league's scoring, and his matchup is how many IDP points the offense he faces gives up to his position. IR and taxi slots are left alone.
5. **Locked games.** Once a player's game kicks off, he stays where he is, and the page shows his real points (LIVE or FINAL).
6. **Auto-subs.** Sleeper's public API shows whether a league allows auto-subs (`max_subs` in the league settings) but not which player anyone picked, and its matchup points leave the sub's score out until the swap happens. After the starter's game, Sleeper swaps the sub into the matchup's `starters` and `starters_points`, and `points` includes him (checked with `tools/autosub_probe.py`: on 2026-10-19 before Monday night DJ Moore was still listed with 0.0; on 2026-10-20 Keon Coleman was in his slot and the total matched the app). Bench Press reads matchup starters for the opponent, so it picks the sub up once he's swapped in. So in those leagues the page shows a note under the starters that auto-subs show up late and the Sleeper app's score can be higher until the swap. The auto-sub display and scoring code (`auto_subs()` in `analysis.py`, same in `web/benchpress.js`) is in place and kicks in if Sleeper ever adds the picks to the API; `AUTO_SUB_KEYS` is where to point it.

Alerts on the page are **Fix** (empty slot or an unavailable starter), **Swap** (the recommended changes), **Watch** (Questionable starters, a Defense check, with an earlier-game bench player to use as an auto-sub when there is one, or a starter whose QB is out), **Return watch** (a bench or IR player who is Out right now but whose Sleeper projection still beats a starter he could replace, so he may be cleared by kickoff; see below), **Waivers** (starters projected under 5 with nothing better on the bench; see below), **Kyle Pitts Alert!** (see below), **Your call** (Sleeper's projections and the matchup data disagree, or a benched smash-spot player came close) and **Note** (tough matchups, early games, open IR spots, roster changes, auto-subs you've set). An auto-sub that is out, didn't play, or plays after its starter is a **Fix**; a Questionable starter with a working auto-sub moves from Watch to a Note.

The alerts sit in two collapsible lists under the scoreboard (since 2.3.0). **Needs Attention · N** holds every alert except the blue Notes, shows how many are to fix (the red-dot ones) and starts open; **Notes · N** holds the blue info notes and starts closed. The page remembers whether you left each one open or closed.

**Alert bubbles.** The red bubble on a league button counts that league's **Fix**, **Swap** and **Waivers** alerts (plus a **Kyle Pitts Alert!** when he's benched and projected over your tight end), the ones that need a change in Sleeper. Inside the league, each of those lines also gets a small red dot on its upper-left corner, so they stand out from Watch, Return watch, Your call and Note lines, which never add to the bubble (BP-28). Both use the same check in the page code (`bubbles()` in `config/lineups_template.html`).

**Return watch.** Sleeper zeroes the projection of a player it expects to sit, but keeps projecting one who is listed Out (or IR or PUP) early in the week and may still be cleared, like a star coming back from a short injury. When such a player on your bench or in your IR slot projects at least 5 points (`return_watch_min`) and more than the weakest starter he could replace, the page adds a teal **Return watch** alert naming that starter and the player's game day. The player still isn't in the recommended lineup while he's Out; if he's cleared, swap him in. Once his game starts the alert goes away.

**Defense check.** Bench Press ranks every team defense by its fantasy points per game this season in each league's scoring. When the defense in your recommended lineup is one of the 8 worst (`def_swap_ranks`), or faces one of the 8 offenses that give up the fewest points to defenses (the red matchup tag), the page adds a **Watch** alert that starts with "Defense check:" and says to consider swapping your defense, for example by picking one up off waivers. It's a warning only: it doesn't pick a replacement and doesn't add to the league button's bubble. Once your defense's game starts the alert goes away.

**Waivers.** When a player (or defense) in your recommended lineup projects under 5 points (`fa_check_min`, the adjusted number on the page) and his game hasn't started, the page adds one pink **Waivers** alert per league listing those starters and saying to check free agency for a better option. The recommended lineup already uses the best player on your bench for every slot, so a starter that low means nothing on your roster does better. It doesn't suggest specific pickups, but it does add to the league button's red bubble and gets the red dot, since it calls for a move in Sleeper (BP-30).

**Kyle Pitts Alert!** A joke alert (BP-45). Any league where your roster has Kyle Pitts (Sleeper id `7553`, `analysis.PITTS_ID`) gets a very dark orange (nearly red) **Kyle Pitts Alert!** line under Swap: "We see you have Kyle Pitts Sr. on your team. We never recommend playing him in any situation whatsoever, but he is projected to score X more than your current tight end." X is his adjusted projection minus that of the TE in your current Sleeper lineup. It counts toward the league button's red bubble (with the red dot) like a swap only when he's benched, playable and projected higher; otherwise it still shows but is "quiet" (no bubble). Once his game has started with him in your lineup it reads "We see you played Kyle Pitts Sr. Good luck with that." (BP-47). If he's in your lineup before kickoff it reads "...and yet there he is in your lineup, projected for X. Bold move."; if he projects lower it says the numbers agree for once. The recommendation itself doesn't change. Set `kyle_pitts_alert` to `false` in `config/config.json` to turn off the whole joke. Since BP-47 the alert stays no matter what: after his game, once he's swapped in, and when you look back at past weeks with the week buttons.

**Heads up note.** Above the starters, every league shows a plain-text **Heads Up** note (bold orange label, legend-style text): the Sleeper API itself can be slow to update, so if your current lineup looks out of date, swap a player in/out in Sleeper and press the Refresh button in Bench Press (BP-45).

**Teammate notes.** Before kickoff, players get a note when an offensive teammate is hurt (Out, IR, Doubtful, PUP or suspended, from Sleeper's depth chart): an RB whose fellow RB is out gets a green "More carries" note, a WR or TE whose team's top WR or TE is out gets a green "More targets" note, and a QB missing his top WR or TE gets a red "Fewer weapons" note. The older "His QB ... is Out" note for backs and receivers is now red too. They're notes only and don't change projections or alerts (BP-32). For how a finished week turned out, see [Week recaps](#week-recaps).

**League buttons.** Each league button shows your record under the league name, in parentheses and a smaller font (ties included when there are any, e.g. `(5-2)` or `(4-3-1)`), and a small win-chance meter just above its bottom edge (inset so the rounded ends never hide it). The meter is the same estimate as the scoreboard's bar for that league and follows the Recommended / Current toggle. When you're favored it fills green to your win chance; when you're the underdog it flips and fills red to your chance of losing, so a 30% win chance shows 70% red. Once the week is final the meter is all green for a win or all red for a loss.

**Scoreboard bar.** Like Sleeper's: at 50% or better it shows your green share then the opponent's red share; under 50% only your red share shows on an empty track, with the opponent's % in gray. Each colored piece keeps a small minimum width, so even a 1% chance shows as a red dot (BP-26). A league with no matchup that week gets no bar. The red alert bubble on the button works as before.

## Week recaps

New in 2.0.0 (BP-32). Once a week is over, each league gets a recap of how your lineup did: how many points you left on the bench, how the lineup Bench Press recommended would have done, which players beat or missed their projections and against what defense, and who is heating up or cooling off.

### When recaps show up

- A recap is built once **every game of the NFL week is final**, by Sleeper's schedule (after Monday night, usually by 1 to 1:30 AM ET Tuesday). The workflow has an extra build at **1:30 AM EST Tuesday** (`30 6 * * 2` in `build.yml`) so recaps land overnight instead of waiting for the 4 AM build.
- Each recap is saved to `data/recaps/<user>/<season>_wNN.json`. A finished week is built once and kept. Only the latest finished week is rebuilt on each run, so Sleeper's stat corrections (Tuesday to Thursday) still reach it. `VERSION` at the top of `python-subscripts/recap.py` rebuilds every saved recap when bumped, after a change to what goes in them.
- Recaps open from the **Week N Review** button at the top of the page (BP-42; see below). The per-league **Previous Week Recap** and **Week N Recap** buttons were removed in BP-42: every league's recap, for any finished week, is reached from inside the review.
- **Season efficiency** (BP-34): right under the league buttons, the page shows your season efficiency across all your leagues (the average of every finished matchup, shown as "N total matchups"), and under your team name in each league, that team's season efficiency next to the league average. Both come from the saved recaps, so they show up once the first week is over.
- **Colors** (BP-34, scaled to the league in BP-37 and BP-39): where there's a league average to compare against (your efficiency, the Bench Press lineup, the season lines and the league efficiency table), green is at or above that average, and the red cutoff follows it, because small benches make high efficiency easy. Red is more than 7.5 points under the average (and always under 68%), and orange is anything else under the average. So a deep league averaging 75% or less keeps red under 68%, while a 6-bench redraft league averaging 87.5% gets green at 87.5%+, orange 80-87.4% and red under 80%. Where there's no average (the Admin Stats and the league average itself), it's green at 75% or more, orange from 68% to 74.9% and red under 68%.
- Recaps come from the Python build only. The Refresh button doesn't rebuild them, and the page keeps them apart from the live lineup data, so a refresh doesn't wipe them. `live/?u=<name>` pages (anyone searched who isn't in `batch_users`) have no recaps, so they show no recap buttons and no season efficiency. Once a name is added to `batch_users`, the next build makes recaps for every finished week of the season, so the buttons and efficiency show up right away. Pages without recaps show a **Like what you see?** note at the bottom, under **Eating W's?**, saying subscribers get the recap and analytics features and to email E to be added.

### Weekly review (all leagues)

New in BP-42. One pop-up for every finished week, built in the page from the saved recaps (plus `txs`, below, for the Trades tab). It opens on **All leagues**, a review across every league on your page, and switches to any one league's full recap from inside it.

- **Where:** a **Week N Review** button at the top of the page, above the league buttons, with "All N leagues", the week's record and your average efficiency. It always opens the latest finished week, and only shows on pages with recaps.
- **Inside the review:** week arrows (‹ Week N ›) to step through every finished week, then toggles: **All leagues** (orange when selected) and one per league with that week's W/L. A league toggle shows that league's recap (Summary / Players / Trends, described below). Moving to a week where the league has no recap goes back to All leagues.
- **Transactions tab** (All Leagues and each league; tab position is kept when switching): that week's trades made, waivers claimed, free-agent adds and FAAB spent, your pickups that week (waiver with the bid, or free agent, who you dropped for him, his points while on your roster with how many came as a starter, and a red note when you dropped him later; points stop at that drop), players you dropped that week (and, in the season review, the 12 who did best after you let them go: half-PPR points since for anyone, and who picked them up; recaps `txs.drops`, from your waiver and free-agent drops and the season's stats logs), your trades that week and every other trade in the league that week, each with the starter points the players have scored since for the team that got them. The build reads every finished week's Sleeper `transactions` and `matchups` (both cached for good once a week is two weeks old, under `data/cache/tx/` and `data/cache/mu/`) into recaps `txs` for every page with recaps, all season: per league your totals and per-week counts, league averages, your rank, the FAAB budget, and every trade (each side's players with the team they came from and their starter points since, picks, FAAB).
- League tables say **eff% vs avg** (efficiency points against the league's average efficiency), and the toggle says **All Leagues**.
- **Opens by itself on Tuesday and Wednesday** (the device's own day), on the week just played. Once it's closed (×, Esc or a tap outside, from any league or week inside it), it stays closed for that week on that device, the same way the page remembers the Notes boxes (`localStorage` key `benchpress.allShut.<user>`).
- **All leagues** has an orange "All leagues" tag at the top and three tabs (remembered, key `allTab`):
  - **Summary:** efficiency (average of your teams, vs the average of their league averages), this week's record and the season's, points left on the bench across every team; **Best league** and **Worst league** (efficiency against that league's own average, since shallow benches make high efficiency easy, with rank and score); **Bench Press Stats** across all leagues (week and season); and notes: a **Kyle Pitts Alert!** counting the leagues he's on your roster (*"You have Kyle Pitts Sr. in 3 leagues... why?"*, plus how many you started him in; hidden when `kyle_pitts_alert` is false), your top scorer across all teams, close wins, the **Told Ya** count, losses your best lineup would have won, and the costliest bench call.
  - **Leagues:** this week by league (result, efficiency, vs league average, rank) best to worst, then the season by league. Tapping a league opens its recap, same as its toggle.
  - **Trends:** the efficiency chart averaged over your teams each week (week numbers green when you won more than you lost), 3-week climb or drop, season average, best and worst week, and hot and cold runs from every roster.

### Season review (testing)

New in BP-42. It's meant for after the fantasy season: with `season_review_all` on, a page gets it once every one of its leagues has crowned a champion (after championship week's Monday night game), and the pop-up appears then. Users in `season_review_users` get it any time, to test it (the build sets `season_review` and `season_over` in the page's recaps). Built in the page from every saved weekly recap of the season.

- **"Your season review is in!"** pops up once per season on each device (`localStorage` key `benchpress.seasonAsk.<user>`), with **Open my season review** or **Continue to Bench Press** (Esc counts as Continue). That load skips the Tuesday/Wednesday weekly review pop-up. A green **<season> Season Review** button under the Week N Review button opens it any time.
- Same layout as the weekly review: **SEASON REVIEW** title, toggles for **All leagues** and each league (outlined green/red by season record), and three tabs (remembered, key `seasonTab`):
  - **Summary:** season efficiency vs league average, record and win %, points (per game, left on the bench); best and worst league (all leagues) and best and worst week, against the league's own average; Bench Press Stats (season Bench Press lineup efficiency, and how many points following its lineup every week would have added or cost); season notes: Kyle Pitts starts (and how often the bench beat him), season MVP (most points as your starter), best score, close wins, Told Ya count, games the bench cost you, costliest bench call.
  - **Leagues** (all leagues; sortable Record, Eff, Lg avg, PF; tap for that league's season review) or **Weeks** (one league: every week's result, efficiency, efficiency rank and points rank; tap for that week's review).
  - **Trends:** the season efficiency chart, streaks (one league) or weeks with a winning record (all leagues), weeks at or above the league average, and first half vs second half.
  - **Tips:** tips from your season (the lineup slot where bench calls cost you most, zeros from byes or players sitting out, what following the Bench Press lineup would have added and how many losses it would have flipped, weeks under the league average, a second-half slide, and "Bench Kyle Pitts Sr."). **Boom or bust** (at the bottom of Summary): players with 6+ games averaging 7+ with big swings (boom = 1.5x his average and 5+ over it, bust = half his average or less), with how often you started them in their boom games vs their bust games.
  - **Next Season:** for dynasty and keeper leagues (Sleeper league type), positions to look at drafting (starting spots without enough reliable players: QB 15+, RB 9+, WR 9+, TE 7+ a game, not aging or fading), aging players (QB 34+, RB 28+, WR 30+, TE 31+, from Sleeper ages), and players who faded (25%+ fewer points in the second half of their games). Green notes too: **Keep** (young and solid: QB 28 or under, RB 25, WR 26, TE 27), **Rising** (young and 25%+ more points in the second half, 8+ a game), **More work** (young, with a hurt teammate opening up carries or targets, from the page's teammate notes); yellow **Not yet** (a rookie or 2nd-year player under the solid line). Redraft leagues just say rosters reset. On phones the five tabs stay on one row. A preview for the planned Draft Assist. The build adds `ltype` (league types) and `ages` (rostered players) to the page's recaps only for `season_review_users`.
- Summary also has **Most points scored** and **Least points scored** (one matchup, all leagues or one league).
- **Summary layout** (E, 2026-12-31): Final standings, Season Awards, **Efficiency** (season efficiency, record, points; best and worst league and week; longest regular-season winning streak, with every league's best in All Leagues or the streak you finished the regular season on in one league; most and least points), Bench Press Stats, **Trades & Waivers**, Luck, **Draft Review** (redraft leagues), **Roster Building**, Boom or bust, Season notes. Every section folds: tap its title (▾/▸). Folded or opened sections are remembered on the device (`localStorage` key `benchpress.sxState`, by section title); **League trades** starts folded (`SX_SHUT`). The weekly review's Transactions tab folds the same way. The season review also has a **Transactions** tab (with every pickup of the season too) (Summary, Leagues/Weeks, Trades, Trends, Tips, Next Season) with every trade of the season, yours and the league's.
  - **Trades & Waivers:** tiles for trades made, waivers claimed, free-agent adds and FAAB spent (one league: vs the league average and your rank), notes for the league's most active trader ("Debord Award"), most pickups ("Waiver hawk"), "Draft King" (60%+ of your starter points from your own draft picks, at most one trade, and a top-half finish in the standings) or no trades, a red "Let go" note for the dropped player who scored the most since (50+ points), and your best and worst trade so far (starter points of the players you got vs what the players you sent scored for their new team; within 5 points is "even", a trade from the last week is "too early to tell"). The best one is also the **Best Trade** award.
  - **Draft Review** (redraft, Sleeper league type 0): best and worst pick by overall half-PPR rank vs pick number (the letter grade is off until E finds a better metric; `draftOf` still computes it) (worst from rounds 1-6), and hits by rounds 1-3, 4-6, 7-9 and 10+. Next Season for a redraft league turns this into tips: early picks that missed by 12+ spots by position ("Rethink"), late hits ("Late gold"), and your weakest and strongest positions.
  - **Roster Building:** where your starter points came from (draft, waivers and free agents, trades, or players already on the roster), **position strength** (your starters' points a week at each position vs every team, ranked, colored by thirds; the build sums every team's starters by position from Sleeper matchups into recaps `pstr`), and a **streaming report** for DEF, K (and QB when you started 4+): how many you started, how they scored vs the league at that spot, and whether streaming beat holding your most-used one.
- **Final standings** (E, 2026-12-31): the crown and number are your real final placement (the playoff place from Sleeper's bracket; teams that missed the playoffs keep their regular-season spot; "–" and "Playoffs in progress" until your last playoff game, e.g. a semifinal loser's 3rd-place game, is final). On the right: your regular-season record and "Nth of N in the standings", colored green/yellow/red by top/middle/bottom third, plus your playoff record. **Records everywhere are the regular season** (league buttons, Record tiles, Leagues tables): an 11-3 team that lost a playoff game stays 11-3. The build saves each league's `playoff_week_start` as recaps `pstart`; weeks from it on count as playoffs.
- The **Week N Review** button follows the week on screen: that week if it's finished, otherwise the last finished week before it (week 17 in progress shows Week 16 Review; the week buttons to week 15 show Week 15 Review). The season review header says "<year> Season". Under the rows: **Playoff games won** (winners-bracket wins, placement games included; recaps finish `pw`/`pl`) and **Made the playoffs**. Each league's finish has a gold, silver or bronze crown over the place number for 1st to 3rd (gold has five points and jewels, silver three, bronze is plain; the season review's league buttons wear the same crown with the number in it) ("League Champion", "Runner-up", "3rd place", "Playoffs in progress", "Missed the playoffs"), the record, regular-season rank and points rank. The build reads each league's rosters (standings), `winners_bracket` (playoff places, `p` = the place a match decides) and your picks from the league's `draft_id` (`sleeper.winners_bracket`, `sleeper.draft_picks`, cached a day under `data/cache/drafts/`), and adds them to the page's recaps as `finish` and `picks`, only for `season_review_users`. A finish without a medal is a circle colored by where it sits in the league: green in the top third, yellow in the middle third, red in the bottom third (missed the playoffs uses the regular-season rank).
- Right under the standings, a big **first-round picks** tile (All Leagues: a collapsed "By league" list of each league's count): how many 1st-round picks you own in next year's draft (dynasty and keeper leagues), with a per-league breakdown in All Leagues. It turns green when you have more than one a league (red with none). The build reads each league's `traded_picks` (`sleeper.traded_picks`, cached 12 hours under `data/cache/tx/`): your own pick counts unless it was traded away, plus every one traded to you, saved as recaps `firsts`. Next Season adds a "Pick haul" note (2+ firsts, with what to do with them) or a "No 1st" note, and Tips adds a tip about extra picks.
- Then **Season Awards**: MVP (most points as your starter), Biggest Bust (the starter, 4+ starts, not a kicker or defense, furthest under his projections per start, counting extra when his projections kept falling: his first 3 projections vs his last 3; not based on draft picks, since dynasty rookies can take a while), Draft Steal (round 5+ pick above the solid line), Best Waiver Wire Find (a waiver claim or free-agent add, not one of your picks and not a kicker or defense, with the most points as your starter after the add; the build reads each finished week's `transactions`, cached 12 hours under `data/cache/tx/` and kept for good once a week is two weeks old, into the recaps as `adds`), The One That Got Away (most points lost to him sitting on your bench), Mr. Consistent (steadiest starter, 8+ games, 8+ a game), Best Bench Warmer, Best Bench Warmer (Non-QB) (no QBs, kickers or defenses; shown when it's a different player), Zero Club, Most Common Player (on the most of your teams, all leagues view), and Favorite Team (the NFL team with the most players on your rosters now, 3+, each player once). Player awards show the player's season rank tags: position (RB2) and overall among QBs, RBs, WRs and TEs (OVR10), both on half-PPR totals like the rank tags by names; the build saves them as recaps `ranks` (plus `teams`). The heading says **Season Awards (All Leagues)** in the all-leagues view. Tap a player's award to open his player pop-up on top of the review (only for players still on one of your rosters; Esc or × goes back to the review).
- Then **Luck**: per league, "Brutal luck" when you had the best record (and the most points) but no title, "Bad luck" with the most points and no title, "Got hot" for a title from the bottom half; Lucky/Unlucky when your wins are 1.5+ off what an average schedule would give (all-play expected wins); unlucky losses (a top-3 scorer that week) and lucky wins (a bottom-3 scorer); and your all-play record.
- **You Were Right** (green, weekly recaps too; recap `VERSION` 7, so every saved recap rebuilds once): Bench Press said to start a bench player, you kept your starter, and your starter scored more. The season notes count them next to Told Ya.

### The recap pop-up

The recap opens over the page, with your result and score at the top (WON/LOST/TIED, vs the opponent's team and manager). The × button, the Esc key or a tap outside the pop-up closes it. It has three tabs, and the page remembers the last one you used.

**Summary**

- **Efficiency:** your points ÷ the most you could have scored with the best legal lineup from your whole roster that week (bench included, taxi squad left out). 100% means you started the best possible lineup. The tile also shows your efficiency rank among every manager in the league, and the league average.
- **Max possible:** the best lineup's total, and how many points you left on the bench.
- **Points:** your score and where it ranked in the league that week, plus the week's top score.
- **Bench Press Stats** (everyone's page):
  - **Bench Press lineup:** the efficiency and points of the lineup Bench Press recommended going into the week, next to what you actually scored. The lineup is rebuilt the way the page built it, from that week's projections and the defense ranks from the weeks before it, with players on bye or with no projection left out.
  - **Season Bench Press lineup:** that efficiency averaged over the weeks so far in this league, next to your own lineups' average. Weeks with no projections aren't counted.
- **Admin Stats** (only on the owner's page, `username` in the config; collapsed by default, tap the heading to open it): the same Bench Press lineup efficiency averaged over **every team of every tracked person** (everyone in `batch_users`, read from `data/recaps/*/`), for this week and the season, then a table of every tracked team (team, user and league) with its season Bench Press lineup efficiency and its number of weeks, best first. It only measures Bench Press's lineups, not how each manager did. `batchbenchpress.py` builds the owner last, so every friend's latest week is already saved when the owner's page is built. The build leaves this out of everyone else's page data entirely.
- **Bench players who outscored starters:** each bench player who scored more than a starter he could legally have replaced, and by how much. Each line is labeled **Bench:** (with the colon, so it reads as "on your bench", not "bench him"; BP-47).
- **Notes**, grouped in this order:
  - **Kyle Pitts, Really?!** (dark orange, always first; BP-47): you started Kyle Pitts and someone on your bench who could have played his slot outscored him (in the TE slot any TE, in FLEX any RB/WR/TE, in Superflex QBs too; BP-49): *"We told you not to play Kyle Pitts Sr. and look what happened... he scored less than Isaiah Likely on your bench."* It lists every one of them by name (their points are in the bench list above). If nobody who could have played his slot outscored him, it's a **Kyle Pitts Alert!** note instead: *"You lucked out, he actually played pretty good. Nobody in your bench outperformed him."* (BP-49)
  - **Nice** (green): your top scorer, a close win ("Survived by 1.7"), a starter who smashed his projection (8+ points over it and 50% more), or one who beat a top-quarter tough defense.
  - **Told Ya** (yellow): Bench Press said to start a player who sat on your bench, and he outscored the starter he'd have replaced. For example, *"Bench Press said to start Jaylen Waddle (9.3 projected) over Tre Tucker (9.3). Jaylen Waddle scored 11.4, Tre Tucker scored 0.0."*
  - **Ouch** (red): a loss your best lineup would have won, a starter who didn't play or was on bye, or one who didn't cash in a soft matchup.
  - **Missed call** (purple): "Our prediction was wrong", when Bench Press projected a starter at 8 or more and he scored half that or less, with the matchup it expected (including W Feast spots).
  - Each starter gets one note at most, the most telling one. Tough and soft matchup notes are for QBs, RBs, WRs and TEs only.
- **League efficiency this week:** every manager in the league ranked by efficiency, with points, and your row highlighted.

**Players**

- Each starter by slot, then the bench. Each row shows real points in the league's scoring, **Projection** (Bench Press's projection going into the week), and real points minus the projection (green over, red under).
- Each player shows the defense he faced and how it ranked against his position before that game: red tag for the 8 toughest, green for the 8 easiest.
- Bench players who belonged in the best possible lineup are tagged **SHOULD START**.

**Trends**

- A running **efficiency line chart**: your efficiency for each finished week against the league average. The week numbers along the bottom are green for a win and red for a loss, and the week you're looking at is bold. Hover or tap a week for the numbers.
- Your season average efficiency against the league's, plus a warning when your efficiency has dropped 3 weeks in a row (or a nod when it has climbed 3 in a row).
- **Hot and cold runs**, in this league's scoring, for QBs, RBs, WRs and TEs with at least 4 games who played recently:
  - **Hot:** averaging 10+ over his last 3 games, at least 25% (and 3 points) above his season average. A starter gets "Keep him in", and a bench player gets "Consider playing him".
  - **Cold:** a starter averaging 8+ on the season but under two-thirds of that over his last 3. "Check his role before you start him again."

### What's saved but not shown

Each saved recap also keeps a projection-accuracy count for the starters who played: how often Bench Press's adjusted projection landed closer to the real score than Sleeper's, and each one's average miss in points. It's there for tuning the matchup settings and isn't shown on any page.

### Calibration

`python3 tools/calibrate.py` (run on the Mac after a build, since Sleeper blocks the cloud) scores Bench Press's adjusted projections against Sleeper's for every finished week. It shows the average miss, how often each was closer, the bias by matchup type (tough, neutral, easy, W Feast), and the results of other `matchup_weight` / `easy_matchup_boost` settings. Over weeks 2-12 of 2026 (1,852 player-games), Sleeper's average miss was 5.20 points and Bench Press's was 5.27, and W Feast players scored about 3 points under their boosted projection. Sleeper already prices in the matchup, so 2.0.0 lowers `matchup_weight` from 0.5 to 0.1 and sets `easy_matchup_boost` to 0. W Feast stays as a label and a green note.

## Player pop-up

New in BP-41. Tap (or Enter on) any player row on the lineup page, starters, bench or IR/taxi, and a pop-up opens over the page with everything Bench Press knows about him for the week on screen. It works on every page, including `live/?u=<name>` pages for people who aren't tracked. The × button, the Esc key or a tap outside closes it. Players on a good run (the week recap's hot rule: 10+ per game over his last 3, at least 25% and 3 points over his season average) get a 🔥 next to their name, on the lineup page and in the pop-up.

- **Header:** his name, 🔥 when he's hot, his NFL team's logo, his **position rank** (like `RB4`: his rank at his position on total points this season, half PPR, or standard IDP scoring for defenders), and this week's opponent with its logo. The same rank tag sits next to every player's name on the lineup page (`prk` in the page data; the build ships the ranks to the Refresh button as `pos_rank` in `static.json`).
- **The call:** **Start** (green) when he's in Bench Press's recommended lineup, with the slot and a note if he isn't in your Sleeper lineup yet; **Sit** (red) when he isn't, with a note if he's in your Sleeper lineup now; **Can't start** for a bye, an Out tag or no team; **On IR / Taxi** for stashed players; **Live / Final** with his points once his game has started; and **Final** with his points on a past week. It's the same call as the lineup, which already weighs his projection, the matchup, injuries and the rest of your roster, so it never disagrees with the page.
- **Tiles:** this week's projection (or real points), his season points per game and his last-3 points per game, in this league's scoring.
- **Points by week:** a line chart of every finished week this season. The solid orange line is his real points; the dashed line is Sleeper's projection going into that week; the open circle at the end is this week's projection. Dots and week numbers are green when his NFL team won that game and red when it lost (hover or tap for the score). A purple dot at 0 marks a game his team played without him (hurt or inactive), a gold ring marks a **top 5 week** at his position and a gold star outline a **#1 week** (hover for his rank that week), and the opponent (or BYE) is under each week number. The legend reads Points, Projected, Won, Lost, Didn't Play, Top 5, #1. Byes and missed games break the lines; a game between two missed weeks gets a short dashed tick at its projection so it isn't lost.
- **Vs projection** (under the chart): over the games he played that had a Sleeper projection (3 or more), his average +/- per game and in percent, how many he beat it in, and a read, checked in this order: **Boom or bust** (at least 2 games 50%+ over and 2 at half or less, together 60%+ of his games: "proceed with caution"), **Outperformer** (15%+ and 2+ points per game over, and beat it in 65%+ of games), **Underperformer** (the same the other way), **Steady** (average within 2 points or 5%, and 60%+ of games within 2 points or 20% of the projection), **Leans high** / **Leans low** (8%+ over or under on average but not week to week), else **On target**. The labels are strict on purpose, so a player only gets one when it holds most weeks.
- **TD dependent** (red note, QB/RB/WR/TE with 4+ games): flags a player whose points lean on touchdowns, which swing week to week, instead of yards and catches. Shown when touchdowns made up 40%+ of his points (58%+ for QBs; the 2025 medians were about 25% for RB/WR/TE and 40% for QBs, so these sit near the top 10%), or when 2 of his good weeks (10+ points and at least his average) were half or more TD points on under 60% of his usual yards (one such week is enough at 33%+ / 51%+). It gives his per-game average without TDs and the most extreme TD-carried week, such as "week 7: 42 yards and 2 TDs for 19.7 points".
- **Stats** (per-game table above Past seasons): per-game stats for this season and each saved past season, picked by position like Sleeper's player page. QB: Cmp/Att, passing yards, TD, Int, carries, rushing yards and TD. RB: carries, rushing yards and TD, targets, catches, receiving yards and TD. WR/TE: targets, catches, yards, TD, catch rate, rushing yards. K: FGM, FGA, FG%, XPM, XPA. DEF: sacks, Int, fumble recoveries, TD, points and yards allowed. IDP: tackles, solo, TFL, sacks, Int, passes defended, forced fumbles. Rare stats (all TDs, Int, sacks, fumble recoveries, TFL, passes defended, forced fumbles) are season totals marked Σ; the rest are per game. This season's row is bold; each column's best season is orange (fewest for Int thrown (compared per game) and points/yards allowed; ties all orange; needs 2+ seasons). The cards keep a few volume stats no league scores for this (`playercard.STAT_KEYS`: pass_att, pass_cmp, rush_att, rec_tgt, fga, xpa, pts_allow, yds_allow), about 0.6 MB more across the site's card files.
- **Notes:** short notes, each colored by whether it helps or hurts, with **Rematch** first (Kyle Pitts always gets a dark orange **He's Kyle Pitts Sr.** note above everything else, BP-47):
  - **Rematch** (purple): he already faced this week's opponent this season, with his points, projection and his team's result that week.
  - **Matchup:** this week's defense and its rank against his position, and what he's averaged per game this season against defenses in the same third (toughest, middle or easiest), next to his overall average. Green when he's done 10% better than his average against that third, red when 10% worse.
  - **Tough Ds:** he handles tough defenses better than most at his position (the same 5-season check that softens his tough matchups).
  - **Hot 🔥 / Cold / Trend:** the week recap's hot and cold rules applied to his last 3 games vs his season average.
  - **Teammates, Opp D, W Feast, His QB:** the same notes as his row (hurt teammates mean more carries or targets, or fewer weapons for a QB).
  - **History** (green): his games against this opponent in the saved past seasons (games, points per game, and the last meeting).
- **Against Good/Bad Defenses:** his points per game (and games) against the toughest, middle and easiest third of defenses vs his position, this season and since the first saved season he played, with this week's third highlighted. For team defenses and IDPs it's offenses instead.
- **Past seasons:** year, points per game (like `8.9ppg`) and games played, this season first, in this league's scoring.

How it's built:

- `python-subscripts/playercard.py` builds a **player card** per player: his stat line and Sleeper's projected stat line for each finished week, his NFL team's result (from each team defense's points allowed), his rank at his position each week and on the season (`playercard.pos_ranks`), and stat totals for past seasons, for the defense thirds and against the teams he can still face. Cards hold stat lines, not points, and fantasy scoring is a sum of stat × points-per-stat, so the page scores a card with each league's own scoring (`ss`, the league's full `scoring_settings`, now in the page data from both the Python build and `web/benchpress.js`). One card works in every league.
- The hosted site gets one file per player at `data/cards/<pid>.json` (about 1,700 players, about 5 MB in all, 2-3 KB each), which a page fetches the first time that player is tapped. The local page (`data/lineups/`) embeds the cards for its own players instead, since it can't fetch files.
- Past weeks' Sleeper projections are downloaded once and kept in `data/cache/` (`sleeper.week_projections(..., max_age_hours=None)`).
- The live parts (the call, this week's projection, matchup and notes) read the page data, so they follow Refresh and the week buttons.

## Configuration

`config/config.json`:

| Key | Purpose |
|---|---|
| `username`, `user_id` | The owner's Sleeper account, which gets league nicknames and tab order. |
| `matchup_weight` | 0 means pure Sleeper projections, and 1 applies the full defense effect. Set to 0.1 (was 0.5) after `tools/calibrate.py`. |
| `easy_matchup_boost`, `easy_matchup_ranks` | Smash-spot boost against the easiest defenses for a position (0.3 until BP-32, now 0 = off after `tools/calibrate.py`; the 3 easiest). 0 turns it off. |
| `smash_alert_gap` | A benched smash-spot player this many points or fewer behind a starter gets a Your call alert. Default is 3. |
| `return_watch_min` | An Out (or IR) player needs at least this Sleeper projection, in league scoring, to get a Return watch alert. Default is 5. |
| `def_swap_ranks` | A defense ranked in the bottom this many on the season, or facing an offense ranked in the top this many for defenses, gets a Defense check warning. Default is 8. |
| `fa_check_min` | A recommended starter (defenses too) projected under this, in league scoring after the matchup adjustment, gets a Waivers alert to check free agency. Default is 5. |
| `kyle_pitts_alert` | `true` turns on the Kyle Pitts joke: the Kyle Pitts Alert!, the week recap's Kyle Pitts notes and the "He's Kyle Pitts Sr." player note. `false` turns all of it off, including notes in recaps already saved (BP-49). Default is true. |
| `season_review_users` | Sleeper usernames who get the **Season review** right away, any time of year, for testing (BP-42). Currently `["EComte"]`. |
| `season_review_all` | `true` turns the Season review on for everyone else, but only once all of their leagues are done (every championship has a winner in Sleeper's playoff bracket, or Sleeper marks the league complete), so it lands after championship week. Default `false` while it's being tested. |
| `history_seasons` | Past seasons used to find players who handle tough defenses. Default is 5; 0 uses this season only. |
| `history_decay` | How much each season back counts in that check: 0.7 means last season's games count 0.7, the one before 0.49, and so on. Default is 0.7; 1 counts every season equally. |
| `league_nicknames`, `league_order` | Tab names and order for the owner's leagues. |
| `ignore_leagues` | League IDs to skip. |
| `ntfy_topic` | ntfy topic that gets a notification when someone new opens a live page. Empty turns it off. |
| `batch_users` | Sleeper usernames built by `batchbenchpress.py` and the scheduled job. |

## Repository layout

| Path | What it is |
|---|---|
| `benchpress.py` | Entry point for one user. |
| `batchbenchpress.py` | Runs `benchpress.py` for every name in `batch_users`. |
| `python-subscripts/sleeper.py` | Sleeper API client with on-disk caching. |
| `python-subscripts/analysis.py` | Scoring, defense-vs-position ranks and the lineup optimizer. |
| `python-subscripts/render.py` | The weekly report and the lineup page. |
| `python-subscripts/sitedata.py` | Writes the shared data files the Refresh button reads. |
| `python-subscripts/recap.py` | Week recaps: efficiency, best possible lineup, projections vs results and hot/cold runs for each finished week, saved in `data/recaps/<user>/`. |
| `python-subscripts/playercard.py` | Player cards for the player pop-up: weekly stat lines and projections with his team's results, defense-third splits, past seasons and history against upcoming opponents, as stat lines each league scores itself (site: `data/cards/<pid>.json`). |
| `python-subscripts/history.py` | Reads and writes the past seasons' stats in `data/history/stats/`. |
| `web/benchpress.js` | The Refresh button's lineup builder, a JavaScript port of the per-week logic. |
| `tools/autosub_probe.py` | Prints what Sleeper returns for your leagues' auto-subs, to check Bench Press can read them. |
| `tools/stats_backfill.py` | One-time download of past seasons' weekly stats into `data/history/stats/` (default: the 5 before this one). |
| `tools/calibrate.py` | Scores Bench Press's matchup-adjusted projections against Sleeper's for every finished week, by matchup type, and tries other `matchup_weight` / `easy_matchup_boost` settings. Prints only; run on the Mac after a build. |
| `tools/parity.js` | Replays the build's Sleeper responses through `web/benchpress.js` and checks it picks the same lineups as the Python. |
| `config/lineups_template.html` | The look of the lineup page. Its `<head>` also carries the barbell favicon inline (SVG, plus 32 px and 180 px PNGs), so the landing, live and user pages all get it with no extra site files. |
| `data/history/stats/<season>.json.gz` | Weekly stats for past seasons (every active player-game), kept in the repo for player trends (the one tracked folder under `data/`). `history.load(season)` returns them shaped like Sleeper's weekly stats. |
| `.github/workflows/` | `build.yml` (scheduled build and Pages deploy) and `cascade-merge.yml` (merges `main` back into `develop`). |
| `docs/` | Design notes (the static-site plan), `ANALYZE-PROMPT.md` and `favicon.svg` (the source of the inline favicon). |
| `data/` | Everything a run writes (git ignores it), plus the tracked `data/history/`. |

## Data sources

All data comes from Sleeper, so names, IDs, injury tags and scoring match the app.

- **Documented API** (`api.sleeper.app/v1`): users, leagues, rosters, matchups and players. No key is needed.
- **Undocumented app endpoints** (`api.sleeper.com`): weekly stats, projections and the schedule. These are unofficial, so if they change, `python-subscripts/sleeper.py` is the only file to fix. Past seasons' weekly stats (for the tough-defense check) are saved in the repo under `data/history/stats/` by `python3 tools/stats_backfill.py`, run once on the Mac (Sleeper blocks the cloud); a season not saved there is downloaded from Sleeper instead.
- **Auto-subs:** Sleeper doesn't document where it stores them. The probe (`python3 tools/autosub_probe.py`) confirmed the picks aren't in the API ahead of time; Sleeper only swaps the sub into the matchup data after the starter's game.

The API is read-only, so lineup changes are made in the Sleeper app.

## Roadmap

- An Ohio Fantasy rebuild mode, as a per-league setting that favors young players and long-term value.
- Confirm Sleeper's auto-sub field with `tools/autosub_probe.py` and point `AUTO_SUB_KEYS` at it.
- Count opponents' auto-subs in the matchup score.

## License

Copyright (c) 2026. All rights reserved. See [COPYRIGHT.md](COPYRIGHT.md).
