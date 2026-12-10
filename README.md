# EyeWall Analytics Pipeline

Nightly data pipeline that populates Supabase with NHL + PWHL + AHL + ECHL stats, MoneyPuck analytics, shot events, shift charts, zone starts, RAPM-derived WAR, Elo win probabilities, playoff odds, a public prediction scorecard, power rankings with AI narratives, AI-generated game summaries, predictions, matchup analysis, player scouting blurbs (skaters + goalies), PWHL salary data, PWHL/AHL/ECHL news, milestone detection (hat tricks, shorthanded goals, shutouts, season/career goal and points thresholds — all four leagues (no career thresholds for AHL/ECHL)), Instagram/Facebook posts, and daily trivia questions (easy/medium tiers, guardrailed AI generation — see [Daily Trivia](#daily-trivia)).

AHL and ECHL are the same HockeyTech/LeagueStat vendor as PWHL and share its `hockeytech_*` modules: stats, per-game box scores, goal on-ice rosters, shot events, penalty shots, a shot-location xG proxy with per-GP percentiles, Elo win probabilities, playoff odds, power rankings with EyeWall AI narratives, milestones, trivia, news and weekly Instagram/Facebook recap and power rankings posts — see [AHL Pipeline Modules](#ahl-pipeline-modules) / [ECHL Pipeline Modules](#echl-pipeline-modules) below. Neither league has shift data or attempt-level PBP events (hits/blocked shots/faceoffs) in the HockeyTech feed at all, so WAR/RAPM/Corsi are not buildable for either — see [Known Limitations](#known-limitations).

## Setup

### 1. Install Python dependencies
```bash
pip install -r requirements.txt -r requirements-dev.txt  # dev file: pinned pytest + ruff + pip-audit, same as CI
```

Runtime packages are pinned in `requirements.txt` (requests, supabase + its sub-packages, httpx, python-dotenv, numpy, scikit-learn, scipy, pillow). `pdfplumber` is **not** in it: `pip install pdfplumber` before running `pwhl_salaries.py`. `goal_of_week.py` also needs `ffmpeg` on PATH. CI runs Python 3.11 (`.python-version`).

### 2. Create your .env file
The repo has no example env file (removed 2026-06); create `.env` with:
```
SUPABASE_URL=https://mqgasjzywoibdgxjjkux.supabase.co
SUPABASE_SERVICE_KEY=your_service_role_key_here
NHL_SEASON=20262027          # fallback only (Worker unreachable)
PWHL_SEASON=8                # fallback only
# AHL_SEASON=94 / ECHL_SEASON=78   # optional fallbacks (default 90 / 73)
PRIMARY_TEAM_ABBR=CAR
OPENROUTER_API_KEY=your_openrouter_api_key
WORKER_URL=https://eyewall-poller.billowing-queen-bf23.workers.dev   # news + draft scripts only; season_lookup.py has its own Worker URL
EYEWALL_POLL_SECRET=your_worker_poll_secret   # must equal the Worker's POLL_SECRET; the ahl/echl/pwhl news scripts fail at import without it
# Optional -- only social_posts.py uses these; without them it renders but doesn't publish
META_PAGE_TOKEN=your_facebook_page_access_token
IG_USER_ID=your_instagram_business_account_id
FB_PAGE_ID=your_facebook_page_id
```

**`NHL_SEASON`/`PWHL_SEASON` are now fallbacks, not the primary source.** Both are live-resolved from the Worker's `/config/seasons` endpoint via `season_lookup.py` — see [Live Season Resolution](#live-season-resolution) below. These env vars only matter if the Worker is unreachable when the pipeline starts.

### 3. Run the pipeline
```bash
# NHL — run everything (nightly order)
python run.py

# Run individual NHL stages: python run.py <stage> [season]
# (a numeric second argument is passed to every stage that takes one; any word not listed here runs the full nightly)
python run.py nhl              # NHL stats only
python run.py injuries         # ESPN injuries only
python run.py scratches        # Game scratches (incremental; season = backfill)
python run.py goalie_starts    # Boxscore goalie starters, new games only
python run.py starting_goalie  # Start probabilities for every team's next game
python run.py transactions     # ESPN NHL transactions (second argument is a calendar year)
python run.py wiki_trades      # Wikipedia's trade lists: add the trades ESPN misses, fix its dates
python run.py draft_history    # Draft pick history, last 5 drafts (second argument is a first draft year)
python run.py trade_trees      # Structured trades + where each asset went next
python run.py contracts [--force]  # Open nhl-contracts dataset -> nhl_contracts*, nhl_dead_cap, nhl_contract_clause_status, nhl_ltir (skips when unchanged)
python run.py win_probs        # Pre-game Elo win probabilities, games today/tomorrow
python run.py playoff_odds     # Simulated playoff odds only
python run.py prediction_scorecard [--backtest]  # Public scorecard (live rows; --backtest adds the three backtests)
python run.py injury_impact [--full]  # Man-games + WAR lost to injury (last 7 days; --full = every game of the season)
python run.py projected_lines  # Next-game projected lines, every team
python run.py team_needs       # Lineup slots rated + ranked league-wide, every team
python run.py trade_fit        # Which teams each player fits, tiers + reasons
python run.py trade_candidacy  # Candidate signals + tier per player (Jan 1 - deadline)
python run.py special          # PP/PK unit inference only
python run.py ai               # AI sub-pipeline only (game_scoring, summaries, scouting, narratives, NHL trivia)
python run.py shots            # Shot events (incremental)
python run.py shifts           # Shift charts (incremental)
python run.py zones            # Zone starts (incremental)
python run.py rapm             # RAPM regression only
python run.py elo              # Team Elo rating recompute only
python run.py moneypuck        # MoneyPuck WAR + percentiles only
python run.py lines            # Line combinations only
python run.py rankings         # Power rankings + AI narratives only
python run.py playoffs         # Magic/tragic numbers only (needs fresh nhl_stats data)
python run.py validate         # RAPM sanity checks

# AI pipeline
python ai_summaries.py                           # Post-game summaries, en + fr (regular season + playoffs, last 7 days)
python ai_summaries.py --days 0                  # Rescan the whole season (e.g. a backfill)
python ai_summaries.py --game 2025030414 --force # Single game, force regenerate
python ai_summaries.py --game 2025030414 --locale fr  # Single game, French only
python ai_predictions.py                         # Pre-game predictions for today's games (ET)
python ai_predictions.py --locale fr             # Pre-game predictions, French only
python ai_scouting.py --missing                  # Missing scouting blurbs only (skaters + goalies), en + fr
python ai_scouting.py --team CAR --dry-run       # Preview prompts for one team
python ai_scouting.py --team CAR --locale fr --dry-run  # Preview French-only prompts for one team
python ai_results_vs_process.py --missing        # Missing results-vs-process blurbs (NHL skaters only), en + fr
python ai_results_vs_process.py --team CAR --dry-run  # Preview prompts for one team
python ai_line_chemistry.py --missing            # Missing line-chemistry blurbs (all 32 teams), en + fr
python ai_line_chemistry.py --team CAR --dry-run # Preview prompts for one team
python ai_trade_candidacy.py                     # EyeWall AI paragraph per tiered trade candidate, en + fr (Jan 1 - deadline)
python ai_trade_candidacy.py --dry-run --as-of 2027-01-15  # Preview prompts, no calls or writes
python power_rankings.py --dry-run --team CAR    # Preview prompt, no DB writes
python trivia_questions.py                       # Today, both tiers, both sports, en + fr (manual/dry-run convenience)
python trivia_questions.py --sport nhl            # NHL only (what nightly.yml actually calls)
python trivia_questions.py --sport pwhl           # PWHL only (what pwhl-nightly.yml actually calls)
python trivia_questions.py --tier easy --dry-run --date 2026-08-10  # Preview without writing
python trivia_questions.py --tier easy --dry-run --locale fr        # Preview French-only questions

# PWHL — run individually; pwhl-nightly.yml is the order of record
python pwhl_stats.py 8         # 2025-26 regular season stats
python pwhl_stats.py 9         # 2025-26 playoffs stats
python pwhl_pbp_events.py      # Current season PBP events (live-resolved)
python pwhl_pbp_events.py 9    # Specific playoff season
python pwhl_pbp_events.py --force  # Re-ingest already-processed games
python pwhl_shot_events.py     # Shot events + gameSummary merge (assists, PP/SH/EN/GW flags)
python pwhl_shot_events.py 9   # Specific season
python pwhl_shot_events.py --backfill-goals    # Merge gameSummary onto already-ingested goal rows missing it
python pwhl_shot_events.py --backfill-goals 9  # Backfill a specific season
python pwhl_shot_events.py --game 338          # Single game (debug -- ingest + merge just this game)
python pwhl_shot_events.py 8 --reingest        # Re-ingest every completed game of a season (idempotent; restores same-second shots dropped before 2026-07-04)
python pwhl_salaries.py        # Salary scraper (PWHLPA PDF)
python pwhl_salaries.py --dry-run  # Parse only, don't upsert
python pwhl_news.py            # Fetch PWHL news and POST to Worker
python pwhl_game_boxscore.py   # per-game skater/goalie box scores (optional season_id)
python pwhl_goal_on_ice.py     # skaters on the ice for each goal
python pwhl_penalty_shots.py   # penalty shots (makes + misses)
python pwhl_stats.py --gw-goals-rollup-only   # rollups the nightly runs after the steps they read; also
python pwhl_stats.py --shot-totals-only       #   take an optional season_id
python pwhl_stats.py --toi-rollup-only
python pwhl_stats.py --upcoming-game-logs     # next season's schedule(s) into pwhl_game_log
python pwhl_shot_xg.py && python pwhl_percentiles.py && python pwhl_goalie_percentiles.py  # xG proxy + skater/goalie percentiles
python pwhl_milestones.py                     # milestones
python hockeytech_elo.py pwhl && python hockeytech_playoff_odds.py pwhl  # Elo + win probabilities, then playoff odds
python hockeytech_power_rankings.py pwhl --narratives                   # power rankings + EyeWall AI narratives

# AHL — run individually (no orchestrator yet)
python ahl_stats.py                        # current season (live-resolved)
python ahl_stats.py 90                     # specific season_id (90 = 2025-26 Regular)
python ahl_game_boxscore.py                # per-game skater/goalie box scores
python hockeytech_goal_on_ice.py ahl       # skaters on the ice for each goal -> ahl_goal_on_ice
python ahl_shot_events.py                  # shot events + goals with coordinates
python ahl_shot_events.py --game 1028362   # single game (debug)
python ahl_penalty_shots.py                # penalty shots (makes + misses)
python hockeytech_shot_xg.py ahl           # xG proxy per shooter -> ahl_player_xg
python hockeytech_percentiles.py ahl       # skater percentiles, per GP -> ahl_player_percentiles
python hockeytech_goalie_percentiles.py ahl  # goalie GSAx/percentiles, per GP -> ahl_goalie_percentiles
python ahl_live_refresh.py                 # narrow live game_state/score refresh (manual backfill; the Worker writes finals)
python ahl_news.py                         # AHL news -> Worker
python hockeytech_milestones.py ahl        # milestones, last 3 ET days (--date/--since/--game)
python trivia_questions.py --sport ahl     # daily AHL trivia (easy + medium)
python hockeytech_elo.py ahl && python hockeytech_playoff_odds.py ahl   # Elo + win probabilities, then playoff odds
python hockeytech_power_rankings.py ahl --narratives                   # power rankings + EyeWall AI narratives

# ECHL — run individually (no orchestrator yet)
python echl_stats.py                       # current season (live-resolved)
python echl_stats.py 73                    # specific season_id (73 = 2025-26 Regular)
python echl_game_boxscore.py               # per-game skater/goalie box scores
python hockeytech_goal_on_ice.py echl      # skaters on the ice for each goal -> echl_goal_on_ice
python echl_shot_events.py                 # shot events + goals with coordinates
python echl_penalty_shots.py               # penalty shots (makes + misses)
python hockeytech_shot_xg.py echl 78       # same three for ECHL (season_id optional)
python hockeytech_percentiles.py echl
python hockeytech_goalie_percentiles.py echl
python echl_live_refresh.py                # narrow live game_state/score refresh (manual backfill; the Worker writes finals)
python echl_news.py                        # ECHL news -> Worker
python hockeytech_milestones.py echl       # milestones, last 3 ET days
python trivia_questions.py --sport echl    # daily ECHL trivia (easy + medium)
python hockeytech_elo.py echl && python hockeytech_playoff_odds.py echl
python hockeytech_power_rankings.py echl --narratives
```

### 4. Run the tests
```bash
pytest -q          # the whole suite (tests/), same as CI
ruff check . && ruff format --check .
```

## Repository layout

| Path | What's there |
|---|---|
| `*.py` (root) | Everything a workflow runs or another module imports: the ingest stages, `run.py`, shared helpers (`db.py`, `pipeline_common.py`, `season_lookup.py`, `hockeytech_leagues.py`). They import each other by bare name, so they stay flat. |
| `tests/` | The pytest suite, plus `fixtures/` and `golden/` files. `pyproject.toml` puts the repo root on the path, so tests import modules as before. |
| `scripts/backtest/` | Read-only model backtests and tuning (`backtest_*.py`, `tune_elo.py`, `fit_scorecard_calibration.py`), plus `trade_data_coverage.py` (data coverage for the trade candidacy backtest, results in `docs/trade_data_coverage_results.md`) and `backtest_trade_candidacy.py` (held-out test of a trade-candidacy logistic model against a base rate and an "expiring and below the playoff line" rule, results in `docs/trade_candidacy_backtest_results.md`, and the frozen model `trade_candidacy_model.json` that `trade_candidacy.py` scores with; network responses cached in `trade_candidacy_cache.json`, gitignored; both import their feature code from `trade_candidacy.py`). `backtest_trade_candidacy_history.py` re-runs that test over 2019-20..2025-26 with nhl-contracts' deadline rosters as a contract source (`--deadline-rosters PATH`, the CSV from nhl-contracts' `run deadline`, also accepted by `trade_data_coverage.py`; matching in `deadline_rosters.py`) and a four-way clause. Results in `docs/trade_candidacy_history_backtest_results.md`; it never writes the production model. `fit_nhl_xg.py` fits and backtests `nhl_xg_model.py`'s coefficients (writes `nhl_xg_model.json` and `docs/nhl_xg_backtest_results.md`). `measure_war_weights.py` measures WAR's constants into `war_weights.json` (`docs/war_weights_results.md`). `backtest_rapm_target.py` compares RAPM on the distance bands with RAPM on `nhl_xg_model.py` (single-season fits, season-to-season repeatability and next-season on-ice goal differential; `--cache DIR` keeps each season's loaded pool), results in `docs/rapm_target_backtest_results.md`. `backtest_playoff_odds.py` and `backtest_starting_goalie.py` stay at the root because `prediction_scorecard.py` imports them. |
| `scripts/backfill/` | One-off data repairs and backfills. |
| `scripts/inspect/` | Diagnostics and API probes; they print, they don't write. |
| `docs/` | Backtest results and API notes; `docs/sql/` holds the SQL migrations to run by hand, and `docs/research/` holds raw investigation output. |
| `assets/` | Fonts and logo for the social-post renderers. |

Run anything under `scripts/` as a module from the repo root (`python -m scripts.backtest.backtest_elo`), not by file path: the scripts import root modules, which are only on the path when Python starts at the root.

---

## NHL Pipeline Modules

### Run order (nightly, via `run.py`)
```
nhl_stats → injuries → scratches → goalie_starts → starting_goalie → transactions → wiki_trades → draft_history → trade_trees → nhl_contracts → elo_ratings → win_probs → playoff_race → playoff_odds → prediction_scorecard → shot_events → shift_data → zone_starts → rapm → moneypuck → injury_impact → line_combinations → projected_lines → team_needs → trade_fit → trade_candidacy → special_teams → power_rankings → AI (game_scoring → ai_summaries → ai_scouting → ai_results_vs_process → ai_line_chemistry → ai_trade_candidacy → trivia_questions --sport nhl) → validate_rapm
```

`nightly.yml` then runs `milestones.py`. `ai_predictions.py` is not in `run.py`; it runs in `ai_pipeline.yml`'s morning job (Worker dispatch 14:00 UTC, cron fallback).

### `nhl_stats.py`
Rosters, skater/goalie/team stats, game log for all 32 teams. Accepts season argument: `python nhl_stats.py 20242025`. Runtime: ~2-3 min.

**Standings enrichment (Session 57):** `fetch_standings()` (formerly `fetch_standings_l10()`) now parses the full `standings/now` response instead of discarding everything but L10 record. For regular-season (`game_type=2`) rows it's the canonical source for `team_seasons`' points/wins/losses/ot_losses/games_played (previously duplicated from `stats/rest/en/team/summary`, joined via a hardcoded teamId->abbr map) plus new columns: `division_abbrev`, `conference_abbrev`, `wildcard_sequence`, `regulation_wins`, `clinch_indicator`. `fetch_team_stats` (the summary endpoint) is now only used for the advanced stats standings/now doesn't carry (goals, PP%/PK%, shots/game). All five new columns are `NULL` for playoff (`game_type=3`) rows — standings/now has no bracket equivalent. Requires `docs/sql/session57_new_columns.sql` to be run in Supabase first (no migration tooling in this repo).

**Season-mismatch guard (Session 66):** `standings/now` is a *date* redirect, not a season-scoped query — before a new season's games exist it keeps redirecting to the prior season's finale and returning that season's real, final data (this bit the app once already: 32/32 teams' `team_seasons` rows under the new season showed a stale full 82-game record). `fetch_standings()` now carries each row's own `seasonId` through (`season_id`); `run()` skips writing regular-season standings fields for any team whose `season_id` doesn't match the season being written, rather than blindly stamping the mismatch onto `team_seasons`. A team with no matching row simply has no `team_seasons` row for that season/game_type yet, same as any other not-started-season table in this pipeline.

**Past seasons (2026-09):**
- **Standings:** a finished season reads its final standings, `standings/{standingsEnd}` from `/standings-season` (`standings_date()`), instead of `standings/now`. The guard above rightly refused to write the current standings into an old season, so a season ingested after it ended never got its regular-season record: 2022-23's `team_seasons` rows had hits and penalties and nothing else. The latest season still reads `standings/now`.
- **`game_log` teams:** the loop covers today's 32 teams plus any team the season's regular-season and playoff schedules name that isn't one of them (`teams_not_in()`). `ALL_TEAMS` has UTA, not ARI, so Arizona's 2022-23 and 2023-24 games had no `game_log` rows from Arizona's side.
- **Backfilling a past season:** use `python nhl_stats.py <season> --teams-only` (`run_teams_only()`: team rows and `game_log` only). A full `run()` for a past season would upsert `players` from that season's rosters and overwrite every player's current team.

**`game_log.pp_goals`/`pp_opps` — fixed a `situationCode` misindexing bug:** the old `team_scored_first` + PP/PK enrichment step (still PBP-based for `team_scored_first`) used to also reconstruct PP goals/opportunities from `situationCode`/penalty-duration, parsing `home_sk = int(sc[3])` — but `sc[3]` is the home goalie-in-net flag, not the home skater count (that's `sc[2]`). Since `sc[3]` is almost always `"1"` and away skater counts are realistically 3-6, this made `away_sk > home_sk` true for nearly every away-team goal, badly overcounting away `pp_goals` (season-wide: home teams averaged exactly 0.0 `pp_goals`/game, away teams ~2.99) while `pp_opps` (a separate, unaffected duration==2 counter) undercounted real opportunities that came from majors/double-minors/bench minors. `fetch_pp_stats()` replaces the whole reconstruction with the NHL's own official per-game box score (`gamecenter/{id}/right-rail`'s `teamGameStats` `powerPlay` field, a `"G/Opp"` string) — sidesteps the bug class entirely rather than patching the parser. The enrichment loop itself now lives in `enrich_game_log(client, season, force_all=False)`, callable standalone (`force_all=True` re-derives every row regardless of current value — used to backfill 2023-24/2024-25, which were 100% null, and to correct 2025-26's already-written-but-wrong values). `scripts/backfill/backfill_pp_stats.py` is a thin one-off driver for re-running this against an arbitrary past season.

**`game_log.period_end` (2026-09):** written by `period_end_of()` from each club-schedule game — `periodDescriptor.number` (3 regulation, 4 OT, 5 shootout), falling back to `gameOutcome.lastPeriodType` (REG/OT/SO) before defaulting to 3. Every 2023-24 and 2024-25 row had been stuck at 3 (found 2026-09-13: e.g. game 2024020103 ended in OT per the NHL API) — those seasons were loaded once when the value came through as the default, and `nhl_stats.py` only rewrites the current season's game_log, so they were never refreshed. That meant `elo_ratings.py` never applied its overtime damping to those two seasons. `scripts/backfill/backfill_period_end.py SEASON [SEASON ...]` compares game_log with the schedules (dry run by default, including a preview of how much each team's Elo would move) and `--apply` corrects the mismatched games, then re-checks. A parallel bug (inverted `home_pp`/`away_pp` labels) was found and fixed in `ai_context.py`'s `decode_situation()` during the same audit — it feeds the AI narrative's goal-scoring context, not `game_log`.

**`game_log.hits`/`penalties` + `team_seasons.hits`/`penalties` (Session 81):** closes the real pipeline gap identified in `NHL_PERCENTILE_AND_HITS_PENALTIES_BRIEF.md` item 1 — previously only per-player *season* PIM/hits existed, no team/game-level source for Hits and no penalty *count* (only PIM, a minutes-based proxy) anywhere. Confirmed live that `gamecenter/{id}/right-rail`'s `teamGameStats` already carries a `"hits"` category alongside `"powerPlay"` (same payload, no extra fetch) and that play-by-play already has explicit `typeDescKey=="penalty"` events with a per-event `eventOwnerTeamId` — a directly countable event type, not a `situationCode` reconstruction like the PP bug above. `fetch_pp_stats()` was split into `fetch_right_rail()` (raw fetch) + `parse_pp_stats()`/`parse_team_hits()` (pure parsers) so `enrich_game_log()` fetches right-rail once per game and derives both PP/PK and Hits from it, rather than fetching twice; `fetch_pp_stats()` itself is now a thin wrapper kept for backward compatibility with its existing direct callers/tests. Penalty count is summed straight from PBP's `penalty` events grouped by `eventOwnerTeamId` — unlike `pp_stats`/`hits_stats`, a count of zero is a real value (a disciplined game), not a missing-data signal. `run_team_hits_penalties_rollup(client, season, game_type)` sums `game_log.hits`/`penalties` into `team_seasons` — the season aggregate the Shot Map "All N" summary cards need (the single-game Shot Map view already works today via its own live right-rail fetch, independent of this). Requires `docs/sql/session81_new_columns.sql` to be run in Supabase first, plus a one-time `force_all=True` backfill for existing seasons (see that file's backfill note). Wiring this into `eyewall-poller`'s Worker API and the frontend's "All N" cards is a separate follow-up, not done in this pipeline-only session.

**`player_seasons`/`goalie_seasons` duplicate-row bug — fixed a `team`-inclusive conflict key (Session 81, found live during the percentile backfill above):** both tables' upserts used to include `team` in their `on_conflict` key, but `nhl_stats.py`'s `team` (NHL API's `teamAbbrevs`, a possibly comma-joined trade-history string like `"VAN,SJS"`) and `moneypuck.py`'s `team` (MoneyPuck's CSV, current team only, e.g. `"SJS"`) don't reliably match for a traded player — every mismatch silently forked that player into two rows instead of merging into one: one row with real box-score stats and no analytics, the other with WAR/percentiles and no box-score stats. Confirmed and fixed in production: **338 duplicate `(player_id, season, game_type)` pairs in `player_seasons`** (81 in 2025-26, 257 accumulated in 2024-25 across many nightly runs — some players forked into 3+ rows as MoneyPuck's own team snapshot changed run to run) **plus 2 in `goalie_seasons`**, all merged (keeping the box-score-owning row, copying over the analytics columns) and the orphan rows deleted via a one-off script — see `docs/sql/session81_dedupe_constraint_fix.sql`'s header comment for the full accounting. Fix: `team` dropped from both tables' conflict key (`player_id,season,game_type` is the real identity) in `nhl_stats.py`, and from `moneypuck.py`'s three upsert call sites (`run_goalie_qs`, `run_goalies`, the main skater-analytics block) — `moneypuck.py` no longer writes `team` at all, since it's `nhl_stats.py`'s column to own, not an analytics one. **Requires `docs/sql/session81_dedupe_constraint_fix.sql` to be run in Supabase before this code runs again** — it drops the old team-inclusive unique constraint and adds the corrected one; without it, every `player_seasons`/`goalie_seasons` upsert fails outright with Postgres's `42P10` ("no unique or exclusion constraint matching the ON CONFLICT specification"), confirmed live. `rapm.py`'s own `player_seasons` update was already `team`-agnostic (filtered by `player_id`+`season`+`game_type` only) — unchanged, but it's exactly how the duplicate rows were first noticed: it was silently writing the same `rapm` value into both forked rows for a traded player.

### `playoff_race.py` (Session 57)
Magic number / elimination calculations for the regular season, run right after `nhl_stats.py` (needs its fresh `division_abbrev`/`conference_abbrev`/`points`/`games_played`). Writes `team_seasons.{magic_number, tragic_number, clinched, eliminated}`. Full algorithm, generic `clinched`/`eliminated`/`magic_number` functions, and the V1 simplifications (no tiebreak-chain modeling) are documented in the module's own docstring. Games remaining now use the real season length from the live schedule (`season_length()`; 84 games from 2026-27) instead of a hardcoded 82, which would have understated every team's ceiling by 4 points from opening night — read that before changing the math. `tragic_number` is this module's own mirror of `magic_number` (the feature spec didn't define one) — see the docstring for the reasoning. Built-in nightly validation logs (doesn't fail the job) any team where computed `clinched`/`eliminated` disagrees with the NHL's own `clinch_indicator` once populated, plus a bonus cross-check against `wildcard_sequence` for pool-membership. Validated (Session 57) against the fully-resolved 2025-26 final standings — 0/32 mismatches on both checks — and against a `game_log`-reconstructed mid-season (2026-02-15) snapshot to exercise the games-remaining forecasting math (no live 2026-27 race existed yet to spot-check against an external tracker). `python playoff_race.py` runs standalone; accepts a season argument.

Once `clinch_indicator` is populated for a team, it's ground truth from the NHL itself — computed `magic_number`/`clinched`/`eliminated` are a pre-clinch estimate only. Preferring `clinch_indicator` for display is a Worker/frontend concern, not implemented in this pipeline pass.

### `shot_events.py`
League-wide shot coordinates from PBP. Incremental. Runtime: ~2 min nightly, ~10-15 min backfill.

Every row also carries **`event_id`** (2026-09), the NHL's own id for the play it came from. `(game_id, event_id)` is what lets a row be pointed back at that play: the game center `landing` feed names the same id for a goal, and a goal's player-and-puck tracking replay is addressed by `(gameId, eventId)` -- `eyewall-poller`'s `/nhl/goal-replay`. Without it the shot map's season-wide view ("All N games") can offer neither a goal's video nor its replay, since those dots come from this table rather than from a game's play-by-play. Run `docs/sql/shot_events_event_id.sql` before deploying. The column is nullable: a row written before it existed has no id until its game is re-processed, and the app reads a missing id as "no replay for this dot".

`scripts/backfill/backfill_shot_event_ids.py` fills it in for games already ingested -- `shot_events.py` skips any game already in the table, so they'd otherwise stay null forever. It re-fetches a game's play-by-play and rewrites its rows through the same `process_game()` the nightly run uses, over the seasons that have tracking replays (2023-24 on). Stop and re-run freely: it only picks up games that still have a row with no id.

```bash
python -m scripts.backfill.backfill_shot_event_ids --dry-run          # count the work, change nothing
python -m scripts.backfill.backfill_shot_event_ids --limit 25         # a first slice, to watch it
python -m scripts.backfill.backfill_shot_event_ids                    # 2023-24 onward
python -m scripts.backfill.backfill_shot_event_ids --season 20252026  # one season
python -m scripts.backfill.backfill_shot_event_ids --verify           # what's still missing
```

Every player a row names (shooter, goalie, assists, blocker) is also made sure of in **`players`** (2026-10). `nhl_stats.py` only adds rostered players and those with regular-season or playoff stats, so a prospect who only played preseason games had no name anywhere, and the app's shot map said "Unknown" for his shots. 71 such players were missing for 2026-27, including CAR's Zachary Lansard and Filip Ekberg. Each new game's `rosterSpots` names them. This only ever inserts: a player already in `players` keeps the row `nhl_stats.py` wrote. For rows ingested before this, add a season's unnamed players from their NHL landing pages:

```bash
python shot_events.py --players            # current season
python shot_events.py --players 20252026   # a past season
```

Rows also carry **`assist1_id`, `assist2_id`** (goals) and **`blocker_id`** (blocked shots) since 2026-10, from the play-by-play's `assist1PlayerId`/`assist2PlayerId`/`blockingPlayerId`, so the app's season shot map can name them. Add the columns first with `docs/sql/shot_events_assists_blocker.sql`. The nightly run skips games it already has, so rows written before then stay null until their game is rewritten. 2026-27 has been; earlier seasons haven't:

```bash
python shot_events.py --reprocess            # rewrite every completed game of the current season
python shot_events.py --reprocess 20252026   # a past season (~1,400 games, slow)
```

### `shift_data.py`
Per-player shift start/end times. Falls back to HTML shift reports when JSON API returns no data. Used by `rapm.py`. Incremental.

**Skaters only (2026-10).** Goalie shifts are dropped on both paths by the game's play-by-play roster (`positionCode == 'G'`). The JSON path used to test `detailCode == 1`, which never matches a goalie (it is 0 on every shift row), so every goalie shift since the module began was stored and counted as an on-ice skater by `rapm.py`'s design matrix, `line_combinations.py` and `special_teams.py` (the last now filters them itself, #197). Rows already ingested keep their goalie shifts until the season is re-ingested: delete that season's `shift_events` rows, then `python shift_data.py <season>` (RAPM changes on the next nightly run after that). Covered by `test_shift_data_goalies.py`.

**Skips are for games with no data only (2026-10).** A game goes into `skipped_games` (`pipeline='shifts'`, never retried) only when the shiftcharts feed and both HTML shift reports answered with nothing. If a fetch fails, the game stays pending and is retried on the next run. That covers a timeout, a connection error, 429/5xx after `nhl_get`'s retries, an HTML report answering 429/5xx, or any other exception. If one HTML report fails, the game is retried too, even when the other report came back, so half a game's shifts are never stored as the whole game. Until this change any error marked the game skipped for good, with the error text as `reason`. Rows like that are still in `skipped_games`, and `delete from skipped_games where pipeline = 'shifts' and reason <> 'no_data'` lets the next run fetch them. Covered by `test_shift_data_skips.py`.

### `zone_starts.py`
OZ/DZ/NZ faceoff start counts per player per game. Away team zones flipped. Used by `rapm.py`.

### `score_state.py`
Per-player expected weights by score state. Used by `rapm.py` for score-state normalization.

### `rapm.py`
3-year rolling ridge regression RAPM (alpha=2500). 5v5 only. Zone-start adjusted. Signed xG differential formulation. Writes `rapm` column to `player_seasons`. See RAPM methodology section.

The pool is regular-season games only: preseason and playoff games are left out of the shots, the shifts (and so the 150-minute qualifying ice time) and the zone starts, and `score_state.py` drops them the same way. RAPM, and the WAR `moneypuck.py` builds on it, are written to the `game_type` 2 rows, so they're regular-season numbers; playoff RAPM/WAR is a separate model. Until 2026-09 preseason games were in the pool, and playoff games were in until step 3 of the game-type split, since `shot_events`/`shift_events`/`zone_starts` keep a season's preseason and playoff games. Each read now filters on those tables' `game_type` computed field, one game type per read (`rapm.fetch_rated()`), so a keyset page stays on the `(season, game_type, id)` index.

**Sign convention fixed (2026-09-28, #168):** each shot's design row is signed from the game's reference team (alphabetically first), the same side as its `y` (`design_row()`). Before, rows were always shooters +1 / defenders -1 while `y` was reference-signed, so RAPM — and WAR — leaned on where a team's name sorts (2025-26 roster WAR summed by team ran ANA +35.8 down to WSH -7.4, alphabetically). 2023-24 through 2025-26 were recomputed. **Stale values cleared (#176):** `write_rapm()` nulls `rapm`/`rapm_toi_min` on any row of the `game_type` it's writing that this run didn't rate (for the regular season, WAR then uses its xG fallback), and the roster read pages in `player_id` order with `select_all()`.

**Playoff RAPM and WAR (2026-09):** after the regular-season fit, `rapm.run()` fits the same regression (`build_regression()`) over the pool seasons' playoff games and writes it to the `game_type` 3 rows (`run_playoffs()`).
- **Shrunk toward the regular season:** the ridge is fit on the residual `y - X @ prior`, where `prior` is each player's regular-season RAPM from the same run (`playoff_rapm()`). That is a ridge regression whose prior mean is the regular-season value rather than zero. A small playoff sample leaves a player near their regular-season number; a deep run moves them.
- **Floor:** 60 minutes of playoff ice time in the pool (`PLAYOFF_MIN_SECS`). Same alpha (`RAPM_ALPHA`) as the regular season.
- **Sample size:** on 2025-26's pool, 549 players qualify; the median playoff value sits 0.008 xG/60 from the regular-season one, and the largest move is 0.043.
- **`rapm_toi_min`** (`docs/sql/rapm_toi_min.sql`) holds the ice time behind each row's RAPM, for the regular-season and playoff rows alike.
- **Playoff WAR** (`moneypuck.run_playoff_skaters()`) is `war_from_rapm()` on the playoff RAPM. The +0.5 replacement term (`REPLACEMENT_WAR`) is scaled by the player's playoff 5v5 ice time over an average full regular season's (`full_season_ev_secs()`: skaters with 70+ GP). A player without a playoff RAPM gets playoff WAR NULL; there's no xG-based fallback.

**WAR's weights are measured, not typed (2026-11-21):** WAR = (EV RAPM × 5v5 hours + `PENALTY_WEIGHT` × `PENALTY_GOALS_EACH` × (penalties drawn − taken) + attempts ÷ (attempts + `FINISHING_K`) × (goals − xG)) ÷ `GOALS_PER_WIN` + replacement. The four constants are read from `war_weights.json`, written by `scripts/backtest/measure_war_weights.py` from 2022-23..2025-26 (`docs/war_weights_results.md`): 6.21 goals per win (team wins on goal differential), 0.157 net power-play goals per skater penalty (counts, not minutes: misconducts give no power play), a 0.578 penalty weight (the differential's season-to-season correlation) and finishing shrunk with k = 566 attempts (empirical Bayes; 0.19 at a typical 133 attempts). They replaced 5.4, 0.11 per penalty minute × 0.3, and a flat 0.3 on finishing. Re-run the script after each season. Review: `eyewall/war-weights-review-2026-11-21.md`.

**Regular-season WAR's replacement term is credited by games played (2026-10):** WAR = goals above average / `GOALS_PER_WIN` + `REPLACEMENT_WAR` (0.5, a full season's replacement value) × min(1, GP / the season's games per team). The season length (82 through 2025-26, 84 from 2026-27) is counted from the NHL schedule (`moneypuck.season_games()`). If the schedule can't be fetched, that night's run leaves WAR as it was rather than guess. Until this change the whole 0.5 was added at any GP, so in October every skater's WAR was about 0.5 (602 skaters with 1-4 GP, median 0.491, 601 of them between 0.3 and 0.7), and call-ups were credited a full season (BOS's 2025-26 top 5 by WAR included a 1-GP and a 4-GP player). Full-season numbers are unchanged: a skater with 82 GP keeps the same WAR, and one with 70-81 GP moves by 0.006-0.073 (median 0.03). For skaters under 20 GP, the 2025-26 median goes from 0.477 to 0.004. The playoff term below is prorated the same way, but by ice time.

### `nhl_shot_xg.py` (2026-09)
The NHL shot-quality proxy -- one attempt's expected goals from where it was taken -- shared by `rapm.py` (the outcome it regresses) and `line_combinations.py` (the Scouting tab's line xGF%). MoneyPuck's per-shot xG isn't stored in `shot_events`, so distance to the net stands in: high (<= 15 ft) 0.094, medium (<= 30 ft) 0.061, low 0.030.

**Two bugs fixed when it was extracted.** Both files had their own copy, and both valued a **goal at a flat 1.0** -- its outcome, not its location -- the NHL twin of the PWHL bug below. The band values (0.20 / 0.07 / 0.03) were also roughly double the real per-band scoring rates. Together, 2025-26 league xG came to **21,527 against 8,915 actual goals, 2.41x**; fixing only the goal case still left 1.53x. A goal counted for as much as 5 high-danger shots, or 33 from distance, so any single line's or player's xG was dominated by whether they happened to score.

The values are each band's real goal rate, measured over 2025-26 (163,908 attempts, 8,915 goals) and checked against 2024-25 (166,849 / 8,650), which had no part in fitting them: high 0.0939 / 0.0923, medium 0.0613 / 0.0608, low 0.0301 / 0.0286. Summed over a season they give **0.998x** that season's goals and **1.022x** the holdout's. Team-level xG shares barely move (at most 0.21 points, median 0.07) -- the inflated goal values were spread roughly in proportion to scoring -- so the correction shows up in absolute scale and in small samples, not in team ranking. `rapm.py` re-exports `shot_xg`/`DANGER_XG` since `scripts/backtest/backtest_predictions.py` calls `rapm.shot_xg`. Both consumers recompute nightly (`run.py`), so no backfill was needed. Covered by `test_nhl_shot_xg.py`.

A caveat kept on purpose: a blocked shot's coordinates are where the *block* happened, not the shot, so blocked attempts land in closer bands than they belong in. They stay counted (the same choice `pwhl_shot_xg.py` makes), and the calibration absorbs the bias because the rates were measured with them in.

### `nhl_xg_model.py` (2026-11)
EyeWall's own NHL expected-goals model, built so the public API can serve a per-game xG with no MoneyPuck input (`eyewall/eyewall-api-band-xg-scope-2026-11-18.md`, option B). A logistic regression over unblocked attempts, using only `shot_events` columns: distance and angle to the attacked net, shot type (snap folded into wrist, since the NHL's scorers have been relabelling wrist shots as snaps), power play / short-handed / 4v4 / empty net from `situation_code`, and rebounds (the same team's attempt, blocked ones included, in the previous 3 seconds). Blocked attempts, shootout attempts and penalty shots get no xG. The attacked net isn't stored, so `attack_signs()` reads it from each game's attempts (teams change ends every period).

Coefficients are frozen in `nhl_xg_model.json`, fit on the three most recent complete regular seasons by `scripts/backtest/fit_nhl_xg.py`, which also writes `docs/nhl_xg_backtest_results.md`. On held-out seasons, log loss is 0.220-0.231 against 0.242-0.249 for the same three distance bands refit, and AUC is 0.745-0.769 against 0.648-0.666. 2025-26's 5v5 totals per team-game correlate 0.92 with MoneyPuck's (bands: 0.76). Refit once a season, after the regular season ends (`python -m scripts.backtest.fit_nhl_xg`; `--save-cache DIR` / `--cache DIR` keep the shot rows, since a season's read takes minutes). `game_shot_xg.py` (below) scores every game with it. `rapm.py` and `line_combinations.py` still use `nhl_shot_xg.py`. Covered by `test_nhl_xg_model.py`.

### `game_shot_xg.py` (2026-11)
Each team's expected goals per game from EyeWall's own shot models, for the public API (api.eyewallanalytics.com; `eyewall/eyewall-api-band-xg-scope-2026-11-18.md`). Requires `docs/sql/2026-11-19_game_shot_xg.sql`; until it's been run the stage logs one error and writes nothing.

- **NHL** (`run.py` stage after `shot_events`) -> `game_shot_xg`: `nhl_xg_model.py` over each finished game's `shot_events`, per team for `all` and `5v5` (situation 1551). Games are scored once per model id (`logistic-<generated date>`): a run reads `shot_events` only for finished games with no row under the current id, one game at a time, so a refit rescores everything on its own. `--force` rescores anyway (after `shot_events.py --reprocess`). Backfill: `python game_shot_xg.py --season 20222023` and each later season.
- **PWHL / AHL / ECHL** (each nightly, after its shot-events step) -> `{league}_game_shot_xg`: `hockeytech_shot_xg.py`'s three distance bands at the season's own goal rates, over located goals and shots on goal (PWHL blocked shots can carry the other team's id), so a season's xG equals its goals. Rewrites the whole season each run. `python game_shot_xg.py --league ahl [season_id]`.

Shootout attempts and penalty shots never count. Each league's numbers stand alone: the feeds record different attempts. Covered by `test_game_shot_xg.py`.

### `elo_ratings.py` (2026-09)
Full nightly recompute of every NHL team's Elo rating (FiveThirtyEight's published NHL constants — K=6, home advantage=35, 1/3 regression-to-mean at each season boundary) from `game_log`, upserted to `team_elo_ratings`. Backs `eyewall-poller`'s `nhl.js` `/prediction/analyze` route (both the in-season and true-preseason branches), replacing the hand-tuned standings scorecard and the roster-continuity fallback — see `docs/elo_prediction_model_results.md` for the backtest this decision is based on (beats both prior systems on every metric, in both regimes, with untuned literature-default constants). Deliberately a full replay each run, not incremental — cheap and self-healing, no "last processed game" state to get out of sync. Requires `docs/sql/team_elo_ratings_create.sql` to have been run first (table + RLS — no migration tooling in this repo).

**Lineup adjustment — tested, not adopted (2026-09):** `scripts/backtest/backtest_lineup_adjustment.py` (read-only; results in `docs/lineup_adjustment_backtest_results.md`) asks whether knowing each night's lineup would improve Elo's game-winner probabilities. It's an upper bound: it uses the actual lineups from ~3,900 NHL boxscores, more than any injury report says ahead of time. Two adjustments on top of the Elo logit, each fit on games it's then not scored on:
- **Missing regular skaters**, valued by prior-season WAR per game. `player_seasons.war` covers only 2024-25 and 2025-26, so this is tested within 2025-26 (fit on one half, score the other). **No gain:** Brier 0.2438 → 0.2445 and 0.2530 → 0.2532, and the fitted weight flips sign between halves.
- **The starting goalie**, valued by prior-season goals saved above average from the NHL stats API. Tested across seasons. **A small, consistent gain:** Brier 0.2484 → 0.2481 and 0.2373 → 0.2368, with a stable weight (0.31 / 0.23). But it assumes the starter is known, and it's worth only ~5–8% of Elo's edge over "home team wins".

Neither is used; the public methodology page says so. Revisit the goalie adjustment during 2026-27, once `goalie_start_probs` history exists, using the probable-starter probabilities rather than the actual starter. Boxscores are cached in `lineup_backtest_cache.json` (gitignored).

**AHL / ECHL Elo — tested, then wired in via `hockeytech_elo.py` below (2026-09):** `scripts/backtest/backtest_hockeytech_elo.py` (read-only; results in `docs/hockeytech_elo_backtest_results.md`) replays 2023-24 through 2025-26 for each league from HockeyTech's `schedule` view (the `{league}_game_log` tables only hold 2025-26, and the feed's "Final OT"/"Final SO" status supplies the OT flag). On the 2025-26 holdout, Elo with elo.py's NHL constants scores Brier **0.2452** (AHL) / **0.2428** (ECHL) vs 0.250 for a constant home-win rate. The live `/{league}/prediction` point-split heuristic scores **0.344 / 0.338**, worse than a coin flip: it serves 0% or 100% in ~40% of games and gives the home team 0% whenever stats are tied, including every season opener. Tuning K / home advantage / regression is noise on a flat surface, so the recommendation is Elo with the existing constants. Results JSON is gitignored.

### `hockeytech_elo.py` (2026-09)
AHL/ECHL/PWHL counterpart of `elo_ratings.py` + `win_probs.py`, run in `ahl-nightly.yml` / `echl-nightly.yml` / `pwhl-nightly.yml` after the stats and percentile steps and before the playoff-odds step that reads its ratings (`if: !cancelled()`: it doesn't read the tables the other steps write, so a failed ingestion step doesn't block it). It is no longer the last step: see [HockeyTech nightly step order](#hockeytech-nightly-step-order-ahl--echl--pwhl). Each run replays every regular-season and playoff game since 2023-24 from HockeyTech's `schedule` view with elo.py's constants, the same setup the backtest above validated, and regresses once per new regular season as soon as that season is within 14 days of starting, so opener previews already use regressed ratings. Relocated franchises carry their rating (`RELOCATED`: AHL 317 Bridgeport → 457 Hamilton); new team_ids start at 1500. Writes `{league}_team_elo_ratings` (read by eyewall-poller's `/{league}/prediction`) and `{league}_game_win_probs` for today's/tomorrow's unstarted games, rewritten until puck drop so the remaining row is the last pre-game number. If the Worker's season list is unreachable it exits 1 and leaves yesterday's ratings in place. PWHL (added 2026-09): season types come from the Worker (`get_season_type`), which reads HockeyTech's names by letters only (eyewall-poller #140), so "2026-27 Pre-Season" is season 10 = preseason (Nov 22–30) and 11 = the 2026-27 regular season (opens Dec 5); `replay_seasons()` keeps only regular/playoffs, so the preseason stays out of the replay. Only dates come from HockeyTech; the four expansion teams start at 1500. Its backtest is in the same doc (Elo 0.240 vs the heuristic's 0.312 on 2025-26). Tables: `docs/sql/hockeytech_elo_ddl.sql`, `docs/sql/pwhl_elo_ddl.sql`.

```
python hockeytech_elo.py ahl --dry-run                    # print ratings + today's/tomorrow's probabilities
python hockeytech_elo.py echl --dry-run --date 2026-10-15 # as if on opening day
```

### `hockeytech_playoff_odds.py` (2026-10)
AHL/ECHL/PWHL playoff odds → `{league}_playoff_odds` (one row per team per nightly run, history kept; read by eyewall-poller's `/{league}/playoff-odds`). Runs right after the Elo step in `ahl-/echl-/pwhl-nightly.yml`. Same model as `playoff_odds.py`: every remaining regular-season game in `{league}_game_log` (not final, dated today or later) simulated 10,000 times (never fewer than 2,000) on `{league}_team_elo_ratings` + home advantage, with `playoff_odds.rating_sd()`'s rating uncertainty (NHL-tuned, not re-tuned for these leagues). The past-regulation share is measured each run from HockeyTech's schedule feed (this season's and last regular season's finals; AHL 2025-26: 23.3%), and points follow `League.standings_points` (AHL/ECHL 2-2-1, PWHL 3-2-1). Each row also carries `games_played` (the team's GP from the same standings read as `current_points`), so the app's early-season note reads it from the odds row instead of loading the standings. The season is the earliest regular season with a game left, so the next season's preseason odds appear once its schedule is ingested and the current one is over.

**Playoff formats are encoded per league and season** (`hockeytech_leagues.PlayoffFormat`), each verified from the league's own site and cited there: AHL 2025-26 (23 of 32: Atlantic 6, North 5, Central 5, Pacific 7), ECHL 2025-26 (top 4 per division), PWHL 2025-26 (top 4 of 8) and 2026-27 (top 4 per conference; conferences encoded because HockeyTech lists all 12 teams as one group). Ranking: points percentage, then regulation wins (AHL/PWHL), then random. **A season without a verified format is still simulated, but `make_playoffs_pct`/`win_division_pct` are written NULL and `format` = `unverified`** — as of 2026-10-07 that's the AHL's 2026-27 (Hamilton's move left the Atlantic at 7 and the North at 8; the AHL hasn't said how many qualify from each) and the ECHL's 2026-27 (only the 2026 format is published). Add the `PlayoffFormat` when the league publishes it. Divisions come from HockeyTech's standings feed, checked against the format each run; a mismatch (realignment) is treated as unverified.

```
python hockeytech_playoff_odds.py ahl                     # current season, 10,000 sims
python hockeytech_playoff_odds.py pwhl 11 --sims 2000 --dry-run
python hockeytech_playoff_odds.py echl --seed 1 --date 2026-10-20
```

Requires `docs/sql/2026-10-08_hockeytech_playoff_odds.sql` (all three tables + RLS), then `docs/sql/2026-10-08_hockeytech_playoff_odds_games_played.sql` (the `games_played` column). Until the first is run, the write logs one error and the step moves on; until the second, the step logs "games_played is missing" once and writes the rows without it.

### `validate_rapm.py`
Internal RAPM quality checks + optional Evolving Hockey CSV correlation. Run manually after full-season pipeline. Pass threshold: r ≥ 0.85 vs EH.

**Off-season no longer fails the nightly job (2026-07-20):** `run()` returns `"off_season"` (distinct from `"no_data"`) when `player_seasons.rapm` is empty *and* `game_log` has zero completed games for the season — genuinely nothing to validate yet, not the Session 45 stale-data failure mode. `run.py`'s allowlist now accepts `"off_season"` alongside `"pass"`/`"warn"`. If RAPM is empty but completed games exist, it still returns `"no_data"` and fails loud, unchanged.

### `moneypuck.py`
WAR (RAPM-derived EV component), percentile rankings, goalie GSAX, per-game xG, `team_seasons.xgf_pct`. Accepts season argument.

**Team and goalie rollups count regular-season games only (2026-09):** `run_team_corsi_rollup` (Corsi/Fenwick, all situations and 5v5), `run_team_xgf_rollup` (`xgf_pct`) and `run_goalie_qs` (`qs`/`qs_pct`) write the `game_type` 2 rows, and now count only regular-season games, filtering on the tables' `game_type` computed field in the query. `shot_events` and `game_xg` hold each season's preseason and playoff games too, and these used to read them by season alone: every season's team Corsi and goalie QS% included its preseason and playoffs, and its `xgf_pct` its playoffs (2025-26 team CF% moved by up to 1.2 points once corrected). On 2026-09-29, before 2026-27's first regular-season game, all 32 teams had Corsi from 61 preseason games and 95 goalies had a QS% from preseason starts alone. A team with a `team_seasons` row but no regular-season game yet now gets `NULL` in every Corsi/Fenwick column and in `xgf_pct`, and a goalie with a QS% but no regular-season start gets `qs`/`qs_pct` `NULL`, instead of keeping an older value.

**`MP_URL` fix (2026-07):** used to hardcode `"2025"` directly in the MoneyPuck CSV URL, completely decoupled from `NHL_SEASON` — meaning a correct `NHL_SEASON` flip alone would NOT have fixed this fetch each October. Now derived as `MP_START_YEAR = int(str(NHL_SEASON)[:4])`, so there's exactly one place this needs to be right. The URL itself is split into `MP_SKATERS_URL`/`MP_GOALIES_URL` (both built from `MP_START_YEAR`), not a single `MP_URL`.

**Season-not-yet-published 404s are non-fatal (Session 66 follow-up):** an early `NHL_SEASON` flip (KV override, ahead of the real schedule) makes `MP_START_YEAR` point at a season whose CSV MoneyPuck hasn't published yet — a 404 that's expected and temporary, not a real failure. `run()` now catches a 404 specifically on the initial skaters-CSV fetch, logs it, and returns cleanly (skipping the whole stage, since every substage depends on that CSV) instead of letting `run.py` mark the nightly job red every night until the season actually starts. Any other error (non-404 HTTP status, network failure, a genuine URL-scheme change) still raises loudly, same as before.

**`game_type` on `shot_events`, `shift_events`, `zone_starts` and `game_xg` (2026-09):** a PostgREST computed field (an immutable SQL function on each table's row type) that decodes `game_id` (`YYYYTTNNNN`, `TT` = 01 preseason, 02 regular season, 03 playoffs). Queries select and filter on it like a column (`game_type=eq.2`); nothing is stored, and writers don't change. Each table has an index on `(season, <that expression>, id)`. A stored generated column was tried first and ran the database disk out mid-rewrite (2026-09-29, rolled back); see `docs/sql/game_type_column.sql`. Requires that file's steps 1 and 2 to be run in Supabase before this code runs (every rollup and the RAPM pool filter on it); step 3 drops the old season-only `shift_events` index once a nightly has run clean. `select=*` doesn't include a computed field, so name it. A season-scoped read of these tables should name its game type; `pipeline_common.nhl_game_type()` decodes the same thing from an id in Python.

**Analytics only fill existing rows (2026-09):** the regular-season skater analytics write only to players `nhl_stats.py` gave a regular-season row, the same rule the playoff rows already had. Before #169, a 2024-25 run read 2025-26's MoneyPuck file and created 149 2024-25 rows, copies of 2025-26 numbers, for players who hadn't played that season. `docs/sql/player_seasons_misfiled_2024_25_rows.sql` deletes them.

**Playoff rows get their own analytics (2026-09):** `moneypuck.py` fills the `game_type` 3 rows too, from MoneyPuck's `/playoffs/` season files and the playoff games in `shot_events`/`game_xg`:
- `team_seasons`: Corsi/Fenwick (all situations and 5v5) and `xgf_pct`.
- `goalie_seasons`: QS%, GSAX and save% by danger and situation.
- `player_seasons`: the skater rate columns, i.e. everything except WAR and the percentiles (`skater_rate_columns()`, shared with the regular season).

Playoff rows get no percentiles: a pool of the few teams that went deep isn't one to rank against. Playoff WAR is a separate, pooled model (a later step of the game-type split). Player rows are only written where `nhl_stats.py` already made a playoff row, so analytics never create a row without a box score. A season whose playoff file MoneyPuck hasn't published yet (404) is skipped.

**Power rankings' goalie term (2026-09):** `power_rankings.py` read goalie GSAX with a column `goalie_seasons` doesn't have (`gp`) and swallowed the error, so every team's goalie term in `roster_war_score` was 0 until 2026-09. It also had no `game_type` filter, and started the best-goalie max at 0, so a team whose goalies were all below expected scored as average. It now reads the regular-season rows and uses each team's actual best GSAX, and a failed read fails the stage.

**Preseason-only goalie rows:** `docs/sql/goalie_seasons_preseason_qs_rows.sql` deletes the 184 `goalie_seasons` rows that only ever held a preseason QS% (no box score). Run it after re-running `moneypuck.py` for 2024-25 through 2026-27.

**Goalie GSAX restored (2026-07):** real goalie GSAX (Goals Saved Above Expected, from MoneyPuck's externally-modeled `goalies.csv`) was originally added, ran once, then was accidentally deleted two days later as collateral damage from the `MP_URL`/`fetch_csv()` refactor above. `run_goalies(client, season)` restores it as a `_run_substage` alongside `game_xg`/`team_xgf_rollup`/`goalie_qs`/`team_corsi_rollup`, writing `gsax`, `gsax_per60`, `ev_sv_pct`, `hd_sv_pct`, `md_sv_pct`, `pk_sv_pct` (plus percentiles) to `goalie_seasons` on the same `player_id,season,team,game_type` conflict key `run_goalie_qs()` uses, so it merges cleanly without clobbering QS% columns.

**Results-vs-process columns (Session 56, NHL only):** `player_seasons.on_ice_gf_pct` (on-ice GF% at 5v5, from MoneyPuck's `OnIce_F_goals`/`OnIce_A_goals`) and `results_vs_process_diff` (`on_ice_gf_pct` minus the existing `ev_off_pct`, which is already on-ice xGF% at 5v5 — deliberately not duplicated under a new column name). Both are `NULL` below `RESULTS_VS_PROCESS_MIN_GP` (25 games — see Session 55's investigation) so every downstream consumer just checks "is this null", not a duplicated GP comparison. PWHL is out of scope — blocked on the same shift-event gap as PWHL WAR/RAPM, revisit in October. Requires `docs/sql/session56_new_columns.sql` to be run in Supabase first (no migration tooling in this repo).

**11 new percentile categories (Session 81):** closes `NHL_PERCENTILE_AND_HITS_PENALTIES_BRIEF.md` item 2 — GP, +/-, SHG, GWG, Shots, TOI/G, FO%, Hits, Blocks, Takeaways, Giveaways now get `pct_*` columns alongside the pre-existing 10 (ev_off/ev_def/pp/pk/finishing/goals/a1/penalties/competition/teammates). All 11 raw values were already ingested by `nhl_stats.py` onto `player_seasons` — the gap was purely the percentile column, confirmed per-stat before building. These live on the *NHL API* side of `player_seasons`, not MoneyPuck's CSV (which doesn't carry `plus_minus`, `gw_goals`, or NHL's own `faceoff_win_pct`/`toi_per_game` at all), so they can't be read off the same `all_map` rows the original 10 categories use — `load_player_box_stats(client, season)` loads a second per-player map from `player_seasons` itself (same OFFSET-pagination shape as the existing `rapm_map` load). Ranked on the raw season value directly, not a per-60 rate like the other 10. `giveaways` is the one category negated before pooling (`box_stat(invert=True)`) so the module's existing "higher percentile = better" convention (see `pk_def`'s `1/xga60`, `penalties60`'s negated PIM) holds for it too — fewer giveaways ranks higher. Same `MIN_TOI_MINUTES` display floor as every other `pct_*` column.

**Conference/division percentile scoping (Session 81, NHL only):** closes item 3 — every category above (10 original + 11 new = 21) now also gets a `pct_*_conf` and `pct_*_div` column (42 total), scoped to position × conference and position × division pools instead of just league-wide. `team_seasons.conference_abbrev`/`division_abbrev` (Sessions 57-59) are reused directly — confirmed still populated, no new lookup data needed. `resolve_scoping_team()` resolves a traded player's comma-joined `team` field (e.g. `"STL,DET"`, ~8% of rows live-checked this season) to their LAST-listed team — verified against 4 real 2025-26 trades via `player/{id}/landing`'s `currentTeamAbbrev`, all 4 matched. **PWHL is explicitly out of scope, not just deferred:** live checks against HockeyTech's `view=teams` (returns one flat unlabeled section despite requesting `groupTeamsBy=division`) and `view=bootstrap` (no division/conference metadata anywhere) confirm PWHL has zero conference/division structure today, not merely fewer divisions than the NHL — `pwhl_percentiles.py` is untouched. Requires `docs/sql/session81_new_columns.sql` to be run in Supabase first.

### `line_combinations.py`
Forward lines and D pairs inferred from shift + shot events, for all 32 teams (loop; `--team` for one). Computes per-unit xGF% and TOI. Must run after `shift_data` and `shot_events`.

**32-team expansion (2026-07):** previously CAR-only. Shot events are now fetched by looking up the target team's own `game_id`s from `game_log`, then filtering `shot_events` by that game_id list + `situation_code='1551'` — not `shot_events.car_game`, which only ever flags games CAR played in and can't be reused as a generic per-team filter. Verified against CAR's previously-stored 20252026 rows: identical shift/shot counts, unit composition, TOI, and xGF% before and after the refactor.

**Prior-season blend:** `db.NHL_SEASON` flips league-wide the moment ANY team's first regular-season game is played, not per-team — a team whose own opener is later than the league's first game loses access to its own real, fully-populated prior-season lines days before it has current-season data to replace them with; the same gap, smaller, persists for the first few weeks after a team's own opener while shift data is still thin. Whenever current-season clustering falls short of 4 lines / 3 pairs for a team, the remaining rank slots are now filled from that team's own last written prior-season units, filtered to players still on the live roster (`api-web.nhle.com/v1/roster/{team}/current`) and never patching a unit that's lost only one of its members — the whole unit is dropped instead. Carried-over rows are tagged `source='prior_season'` (vs `'current'`) so the frontend can label them distinctly. Requires `docs/sql/session_line_combinations_source_column.sql` to be run in Supabase first (adds the `source` column).

**Lines by game type (2026-09):** units are built per game type, from that type's games only, and stored with `game_type` (2 regular season, 3 playoffs; `docs/sql/lines_game_type.sql`). Preseason games never count. Until 2026-09 every `game_log` game of the season went in, so on 2026-09-29 all 224 of 2026-27's rows were preseason groupings.
- **Before a team's first regular-season game:** it has no regular-season rows; any old ones are deleted. The app shows `projected_lines.py`'s projection instead.
- **Early in the playoffs:** a playoff slot the playoff games can't fill yet is filled from the same season's regular-season units (`source='regular_season'`). The regular season still fills from last season's (`source='prior_season'`).
- **Each run replaces** a team's rows for each game type it has games of.

**Projection backtests (2026-09), read-only, not yet used by this module:**
- `scripts/backtest/backtest_line_projection.py` (results in `docs/line_projection_backtest_results.md`) tests next-game projections. It is told who dressed and projects how they're arranged. On 2025-26, "same as last game" gets 74.5% of forward linemate pairs, 64.3% of exact trios and 81.3% of D pairs. This module's season-to-date units get 50.9% / 32.7% / 61.9%. Recency beats every longer memory: the best half-life is 1 game.
- `scripts/backtest/backtest_opening_night.py` (results in `docs/opening_night_backtest_results.md`) tests opening night. Preseason groupings, ranked by last season's NHL TOI, get 70.0% linemates, 58.5% exact trios and 79.7% D pairs across 64 openers. Last season's units, i.e. the prior-season blend above, get 38.6% / 18.4% / 47.4%.
- Both share a per-season cache of per-game 5v5 summaries, `line_projection_cache/` (gitignored, about 3 minutes per season to build), and write gitignored JSON results.

### `projected_lines.py` (2026-09)

Each team's projected forward lines and D pairs for its **next** game, written to `projected_lines` (one set per team, replaced every run; requires `docs/sql/projected_lines_create.sql`). `line_combinations.py` describes the season. This module answers "who plays with whom tonight".

- **In-season** (`basis='last_game'`, playoff games included): last game's 5v5 pairings, ranked by recency-weighted 5v5 TOI. The lineup is last game's skaters, minus players the injury report lists as out, on injured reserve or suspended, and players no longer on the live roster. Each vacancy is filled from the live roster by recent games dressed, then NHL TOI.
- **Preseason** (`basis='preseason'`, before a team's first regular-season game): pairings pooled over its preseason games, ranked by last season's NHL TOI. The lineup is the top 12 F / 6 D of the live roster by the `combo` rule.
- **Neither**: no rows. The frontend hides the section.
- **`filled_ids`** marks players who weren't in the basis lineup.
- **Fail-safe**: if the live roster fetch fails, that team's previous rows are left in place.
- **Accuracy** before the game (lineup not known), 2024-25 and 2025-26 (`scripts/backtest/backtest_projected_lines.py`, results in `docs/projected_lines_backtest_results.md`): in-season, 71–73% of forward linemate pairs and 75–79% of D pairs; opening night, 55% / 59%. The rules come from the two backtests described under `line_combinations.py` above.

```
python projected_lines.py --team CAR --dry-run   # compute and print, no writes
python run.py projected_lines                    # all teams
```

### `team_needs.py` (2026-11)

Each team's lineup slots, the players in them and where each slot ranks in the league, written to `team_needs` (one row per team per slot, rewritten every run; requires `docs/sql/2026-11-06_team_needs.sql`). Phase 1 of the trade fit scope: the app's Team view reads it, and trade fit will use it to find which teams need a player.

- **Slots** come from `projected_lines`: forward lines 1–2 and 3–4, each split into centers and wingers by roster position (`F_TOP6_C`, `F_TOP6_W`, `F_BOT6_C`, `F_BOT6_W`); D pairs 1–2 (`D_TOP4`, with a right-shot count) and pair 3 (`D_BOT2`). Goalies (`G_1A`, `G_1B`) are the team's two with the most starts this season.
- **Ratings:** skaters get WAR per 82 games (the app's `warPer82`), goalies GSAx per 60. A player gets this season's rating once he has 20 GP (goalies 10), else last season's if he had that many then (labeled `last_season`), else none. Nothing is filled in.
- **Strength and rank:** a slot's strength is the mean of its rated players, only when at least two-thirds are rated. Slots are ranked league-wide (1 = strongest) among teams with a strength, and the bottom third is flagged `need`.
- **Offseason basis (Phase 2b, 2026-11):** once the offseason is on (`trade_calendar.phase_for`: the day after the trade deadline) and the season's playoffs have started (a `game_type` 3 `game_log` row), or the live season has flipped to one with no projection yet, the rows are next season's (`basis` `next_season_roster`, `season` = next season). Every player under contract for that season (the Worker's `/contracts/players?season=`, on his roster team, else the signing team) is slotted by last season's TOI per game at his position (2 C / 4 W top, the next 2 / 4, 4 + 2 D), goalies by last season's starts, with last season as "this season" for ratings. Players with no NHL TOI last season sort last. `projected_lines` keeps the last lineup all summer, which is why the playoffs are the switch, not "no lines".
- Outside both bases (before a season's first projection with no offseason on) there are no rows.

```
python team_needs.py --dry-run   # compute and print, no writes
python run.py team_needs         # all teams
```

### `trade_calendar.py` (2026-11)

The trade calendar `team_needs.py`, `trade_fit.py` and `trade_candidacy.py` share: `TRADE_DEADLINES` (2026-27's March 1, 2027 is as reported, no NHL release yet), `phase_for(today, season, has_projection)` and `rights_open()`. Phases (scope §3.4): `in_season` from a season's first projection through its deadline, `offseason` from the day after the deadline to the next season's first projection, for next season. There's no hidden "freeze": the CBA keeps trades legal after the deadline (a player acquired after it just can't play in that spring's playoffs for his new team), so a trade then is a trade for next season (decided 2026-11-07). Pending UFAs/RFAs get rights fits through June 30.

### `trade_fit.py` (2026-11)

For every player in the trade fit population, which of the other 31 teams he'd fit, in three tiers with the reasons: `trade_fit` (one row per player per team) and `trade_fit_players` (one row per player: rating, contract, clause, `phase`, `rights`). Requires `docs/sql/2026-11-06_trade_fit.sql` and `docs/sql/2026-11-07_trade_fit_offseason.sql`. Phase 2 of the trade fit scope. A fit, not a prediction: no probabilities.

- **Population:** skaters with 10+ GP and goalies with 5+ GP this season, on an NHL roster with a current non-ELC contract (the Worker's `/contracts/players`), and rated by `team_needs`' rule. Unrated players get no rows.
- **Need:** the first of the player's position-group slots in the team's `team_needs` rows whose weakest rated player he out-rates. Met when that slot is a need (bottom third) or it's the top slot and he rates above its average. Otherwise a depth upgrade.
- **Window:** a rental (contract ends this season) needs a buyer with playoff odds of 50% or more; term left fits any team.
- **Cap:** the Worker's `/contracts/summary?basis=roster` space estimate (before LTIR) against his cap hit: fits, fits with the seller retaining 50% (if the seller has a retention slot left, `nhl_dead_cap`), fits if the buyer's LTIR relief covers it (`fits_ltir`: within the space plus the team's active LTIR cap hits, `ltir.capHitTotal`, the most relief it could have; real relief is the cap hit minus the space at placement, so it's worded as an estimate), or needs salary back.
- **Tier:** need and window met is `strong`, one is `possible`, neither is `long_shot`; needing salary back even with retention drops one tier; fitting only with retention or LTIR relief doesn't. A right-shot defenseman ranks first within a tier for teams with fewer than two right shots in their top four. Clauses never reorder teams; they're on the player row.
- **Clause:** the strongest clause row (NMC, then M-NMC, NTC, M-NTC) covering the season from every `nhl_contracts` row of the player whose term covers it, not only the contract key `/contracts/players` names: the dataset often holds one deal twice (an id-keyed row and a name-keyed CapFriendly row, e.g. `8476921|CAR|2024-07` and `jordan martinook|CAR|2024-07`) with the clause under one key. A contract not covering the season contributes nothing. Before 2026-11-08 only the named key was read; on that day's in-season dry run the fix gave 25 more of 510 players a clause (173 → 198), none changed.
- **Phases** (`trade_calendar.py`): `in_season` (the rules above) while `team_needs` has projection rows and on or before the trade deadline; `offseason` from the day after the deadline until next season's first projection, for next season (Phase 2b):
  - **Need:** next season's signed rosters (`team_needs.next_season_needs`, built in memory, so the Team view keeps the current lineup until the playoffs).
  - **Cap:** next season's committed roster cap hits and ceiling (`/contracts/summary?basis=roster&season=`), retention slots for next season. Until that ceiling is in the cap data the reason is `cap_unannounced` and no tier moves (2027-28's isn't yet).
  - **Window:** next season's `playoff_odds` once they exist, else the top 16 by Elo (`team_elo_ratings`; the season-boundary regression keeps the order). Reasons carry `basis: 'elo'` and `elo_rank`.
  - **Rights:** through June 30, pending UFAs/RFAs (contract ends this season, none for next) get a rights-only fit: `window_rights` (never met, so at best `possible`) and `cap_rights` (the team's next-season space).
  - **Population:** contracts covering next season (extensions included, not ELC or bought out) with 10+ GP last season (5+ goalies), on the roster team else the signing team, plus the rights players.
  - Dry run as of 2027-03-02 on 2026-11-07 data: 510 players (141 rights), 15,810 rows.
- Outside both phases both tables are emptied.

```
python trade_fit.py --dry-run   # compute and print, no writes
python trade_fit.py --dry-run --today 2027-03-02   # phase as of a date (offseason)
python run.py trade_fit         # all players
```

### `trade_candidacy.py` (2026-11)

Each player's candidate signals and a tier, written to `trade_candidacy` (one row per player, replaced each run). Requires `docs/sql/2026-11-07_trade_candidacy.sql`. Phase 4 of the trade fit scope. The tier comes from the logistic model `scripts/backtest/backtest_trade_candidacy.py` fit on 2023-24..2025-26, frozen in `trade_candidacy_model.json` (rewritten by that backtest). Its held-out test missed the ±5-point calibration bar in the top decile, so the app shows tiers, never the model's number (`docs/trade_candidacy_backtest_results.md`).

- **Population:** skaters with 10+ GP and goalies with 5+ GP before today (the NHL stats API's per-game rows, fetched in 14-day windows because a query's total is capped at 10,000 rows), on the team of their last game unless a `trade_assets` row came after it, with a known birth date.
- **Features:** the backtest's own code (the backtest imports it from here): contract years left, expiry, cap hit and clause from the nhl-contracts release (matched by player id, else a name only one NHL player has; clauses from every contract of his covering the season, as in `trade_fit`), points per game or save %, ice-time trend over the last 10 games, gap to the 8th team in the conference by points %, age, position, days to the deadline. An expiring player with a contract starting next season (an extension) counts as not expiring.
- **Tier:** `several` = the model's top tenth of the backtest population (22.6% of those were traded before the deadline, held out), `some` = the next two tenths (10.1%), else none. No tier without at least one signal (contract expiring, team outside a playoff spot, ice time down 10%+), and none without a public cap hit (that flag carries weight in the model, and a tier shouldn't rest on missing data).
- **Season gate:** rows only from Jan 1 through the trade deadline (`trade_fit.TRADE_DEADLINES`), the span the model was fit on; otherwise the table is emptied and the app hides the section and the Deadline board. `--dry-run --as-of 2027-01-01` scores the model on the games so far before that.

```
python trade_candidacy.py --dry-run --as-of 2027-01-01   # compute and print, no writes
python run.py trade_candidacy                            # write (Jan 1 - deadline)
```

### `injuries.py`
NHL injury status from ESPN's public (unofficial, undocumented) injuries feed — one league-wide call, all 32 teams, no per-team looping needed. Writes to `player_injuries`. Independent of every other pipeline stage; runs right after `nhl_stats` so player matching sees a fresh `players` table.

**Why ESPN, not the NHL API:** the NHL's own API has no injuries/scratches endpoint at all — confirmed via both the community-documented endpoint references and direct inspection of live `api-web.nhle.com` responses (landing/boxscore/right-rail carry none of this). ESPN's site API does, at the same "stable but unofficial" tier as MoneyPuck's CSVs and HockeyTech (AHL/ECHL/PWHL), both already depended on elsewhere in this pipeline.

**Hard-won API quirk:** ESPN's endpoint returns a 403 for a custom `User-Agent` header specifically (confirmed live: this module's own honest identifying string, `EyeWall-Analytics/1.0 (eyewallanalytics.com)`, gets blocked; `requests`' own default `python-requests/2.x` UA does not) — an ESPN-side anti-scraping heuristic on this particular undocumented endpoint, not a general Python-vs-curl thing (curl's own default UA also passes fine). `injuries.py` deliberately sends no custom UA at all; don't "fix" that by adding one back without verifying against a live 200 first.

**Player matching:** ESPN has no ID shared with this app's `players` table (NHL's own numeric `player_id`), so matching is by normalized name (accents/apostrophes/case stripped), scoped to the team ESPN says the player is on — scoping to one team's ~30-40 players makes name collisions a non-issue in practice. A miss still gets a row written (`player_id=null`, raw name kept, logged as unmatched) rather than being dropped — confirmed live (2026-09-11) that most misses are genuinely `players.team IS NULL` rows (offseason free agents/unsigned players as of that roster snapshot, e.g. Jake Bean, Adam Henrique, Evander Kane), not a matching bug.

**Empty-feed guard (2026-09-15):** ESPN's feed served 0 teams one night, where the night before had 86 rows across 27 teams (its per-team endpoints returned nothing either, so this was ESPN's side, not ours). `run()`'s delete-then-insert took that literally and wiped `player_injuries`, blanking every team's injury report in the app until the rows were restored from the previous day's `player_injury_history` snapshot. `run()` now compares what the feed returned against what's already stored: below `FEED_COLLAPSE_RATIO` (25%) of the stored rows, with at least `FEED_COLLAPSE_MIN_STORED` (20) rows to protect, it keeps the stored rows, writes no history snapshot for that day, and prints a `WARN`. Ordinary churn is nowhere near that (86 → 70 → 86 across that same week). An empty table is never protected — a first run still writes.

**Known data-quality caveat, confirmed live:** ESPN's feed can carry stale entries — one CAR player showed `status: "Out"` dated three months earlier (a since-healed injury from the prior season's playoffs, never cleared from the feed). `espn_updated_at` is carried through specifically so a consumer can judge staleness itself; this module doesn't filter on it — that's a display-layer decision, not an ingestion one.

**Injury details (2026-09):** each row also carries `injury_type` (body part/category — "Knee", "Upper Body", "Undisclosed"), `injury_side`, `injury_detail` ("Surgery", "Fracture"), and `return_date` (ESPN's estimated return), parsed from each ESPN entry's `details` object by `parse_details()`. ESPN's "Not Specified" placeholder is stored as `NULL`; "Undisclosed" is kept as real information. ESPN's `longComment` (a long third-party editorial blurb) is deliberately not stored.

**Daily history (2026-09):** `player_injuries` is wiped and reloaded every run, so each run also upserts a dated snapshot of the same rows into `player_injury_history`, keyed on `(snapshot_date, team, player_name)` — `snapshot_date` is the Eastern-time date of the run, and re-running on the same day overwrites that day's snapshot rather than duplicating it. This is the source for anything needing "who was hurt on day X" (man-games lost, WAR lost to injury, injury timelines).

Requires `docs/sql/session_player_injuries_table.sql` to be run in Supabase first (creates the table + RLS policy), then `docs/sql/session_injury_details_history.sql` (adds the detail columns + creates `player_injury_history`) — the latter **before** deploying the details/history version of `injuries.py`, since every insert now names the new columns.

### `scratches.py` (2026-09)
Persists every NHL game's scratches to `game_scratches`, one row per scratched player per game, from the NHL's own `gamecenter/{id}/right-rail` payload (`gameInfo.homeTeam/awayTeam.scratches` — the list `GameStatsPopup.jsx` already showed per game but nothing stored). Reuses `nhl_stats.fetch_right_rail()`. Confirmed present for regular-season and playoff games back to at least 2023-24; playoff lists run much longer (extra reserve players are carried), so consumers should split by `game_type`. **Preseason (`game_type` 1) is skipped entirely:** its "scratches" list is effectively the whole training-camp roster that didn't dress (~91 per game across the 104 games in the 2025-26 backfill, vs ~3 per team in the regular season), so it says nothing about lineup decisions. The 2025-26 preseason rows from the initial backfill were deleted (2026-09-12).

Each scratch is classified against `player_injury_history` (the latest snapshot on or before the game date, within `MAX_SNAPSHOT_LAG_DAYS` = 3): on that day's report → `injured` (or `suspended`), not on it → `healthy`, no snapshot close enough → `unknown` — never a guess. Every game before `player_injury_history` started (2026-09-12) is therefore `unknown`, so a historical backfill gives real scratch counts, just unclassified. Matching is by NHL `player_id` first, then `(team, normalized name)` for ESPN rows `injuries.py` couldn't match.

Incremental: only completed `game_log` games with no `game_scratches` rows yet are fetched (a game where nobody was scratched writes no rows and is re-checked nightly — rare enough not to warrant a separate marker). Runs right after `injuries` in `run.py`.

```bash
python scratches.py                              # current season, new games only
python scratches.py 20252026                     # backfill a season
python scratches.py --game 2025020500 --dry-run  # single game, no writes
```

Requires `docs/sql/session_game_scratches.sql` to be run in Supabase first (creates the table + RLS policy) — before this module is deployed, since the nightly `scratches` stage upserts into it.

### `transactions.py` (2026-09)
Ingests ESPN's NHL transactions feed (`site.api.espn.com/.../hockey/nhl/transactions` — unofficial, same tier and same no-custom-User-Agent quirk as `injuries.py`) into `nhl_transactions`. The NHL's own API has no transactions endpoint.

Feed facts, confirmed live: `season=` is a **calendar year**, paged at 1,000 (`pageCount` in the body); there is **no structured player data** — each entry is a date, a team, and free text; about 1 in 4 entries bundles several moves; typos appear ("Singed", "PLaced", "Recaled"). Each entry is therefore stored whole and tagged with keyword `categories` (trade, waivers, injury, signing, recall, assignment, release, suspension, staff) over the full text, with one `primary_category` by priority (trade > release > suspension > staff > signing > waivers > injury > recall > assignment, else `other`). Sentence-splitting was rejected: it breaks on "St. Louis", "J.J Moser", "Sault Ste. Marie". 2,866 of 2,873 usable 2025-26 entries match a category (7 fall to `other`; one empty entry is skipped).

`counterparties` lists other NHL teams named in trade/waiver entries (full name, nickname, or a unique city — "New York" never matches on city alone), after stripping AHL-affiliate mentions like "from Chicago (AHL)" so a Carolina recall doesn't tag the Blackhawks. Each side of a trade is its own ESPN entry; pairing them is left to the Worker. Measured on 2025-26: about three quarters of trade entries (204 of 267) have their other half on the same day, and nearly every unpaired one simply has no other half in ESPN's feed.

Nightly it re-fetches the whole current calendar year (a few requests) and upserts on `dedupe_key` (sha1 of date + ESPN team id + text); in January it also re-fetches the prior year. `season` is the NHL season by the July 1 league-year boundary.

ESPN's feed goes back to at least 2015 (backfilled 2026-09: 13,477 entries for 2015–2024, 852 of them trades). ESPN's `/teams` only lists current franchises, so `HISTORICAL_TEAMS` adds Arizona (ESPN id 24, stored as `ARI` — the tri-code the NHL's draft records use); before that, every Arizona entry was skipped and other teams' trades with Arizona had no counterparty.

```bash
python transactions.py              # current calendar year
python transactions.py 2025 2026    # backfill calendar years
python transactions.py --dry-run
```

Requires `docs/sql/session_nhl_transactions.sql` to be run in Supabase first (creates the table + RLS policy).

**Known ESPN gaps (measured 2026-11-06):** the feed leaves out whole trades (Kane and Ekholm, Feb 2023; Guentzel and Lindholm, 2024; Nelson, 2025; most July trades every year), and the dates it gives for entries it dates **2021-01-01 to 2024-06-19** run early, 5 days nearly always (`ESPN_EARLY_DATES`; every kind of entry, not only trades). Both come from ESPN's API. `wiki_trades.py` (next) fills and corrects them.

### `wiki_trades.py` (2026-11)
Reads Wikipedia's per-season "NHL transactions" lists (`<YYYY>–<YY> NHL transactions`, 2014-15 on, MediaWiki API wikitext, one request per page a second apart with a descriptive User-Agent) and writes into `nhl_transactions`, so the Transactions feed and `trade_trees.py` get the trades without a separate path. Each Wikipedia trade row is a date, both teams' received assets, and a citation (usually the NHL.com or team story); only cited rows are used (4 of 1,548 aren't). Per row:
- **Matched to ESPN** (same two teams, ESPN's date 10 days before to 3 after, a player's last name with one-letter typos allowed, or the same pick rounds): if the dates differ, the ESPN row's `tx_date`/`season` are corrected, `date_status = 'corrected'`, `source_url` = the citation; `espn_date` keeps ESPN's.
- **Not in ESPN**: one row per missing team side, `source = 'wikipedia'`, a plain description written from the row ("Acquired Patrick Kane from the Chicago Blackhawks for Vili Saarijarvi."), and the assets as data in `assets` (with `trade_key` / `partner_tx_id`, which `trade_trees.py` pairs on exactly).
- Every other ESPN row in `ESPN_EARLY_DATES` gets `date_status = 'espn_early'` (shown as unconfirmed in the app); no date is moved by a blanket offset.

Measured on the 2026-11-06 data (projected with `scripts/backtest/trade_data_coverage.py`'s own `season_report`): 1,866 team sides added, 372 ESPN dates corrected (345 inside the early window: 335 by 5 days, 10 by 4), 6,713 rows flagged `espn_early`; trades 965 → ~1,564, trades with both halves 259 → ~1,526; §0 recall (NHL multi-team players with a trade row) 21–82% → 74–87% for every completed season. Most of what's left is waiver claims (135 of ~171 players across 2015-16..2025-26), which Wikipedia lists separately and this doesn't ingest.

Every run re-reads every season (~13 requests, ~15 s): corrections survive `transactions.py` re-upserting ESPN's dates, and a row Wikipedia drops is deleted here.

```bash
python wiki_trades.py
python wiki_trades.py --dry-run
```

Run order: after `transactions`, before `trade_trees`. Requires `docs/sql/session_nhl_transactions_sources.sql` (adds `source`, `source_url`, `date_status`, `assets` to `nhl_transactions` and `date_status`, `source_url` to `trades`).

### `draft_history.py` (2026-09)
Every NHL draft pick since 1963 (13,152 as of 2026-09) from the NHL's own records API (`records.nhl.com/site/api/draft`) into `draft_pick_history`, including the chain of teams that owned each pick before it was used — the API's `teamPickHistory`. One request returns everything (`limit=-1`); `cayenneExp=draftYear>=N` narrows it. Distinct from the year-specific `draft_*_2026` tables `draft_ingest.py` maintains for draft day.

`pick_chain` (original owner first, drafting team last) is parsed from the two formats the API uses: dash chains (`NYR-VAN-PIT-PHI`, 2025 #12 — a team can appear twice when a pick comes back) and, for ~540 older picks, `NJD (from ATL)` / `NYI (from NYI)` (a team using its own pick). Anything else keeps the drafting team alone with the raw string in `history_raw`, and is logged. `times_traded` = chain length − 1. Tri-codes are kept as the API gives them, defunct franchises included (AFM, ATL, PHX, …). 43% of picks since 2015 changed hands at least once. `player_id` is null for ~790 mostly older picks.

Nightly it re-fetches the last 5 drafts (prospects get an NHL `playerId` after being drafted, which the records API fills in later) and upserts on `(draft_year, overall_pick)`.

```bash
python draft_history.py              # last 5 drafts
python draft_history.py --all        # every draft since 1963
python draft_history.py --since 2015
python draft_history.py --all --dry-run
```

Requires `docs/sql/session_draft_pick_history.sql` to be run in Supabase first (creates the table + RLS policy).

### `trade_parse.py` / `trade_trees.py` (2026-09)
Structured NHL trades and where every asset went next → `trades` + `trade_assets`, read by the Worker's `/trades/tree` route (tap a trade in the app's Transactions feed to see its tree). Built nightly from the stored `nhl_transactions` entries (ESPN free text — see `transactions.py` above — plus the rows `wiki_trades.py` adds, whose `assets` are used as-is instead of parsed).

**`trade_parse.py`** (pure, no I/O) turns one entry into trade clauses — `{partner, via, received, sent}` — and each asset list into players (name, position, rights), picks (year, round, conditional, ESPN's own pick number, original team), future considerations, cash, or `unknown` with its raw text (never guessed). Handles every form in the 2025-26 feed: "Acquired … from X in exchange for …", "Traded … to X", "Sent … in exchange for …", three-team trades, two trades in one entry, trades bundled with recalls, plural positions ("Ds A and B"), compound picks ("second and fourth-round picks in the 2027 and 2029 drafts", flagged `pairing_uncertain`), and ESPN's typos ("20206", "thrid", "Philadephia", "Acquire", a missing "from"). On the 267 stored trade entries: 282 clauses, 1 with no identifiable partner, 0 unrecognized assets, and 106 of 106 paired trades whose two halves agree on every player. The 2015–2024 backfill brought older phrasing — pick numbers before the noun or with no noun ("a 2015 third-round (No. 66)"), rounds sharing one "-round" ("their 2015 second- (No. 57), third- (No. 79) and seventh-round (No. 184) draft picks"), years spread across rounds, overall-only picks ("the 38th and 89th picks in this year's draft"), "Aquired"/"Received", several trades in one "Traded" sentence, and asides folded into the sentence ("and assigned him to Albany (AHL)", "as compensation for …"), which are dropped. On its 852 trade entries: 942 clauses, 11 with no partner, 74 of about 2,260 assets unrecognized (3%, labeled `unknown`), 615 of 786 picks resolved (143 not traced, 19 ambiguous, 9 not drafted yet).

**`trade_trees.py`** pairs each team's clause with its partner's within 2 days (same rule as the Worker's feed; each team's own "Acquired" list is what it got, falling back to the other side's "sent" list), then:
- resolves picks against `draft_pick_history`: the pick whose `pick_chain` hands it straight from the giver to the receiver in the stated year and round, or ESPN's pick number when given; several identical picks in one phrase resolve as a set when the candidates match their count. Otherwise `pick_note` says why: `future` (not drafted yet), `not_traced` (e.g. a conditional pick that was deferred or never conveyed), `several_possible`. On the stored trades: 104 resolved, 58 future, 11 not traced or ambiguous — about 90% of already-drafted picks.
- links every received player (by normalized name) or resolved pick to the next trade its new team sent it on in (`next_trade_id`) — the tree's edges.

`player_id` comes from `PlayerIndex`: the `players` table plus every NHL skater and goalie since 2014-15 (NHL stats API, `skater/summary` and `goalie/summary` per season, fetched each run; if that fails the stage falls back to `players` alone). Exact normalized name when it belongs to one player, else the one player with the same last name whose first name is a prefix of the other's ("Alex" / "Alexander Kerfoot"); ambiguous names stay null. 1,425 of 1,695 player mentions matched (2026-09; the rest are mostly AHL players and prospects), up from 807 with `players` alone. A later round of wording fixes (missing "for", team names inside asset lists, "and traded him to", waiver claims skipped — see `trade_parse.py`) cut unrecognized assets across all 2,762 to 44. Full rebuild each night: upserts on `trade_id` / `(trade_id, idx)`, deletes trades that no longer exist.

```bash
python trade_trees.py              # rebuild from every stored trade entry
python trade_trees.py --dry-run
```

Rows from `wiki_trades.py` pair as it recorded (`trade_key`, `partner_tx_id`), never by teams and dates alone. A side whose date is still `espn_early` may sit up to 6 days before its partner when pairing; the trade's `tx_date` comes from a sourced side, and `trades.date_status` is `espn_early` only when every side is. A conditional pick listed with alternatives resolves only within those years (`alt_years`).

Run order: after `transactions`, `wiki_trades` and `draft_history`. Requires `docs/sql/session_trade_trees.sql` to be run in Supabase first (creates both tables + RLS policies).

### `nhl_contracts.py` (2026-10)
Loads the open **nhl-contracts** dataset ([github.com/ehlersio/nhl-contracts](https://github.com/ehlersio/nhl-contracts), CC0) into Supabase: NHL player contracts (one row per contract), per-season cap hits and salary structure, no-trade/no-move clauses, and `gaps.json` (current roster players the dataset has no public figure for). The dataset is published on the repo's rolling GitHub release `contracts` (`releases/download/contracts/<file>.json`) and refreshed hourly by a Worker-dispatched workflow; this stage downloads `contracts.json`, `contract_seasons.json`, `clauses.json`, `gaps.json` and `timestamp.json` once a night. Tiers A–C are official sources (club release, NHL.com, ESPN wire); D (PuckPedia public posts, r/hockey quotes of insiders) and E (CapFriendly pages archived by the Internet Archive, to July 2024) are reported. Coverage of current rosters at launch: 92% of players have a contract row, 82% a cap hit, 63% per-season structure, 34% clauses.

**Skip when unchanged:** `nhl_contracts_loads` keeps one row per successful load; the stage fetches only `timestamp.json` and stops when its `updated_at` and the current season both match the latest row (a season rollover on July 1 reloads an unchanged dataset, because `is_current`/`years_left` move). `--force` overrides.

**Tables** (`docs/sql/2026-10-23_nhl_contracts.sql`):
- `nhl_contracts` — one row per `contract_key` with every dataset column, plus `is_current` (the span contains the season containing today, July 1 boundary), `years_left` (seasons after the current one; 0 once expired), `expiry_status` (the dataset's text as given), `expiry_type` (`UFA`/`RFA`: the stated status when it names one, else derived from the player's age on June 30 of the expiry year — 27 or older is UFA — when a birth date is known from the current rosters (`/roster/{team}/current`) or the `players` table) and `expiry_type_derived`. Only contracts with an NHL `player_id` are loaded (about half of the dataset's 6,980 rows; the rest are older contracts). `bought_out` and `end_season_signed` (2026-10-25, `docs/sql/2026-10-25_nhl_contracts_bought_out.sql`): on a bought-out contract the dataset's `end_season` is the last paid season, so `is_current` / `years_left` follow the paid span, and `end_season_signed` keeps the end it was signed to; the buyout charges are in `nhl_dead_cap`. Releases before the dataset added the columns load as `bought_out = false`, `end_season_signed = null`.
- `nhl_contract_seasons` — one row per `(contract_key, season)`: `cap_hit_usd`, `aav_usd`, base/signing bonus/performance bonus/total salary, minors salary, `one_way`, clause label. `player_id` and `team` are copied from the contract so a team's cap hits per season can be summed without a join.
- `nhl_contract_clauses` — one row per `(contract_key, kind, season_from)`: `NMC` / `NTC` / `M-NTC` / `M-NMC`, `season_from`/`season_to`, `list_size`/`list_type` for modified clauses.
- `nhl_contract_clause_status` (2026-11-07, `docs/sql/2026-11-07_nhl_contract_clause_status.sql`) — `clause_status.json`: one row per `(contract_key, season)` saying whether a clause is in effect: `clause`, `none` (basis `stated`, `capfriendly_2024` or `ineligible`), `none_likely` (a PuckPedia breakdown that names no clause) or `unknown`. The pipeline adds `ineligible`: a player under 25 on the June 30 before the season can't have a clause in effect (CBA 11.8, UFA years only; accrued seasons start at 18), which replaces `unknown` / `none_likely` but never a stated clause. A release without `clause_status.json` leaves the table as it was.
- `nhl_contract_gaps` — `gaps.json`: `gap` = `no_contract` / `no_money` / `no_structure`, with the dataset's latest matching ESPN / NHL.com / PuckPedia text as hints. A closed gap disappears on the next load.
- `nhl_cap_limits` — `season`, `cap_ceiling`, `cap_floor`, `min_salary`, only for seasons the NHL has announced (2026-27: $104M / $76.9M / $850K; 2027-28: $113.5M / $83.9M / $900K, the NHL/NHLPA's January 2025 payroll range, subject to minor adjustment when that season's cap is set). Add a season to `CAP_LIMITS` when published; later seasons are not projected. Every run writes `CAP_LIMITS`, skipped runs included.
- `nhl_dead_cap` (2026-10-25, `docs/sql/2026-10-25_nhl_dead_cap.sql`) — `dead_cap.json`: one row per `(team, kind, player_key, season)` cap charge that is not a roster contract: `retained` salary on a traded player (with `pct` and the acquiring `counterparty` when the source names it) or a `buyout` charge, from PuckPedia's trade and buyout posts (tier D) and the archived CapFriendly team pages (tier E, every charge running in July 2024 with its remaining schedule). `player_key` is the NHL id as text or the dataset's normalized name, so a row without an id upserts onto itself. Rows the dataset could not attribute to a team are not loaded. A release without `dead_cap.json` leaves the table as it was.
- `nhl_ltir` (2026-11-08, `docs/sql/2026-11-08_nhl_ltir.sql`) — `ltir.json`: one row per long-term injured reserve stint, keyed `(player_key, team, first_seen)`, joined upstream from ESPN's injury list (`IR-LT`), ESPN's transaction wire and PuckPedia's LTIR posts: `active`, `since` (the placement date when a source states it), `until`, `stated_relief_usd` / `stated_at` / `stated_source` (the relief PuckPedia stated, as written; one post placing two players states one figure for both, so sum a team's relief once per `stated_source`), `sources`, `conflicts` (`espn_not_listed`, `espn_status:IR`, `team:A|B`) and `flags`. History back to 2016 is kept; stints without an NHL id are kept by name (`player_key` like `nhl_dead_cap`). A release without `ltir.json` leaves the table as it was.
- `nhl_contracts_loads` — the load log (counts, `dataset_updated_at`, `season`).

Every row carries `dataset_updated_at`; after a load, rows in the dataset tables with an older stamp are deleted, so the tables mirror the release (a contract the dataset re-merges under a new key does not linger). Upserts: `contract_key` / `(contract_key, season)` / `(contract_key, kind, season_from)` (a `NULLS NOT DISTINCT` constraint, since some tier-D clauses have no seasons) / `player_id`.

**Dataset quirks handled** (2026-10-23): `contract_key` is not unique in `contracts.json` (54 keys appear twice — franchise relocations ARI/UTA, or a PTO and the standard deal that followed in the same month); the fuller row wins (money known, then more sources, then better tier, then later signing date). A few rows say `UTAH`; stored as `UTA`. The clause key has 14 duplicates; the fuller row wins. **Not handled:** the same contract can appear under two keys (one by NHL id, one by normalized name) when the dataset could not join a name-only source — e.g. Jaccob Slavin's 2024 extension is both `8476958|CAR|2024-07` (tier B, from the club) and `jaccob slavin|CAR|2024-07` (tier E, archived CapFriendly) with slightly different figures. Both rows are stored; a reader should expect more than one `is_current` row per player and prefer the better `best_tier`. That merge belongs upstream.

**Cap space is not computable exactly from these tables:** `nhl_dead_cap` doesn't hold every charge, bonus overages and recapture aren't in the dataset, coverage is partial (`nhl_contract_gaps` says who is missing), and LTIR relief is the player's cap hit minus the team's space when he was placed, which nothing here records. Show ceiling − roster cap hit − dead cap as an estimate before LTIR, with the LTIR cap hits beside it as an upper bound on relief, never added in.

```bash
python nhl_contracts.py            # load if the dataset changed since the last load
python nhl_contracts.py --force    # reload regardless
python nhl_contracts.py --dry-run  # fetch, map, print counts; write nothing
```

Requires `docs/sql/2026-10-23_nhl_contracts.sql` to be run in Supabase first (six tables + RLS policies). Until then the nightly `nhl_contracts` stage fails on its first upsert and is recorded by `run.py`'s stage isolation; nothing else is affected.

### `playoff_odds.py` (2026-09)
NHL playoff odds by simulating the rest of the regular season (default 10,000 times) → `playoff_odds` (one row per team per nightly run, history kept) and `playoff_odds_game_impacts`. Runs right after `playoff_race` in `run.py`.

**Model:** every remaining regular-season game from the live schedule (gameType 2, not yet OFF/FINAL — 1,344 games for 2026-27's 84-game season) is simulated with `elo.expected_prob()` on the two teams' current `team_elo_ratings`, plus `elo.HOME_ADVANTAGE` unless the schedule marks the game neutral-site. 22.1% of games go past regulation (loser gets a point) — pooled from `game_log` regular seasons 2023-24 through 2025-26 (20.9% / 20.7% / 24.8% by season; the backtest barely moves across that range). **Rating uncertainty:** each simulated season shifts every team's rating by its own random N(0, sd) amount for the whole season, with sd = `RATING_SD_PRESEASON` · √(`RATING_SD_HALF_GAMES` / (`RATING_SD_HALF_GAMES` + average games played)) — 50 Elo points preseason, ~36 by Jan 1, ~32 by Mar 1 (tuned with `backtest_playoff_odds.py --tune`). Without it, fixed ratings made the odds overconfident. Seeding: top 3 in each division, then the 2 best remaining teams per conference; ties broken by points, then regulation wins, then wins, then random (head-to-head and later NHL tiebreakers aren't modeled). Divisions/conferences come from the season's `team_seasons` rows, falling back to the prior season's alignment until current rows exist. Per team: `playoff_pct`, `division_pct`, `proj_points` with a 10th–90th percentile range.

**Explaining each day's change:** each run also stores every team's odds under each result of every game on the next game-day (`playoff_odds_game_impacts`) — that one game flipped in every simulated season, everything else unchanged, so a game that can't affect a team (e.g. one in the other conference) shows exactly no change instead of sampling noise. The next run looks up those games' results and writes `change` on each team's row: `{prev_run_date, prev_pct, delta, contributions: [{game_id, home, away, winner, delta}], residual}`, where each contribution is (odds given the actual result) − (previous odds). The team's own games plus any other game worth ≥ 0.5 points are listed; `residual` is what the played games don't explain (rating changes, games further out, simulation noise).

**Backtest** (`backtest_playoff_odds.py` → `docs/playoff_odds_backtest_results.md`, read-only; `--tune` grid-searches the rating uncertainty): 2023-24 through 2025-26, four snapshots each — preseason (day before opening night, every team at 0 points; the standings endpoint returns no teams before a season starts), Nov 15, Jan 1, Mar 1 — with standings from the NHL's standings-by-date endpoint, Elo replayed to each date, scored against the 16 teams that actually made the playoffs. Overall Brier **0.161** with rating uncertainty vs **0.165** with fixed ratings vs **0.224** for a "currently holds a playoff spot" baseline (0.5 for everyone preseason). **Preseason odds are weak:** 0.251 / 0.211 / 0.258 across the three preseasons, where a flat 50% scores 0.250 — last season's ratings (even regressed) say little about who makes the playoffs. From Nov 15 on the model is clearly useful (0.08–0.22 vs 0.13–0.38 baseline). Consumers should label early-season odds as low-confidence, or show them only after ~10 games.

```bash
python playoff_odds.py                       # current season, 10,000 sims
python playoff_odds.py --sims 2000 --seed 42 --dry-run
python backtest_playoff_odds.py --sims 5000  # writes docs/playoff_odds_backtest_results.md
```

Requires `docs/sql/session_playoff_odds.sql` to be run in Supabase first (creates both tables + RLS policies). A `--dry-run` works without it (skips the change explanation); a real run fails loudly.

### `injury_impact.py` (2026-09)

Man-games and WAR each team has lost to injury this season → `injury_games_lost` (one row per player per missed game) and `team_injury_impact` (one row per team-season: `games_played`, `man_games_lost`, `war_lost`, `players_injured`, league ranks `rank_man_games`/`rank_war_lost` where 1 = most lost, and a `players` breakdown). Runs right after `moneypuck` in `run.py`.

**A man-game lost:** for a completed regular-season game, a player on his team's injury report that day — the latest `player_injury_history` snapshot on or before the game date, within 3 days (same rule as `scratches.py`) — as day-to-day, out, or injured-reserve, who has no `shift_events` rows in that game (didn't dress). Day-to-day players who played aren't counted; suspensions never are. An ESPN entry `injuries.py` couldn't match to an NHL id can't be checked against shifts, so it counts only when listed out / IR. **WAR lost:** each missed game carries the player's WAR per game — `player_seasons.war` (moneypuck's season total) pooled over this regular season and last, ÷ games played, when that's ≥ 20 games; a team's WAR lost sums the positive rates (losing a below-replacement player isn't a loss here). Goalies have no WAR (`goalie_seasons` has GSAx), so they count in man-games only.

**Coverage:** `player_injury_history` starts 2026-09-12, so this fills from the 2026-27 regular season on — games with no snapshot close enough are skipped, never guessed, and there's no earlier injury data to backfill. Injuries a team never discloses to ESPN's report can't be seen. Each night recomputes the last 7 days of games (shift data that lands late, report corrections — a game whose shifts aren't loaded yet waits for the next night), removes rows that no longer hold, then rebuilds every team's summary from `injury_games_lost`.

```bash
python injury_impact.py                     # current season, last 7 days
python injury_impact.py --full              # current season, every game
python injury_impact.py 20262027 --full --dry-run
```

Requires `docs/sql/session_injury_impact.sql` to be run in Supabase first (creates both tables + RLS policies).

### `goalie_starts.py` / `starting_goalie.py` (2026-09)

**`goalie_starts.py`** → `goalie_game_starts`: every goalie who dressed in every regular-season and playoff game, from the NHL's own gamecenter boxscore (`playerByGameStats.{home,away}Team.goalies[]` — `starter` flag, TOI, decision). The `starter` flag is the NHL's, present back to 2023-24; it matches the most-TOI goalie in 96.9% of team-games (the rest are pulled starters, correctly still flagged). If a team's goalies ever come back with no starter flagged, the most-TOI goalie is marked (counted in the run summary). Preseason skipped. Incremental: games in `game_log` with no rows yet. Runs right after `scratches` in `run.py`.

**`starting_goalie.py`** → `goalie_start_probs`: for every team's **next** regular-season game (only the next — the one after depends on who starts this one) once it's within 2 days, the probability each candidate goalie starts, summing to 1 per team per game. Candidates are the goalies on the team's live NHL roster (api-web `/roster/{team}/current`), minus anyone listed out / injured-reserve on the latest injury snapshot (within 3 days). Until 2026-10 they came from `players.team`, which `nhl_stats.py` never clears: goalies sent to the AHL and camp invitees kept their NHL team, so 28 of 32 teams were skipped as "more than 3 goalies" and the rest gave AHL goalies a share (MTL: Jacob Fowler 38%). A team whose roster can't be fetched is skipped (named in the run summary), never filled from `players.team`. If a team lists more than 3 healthy goalies, the 3 with the largest share of its last 10 starts (then the most recent start) are the candidates, since the model was fit on the 2–3 who dressed. Games more than 2 days out aren't predicted; a day-to-day goalie stays a candidate with his status recorded in `factors` (the model has never seen injury data, so it isn't allowed to guess). The NHL publishes no probable starters, so this is a model of each team's own pattern. Features (`goalie_model.py`, from `goalie_game_starts` this season and last): share of the team's last 10 starts, started the previous game, back-to-back after starting / not starting it, days since his last start, no start in the last 20 games — a conditional logit over the candidates. Each game's rows are rewritten nightly until it's played, so what's left is the morning-of prediction, scoreable against `goalie_game_starts`. Plain probabilities — no betting framing. Runs right after `goalie_starts`.

**Backtest** (`backtest_starting_goalie.py` → `docs/starting_goalie_backtest_results.md`, read-only): 7,837 team-game choices across 2023-24 to 2025-26, forward-chaining (each test season scored by a model fit only on earlier seasons). The model picks the starter **74.9%** (2024-25) / **72.8%** (2025-26) of the time vs 56.7% / 57.6% for "last game's starter starts again" and 64.8% / 62.9% for "share of the last 10"; **91–93% on back-to-backs**; pooled log loss 0.535 vs 0.685 / 0.680. Probabilities are well calibrated (candidates given 56% started 60% of the time, 84% → 85%, 96% → 96%) — with `goalie_model.fit`'s L2 at 0.001; at 0.01 every probability was squeezed toward 50/50 (55% → 64% actual). League-wide, the previous game's starter repeats only ~42% of the time (tandems and rotations), which is why the fitted weight on "started last" is negative once recent share is known. Production weights (`starting_goalie.WEIGHTS`) are the fit on all three seasons.

```bash
python goalie_starts.py                    # current season, new games only
python goalie_starts.py 20232024           # backfill a season
python starting_goalie.py --dry-run        # every team's next game, no writes
python backtest_starting_goalie.py         # writes docs/starting_goalie_backtest_results.md
```

Requires `docs/sql/session_starting_goalie.sql` to be run in Supabase first (creates both tables + RLS policies).

### `win_probs.py` / `prediction_scorecard.py` (2026-09)

The public prediction scorecard: how the app's published predictions have actually done.

**`win_probs.py`** → `game_win_probs`: each morning, the pre-game Elo win probability for every regular-season/playoff game today and tomorrow that hasn't started — the same model and inputs as the Worker's `/prediction/analyze` and the game preview's win bar (`team_elo_ratings`, refreshed by `elo_ratings` right before this stage, and `playoff_odds.home_win_prob()`: `elo.expected_prob()` with home advantage unless the schedule marks the game neutral-site). A game's row is rewritten each run until it starts, so what remains is the morning-of number; the scorecard only ever grades predictions published before puck drop. Runs right after `elo_ratings`.

**`prediction_scorecard.py`** → `prediction_scorecard` (one row per model × kind × period; read by the Worker's `/scorecard` route for the League page card). Three models:
- `game_winner` — `game_win_probs` vs `game_log` results; baseline "the home team wins".
- `starting_goalie` — `goalie_start_probs` (the morning-of rows) vs `goalie_game_starts` (the NHL's starter flag); a starter who wasn't a candidate counts as a miss at probability 0; baseline "last game's starter".
- `playoff_odds` — the season's first run and the first runs on/after Nov 15, Jan 1 and Mar 1 vs the teams that made the playoffs; `pending` until the full playoff field has played.

Each graded two ways: **`live`** (published before the fact, from 2026-27 on — rebuilt nightly, with the latest graded predictions in `recent`) and **`backtest`** (the model replayed on past seasons without seeing results ahead of time, labeled as a backtest, never as a track record — only computed with `--backtest`, since it replays three seasons and fetches past standings; the rows persist). Metrics: accuracy, Brier score, log loss, the baseline's accuracy/Brier, and calibration (predicted vs actual, 10 buckets). Plain probabilities — no betting framing. Runs after `playoff_odds` (and after `goalie_starts`, `nhl_stats`).

Backtest results (2026-09-13):

| Model | Period | n | Accuracy | Brier | Baseline |
|---|---|---|---|---|---|
| Game winner (Elo) | 2023-24 to 2025-26 | 3,936 games | 56.5% | 0.242 | home team wins: 54.2%, 0.248 |
| Starting goalie | 2024-25 to 2025-26 (each fit only on earlier seasons) | 5,246 team-games | 73.9% | 0.361 | last game's starter: 57.1%, 0.492 |
| Playoff odds | 2023-24 to 2025-26 | 384 team-snapshots | 71.6% | 0.162 | holds a playoff spot: 71.4%, 0.224 |

Playoff odds barely beat "currently holds a playoff spot" on yes/no accuracy — their value is in the probabilities themselves (Brier 0.162 vs 0.224), which the card should say plainly.

```bash
python win_probs.py --dry-run                    # games today and tomorrow
python prediction_scorecard.py --dry-run         # live rows only
python prediction_scorecard.py --backtest        # + write the three backtest rows
```

Requires `docs/sql/session_prediction_scorecard.sql` to be run in Supabase first (creates both tables + RLS policies).

### `social_posts.py` (2026-09)

Automatic posts to Instagram and the EyeWall Facebook Page (not X/Twitter: its API charges per post), run by `.github/workflows/social-posts.yml` (not `run.py`). Since 2026-10-15 the Worker dispatches each post at the times below, first run and backup alike, and the workflow's crons are a late fallback (see [Pipeline scheduling](#pipeline-scheduling-2026-10)):

| Post | When (UTC, backup an hour later) | Source |
|---|---|---|
| `rankings` -- 32-team power rankings, movement vs. a week earlier (2 slides) | Mon 15:00 | `power_rankings_narratives` |
| `winners` -- each game's projected winner + win probability | daily 15:30, skipped with no games | `game_win_probs` |
| `recap` -- last Mon-Sun graded: record, most confident hits and misses (up to 3 slides) | Mon 18:00 | `game_win_probs` vs `game_log` |
| `leaders` -- last Mon-Sun's top scorers and goalies, season points/goals/save % leaders, goals (saved) above expected (3 slides; the xG slide is dropped if MoneyPuck is unavailable) | Tue 17:00 | NHL stats API, MoneyPuck season CSVs |
| `pwhl-winners` -- each PWHL game's projected winner + win probability | daily 15:45, skipped with no PWHL games | `pwhl_game_win_probs` (`hockeytech_elo.py`) |
| `pwhl-recap` -- last Mon-Sun's PWHL projected winners graded (up to 3 slides) | Tue 20:00 | `pwhl_game_win_probs` vs `pwhl_game_log` |
| `minor-winners` -- one post, a slide each for the AHL and ECHL with every game's projected winner + win probability; a league with no games left today is left off, with neither nothing posts | daily 16:15 | `{ahl,echl}_game_win_probs` (`hockeytech_elo.py`), start times from HockeyTech's schedule |
| `minor-recap` -- one card for the AHL and ECHL: each league's projected winners graded for last Mon-Sun, most confident hit and miss, top scorer; a league with nothing graded is left off | Wed 17:00 | `{ahl,echl}_game_win_probs` vs `{league}_game_log`, `{league}_skater_game_box` |
| `minor-rankings` -- one post, the AHL's and ECHL's power rankings with each team's record and movement vs. the latest ranking a week or more earlier, two slides per league; a league not ranked yet is left off, with neither nothing posts | Mon 17:30 | `{ahl,echl}_power_rankings` (`hockeytech_power_rankings.py`), `{league}_team_seasons`, `{league}_game_log` |
| `pwhl-rankings` -- the same for the PWHL (1 slide) | Mon 19:30 | `pwhl_power_rankings`, `pwhl_team_seasons`, `pwhl_game_log` |
| `pwhl-leaders` -- last Mon-Sun's top scorers and goalies, season points/goals/save % leaders, goals (saved) above expected from EyeWall's PWHL xG model (3 slides; the xG slide is skipped until both sides have data) | Thu 17:00 | `pwhl_skater_game_box`, `pwhl_goalie_game_box`, `pwhl_player_seasons`, `pwhl_goalie_seasons` |
| `minor-leaders` -- `pwhl-leaders` for the AHL and ECHL in one post: each league's week, season and goals (saved) above expected slides (up to 3 per league; the xG slide is skipped until both sides have data); a league with no regular-season games that week is left off, with neither nothing posts | Thu 21:00 | `{ahl,echl}_skater_game_box`, `_goalie_game_box`, `_player_seasons`, `_goalie_seasons`, `_player_xg`, `_goalie_percentiles` |
| `milk-carton` -- the NHL player with last Mon-Sun's roughest week on a "MISSING" milk carton with his headshot, plus up to two more only in a genuinely bad week (see below) | Mon 21:00 | NHL stats API (skater summary/realtime/penalties, goalie summary), MoneyPuck goalie game-by-game, NHL headshots |
| `goal-of-week` -- one goal from last Mon-Sun as a ~15 s Instagram Reel / Facebook Page video, redrawn from NHL player and puck tracking (see below) | Fri 17:00 | NHL game center (`landing`), each goal's tracking replay (`pptReplayUrl`), play-by-play for the still-card fallback |
| `trends` -- NHL Team Trends: 5v5 control (xGF% with CF%), luck check (5v5 goal share minus xGF%), special teams (PP% + PK%), discipline (penalties drawn minus taken per game), movers (last-10 xGF% vs season, once every team has 20 GP); up to 5 slides, top/bottom 5 each | Fri 15:00 | `game_xg` (MoneyPuck 5v5 xG), `shot_events` (5v5 attempts and goals, situation 1551), `game_log` (PP/PK, play-by-play penalty counts) |
| `pwhl-trends` -- the PWHL version: shot control and luck from EyeWall's PWHL xG model (all situations), special teams, power plays minus times shorthanded, movers; every team on each slide | Fri 20:00 | `pwhl_shot_events` + `hockeytech_shot_xg.shot_xg`, `pwhl_game_log`, `pwhl_team_seasons` |
| `minor-trends` -- AHL and ECHL special teams and power plays minus times shorthanded (the team stats those leagues store); a league under the gate is left off | Fri 22:00 | `{ahl,echl}_team_seasons`, `{league}_game_log` |
| `cherry-picked` -- Cherry Picked Stats: up to 6 true, surprising facts about Mon-Sat, one per slide, each naming its sample, rotating week to week (see below) | Sun 15:00 | `game_log` + `shot_events` (NHL, history from 2022-23), `{pwhl,ahl,echl}_game_log` / `_shot_events` / `_skater_game_box`, `social_post_facts` |

The `pwhl-*` and `minor-*` posts other than the Team Trends ones live in `social_posts_leagues.py`, which reuses `social_posts.py`'s cards, captions and publishing; the workflow routes each kind to the right script. PWHL cards use PWHL team colors (copied from eyewall-analytics' `pwhlConfig.js`); AHL/ECHL cards show team codes (the pipeline stores no names) in the colors copied from eyewall-poller's `LA_TEAM_COLORS` (`src/liveActivity.js`, keep in sync). `minor-winners` exits 1 when either league has games today but no probabilities logged, or rows not written today, so the backup run posts both leagues once the nightlies are in. `pwhl-rankings` and `minor-rankings` post each league's latest ranking from the last 6 days. `hockeytech_power_rankings.py` writes nothing until every team has 3 games, so until then the league is left off (exit 0). It also re-ranks only on a night after games, so a league with no games since its latest ranking posts that one. A game dated on or after the latest ranking with no newer one (the nightly hasn't run), or fewer teams ranked than the season's `{league}_team_seasons` has, exits 1, and the backup posts every league once it's in.

`pwhl-leaders` and `minor-leaders` share one body (`league_leaders()`). Week leaders come from the box scores, so they stop at Sunday; season leaders come from `{league}_player_seasons`/`_goalie_seasons`, HockeyTech's running totals, so they're labelled "Through" the season's last final on or before the run date; on a past-date dry run that label is earlier than the totals, which are today's. A traded player's per-team rows are added up under their current team. Season save % qualifies at 30% of the busiest goalie's games (at least 2): AHL/ECHL from summed saves and shots against, PWHL from its table's `sv_pct` (its `shots_against` isn't populated). Goals above expected is goals minus xG from EyeWall's model of that league (`pwhl_player_seasons.xg_for`, `{ahl,echl}_player_xg`); goals saved above expected is `pwhl_goalie_seasons.gsax` / `{ahl,echl}_goalie_percentiles.gsax`, whose pool needs a few games, so the slide shows up a couple of weeks into a season. The AHL/ECHL season is the one the week's games belong to.

`trends`, `pwhl-trends` and `minor-trends` live in `team_trends.py` (2026-10, same reuse). Nothing posts until every team in the league has 10 games (exit 0 with a log line before that), or in a week without games. NHL slides cover games through Thursday, from game-level tables, so the numbers can be cut at a date: xGF% is summed `game_xg` 5v5 xG (never averaged per game), CF% and 5v5 goals come from `shot_events` at situation 1551, PP% and PK% from summed `game_log` chances, and discipline from each team's play-by-play penalty count against its opponent's in the same game. There's no stored team PIM, so discipline is penalties drawn minus taken rather than PIM. MoneyPuck often hasn't published the night's games when the nightly runs, so if only the last two days' games lack `game_xg` the card stops at the last fully covered day and says so ("through Wed"); an older gap, or a finished game missing from `game_log`, exits 1. Shown differences and sums are taken from the rounded figures on the card, so every row adds up as printed. PWHL xG applies `hockeytech_shot_xg.shot_xg` (EyeWall's PWHL model) to every located attempt, all situations, because PWHL's feed has no reliable strength state for every attempt; goal share leaves out the shootout's deciding goal. PWHL/AHL/ECHL special teams and discipline come from `{league}_team_seasons` totals, which can't be cut at a date: when the season has finals after the post's cutoff (a past-date dry run) those slides are left off, and when their games-played disagree with the game log the run exits 1. AHL/ECHL teams show as codes, since no names are stored.

`cherry-picked` lives in `cherry_picked.py` (2026-10). Every fact is a fixed sentence filled from numbers computed from the tables; nothing is AI-written. Each names its sample ("Dec 30 – Jan 17 · 10 games", "2025-26 regular season through Sat, Jan 17"), and comparisons against the league ("the rest of the NHL wins 50% of the time when outshot") are computed from the same games. Generators: active team streaks (wins, points, winless, scoring first); NHL win streaks that are the team's or league's longest in 180+ days, against every single-season streak in `game_log` since 2022-23 (a team that joined later, like Utah, only claims "since" its own first season); "the only team" conditions, counting every team including any without games; record when outshot / outshooting / allowing or scoring the first goal, against the rest of the league; the most wins trailing after two, losses leading after two, and wins after trailing by two (no ties for "the most"); the biggest one-period goal differential, and runs without allowing a goal in a period; and players, with goal and point streaks, shooting percentage (6+ goals, 30%+), and NHL power-play goals beyond whole teams' totals. Each has a minimum sample, and only teams or players who played that week count; a streak must still be alive on Saturday. Goal events must add up to every final score (shootout winners one more), or that league's goal-based facts are turned off for the run (a data defect a retry won't fix); a week game with no goal events or shots at all hasn't been ingested yet and exits 1. NHL strength comes from `situationCode` with a pulled goalie's extra attacker not counted; across 2025-26 that matched `game_log.pp_goals` in all 2,624 team-games. Power-play facts need every goal's strength known. NHL point streaks need assists on goal events, which `shot_events` only has from 2026-27, and never print a total, since assists can lag. HockeyTech shots on goal come from box-score totals, not shot events, which miss a shot or two in a few dozen games a season. NHL player streaks read "in each of the team's last N games". Facts never use pronouns. Rotation: `social_post_facts` records every posted fact. A fact key posted in the last 28 days is skipped, and categories go least-recently-used first, one per category per league: up to 4 NHL, then 1 each for PWHL, AHL and ECHL, 6 in all. With fewer qualifying facts, fewer post, never filler; none exits 0. Saturday's finished NHL games missing from `game_log`, or a HockeyTech game dated Saturday not Final, exits 1. Requires `docs/sql/2026-10-09_social_post_facts.sql`: until it's run, a real run exits 1 (dry runs work without it).

`milk-carton` lives in `milk_carton.py` (same reuse). Skaters (3+ GP, 14+ min a game) score giveaways minus takeaways, plus 2 x penalties taken beyond those drawn, minus plus/minus, minus 2 x points, per 3 games. Goalies (2+ starts) score minus GSAx (MoneyPuck flurry-adjusted), plus 2 per start pulled early (out before 40:00 having allowed 3+, so an injury exit doesn't count), plus half their rebounds above expected. Each position is measured against its own cutoff, the worst 0.5% of its weeks in 2025-26 (forwards 9.0, defensemen 12.0, goalies 9.65), because a defenseman's minutes pile up giveaways and minuses a forward's don't. The highest score/cutoff headlines every week. Up to two more cartons are added only at 15% past a cutoff. Over 2025-26 that meant 16 forward, 8 defense and 2 goalie headliners, and a second carton in 3 of 26 weeks. Regular season only; a week without games exits 0. A goalie MoneyPuck hasn't caught up on sits the week out, and a missing headshot falls back to a silhouette.

`goal-of-week` lives in `goal_of_week.py` (added 2026-09). Only goals that decided or tied a game late are eligible: overtime goals, and go-ahead or tying goals in the last 5 minutes of the 3rd, never into an empty net. Among those it picks the goal whose puck travelled furthest in the 6 seconds before it went in, measured from the tracking replay (sampled every half second, so jitter doesn't pad a puck that sat still). Two 2025-26 weeks checked against real data had 23 and 12 eligible goals, every replay fetchable, and picked Brady Tkachuk (198 ft) and Alex Laferriere's go-ahead goal at 17:50 of the 3rd (230 ft). Which frame is the goal comes from the tracking itself (the puck entering the net from in front, or reappearing past the goal line after tracking lost it on the shot); checked against 40 goals' play-by-play shot spots, the tracked puck passes within 5 ft of the spot just before the detected goal frame in 37, and the other three are deflections or a shot the tracking lost. Tracking coordinates are inches from a corner; in play-by-play terms x ft = x/12 - 100 and y ft = 42.5 - y/12. The replay is every skater's and the puck's position at 10 Hz, in inches on a 200 x 85 ft rink, from the undocumented endpoint behind NHL.com's goal visualizer. It returns 403 unless the request carries a browser User-Agent, so it can disappear without notice. The clip is 1080x1920 at 30 fps (tracking interpolated), H.264 plus a silent AAC track, encoded by ffmpeg (both workflows make sure it's installed). The rink is turned so the attacked net is at the top, the camera follows the puck, and the clip ends on a card with the score, assists and the puck's path. If no eligible goal's replay can be fetched, the week falls back to a still 1080x1350 card instead: the goal is chosen by game situation alone (overtime winner, then the latest go-ahead goal, then the latest tying goal), drawn at its play-by-play shot location, and posted as an image. Regular season and playoffs; a week without games exits 0.

`--game <id> --event <id>` render one named goal instead of the week's pick, for the website's landing page and ad-hoc posts: the game's `landing` feed, that goal's tracking replay, and the same drawing code, header, footer, closing card and rush measurement as the weekly clip. It only writes an MP4 (`social_out/goal-<game>-<event>.mp4`, or `--out <file.mp4>`), never uploads or posts (it implies `--dry-run`) and needs no Supabase credentials. It exits 1 with a clear message when the game has no goal with that event id (the game's goal event ids are listed), when the goal has no tracking replay (`pptReplayUrl`), or when the replay can't be fetched. `--landscape` draws the same clip 1920x1080: the rink a quarter turn clockwise so the attacked net is on the right, the camera following the puck at the same scale and with the same ~121 ft of ice in view, and the header, legend and footer stacked in a column on the left (default name `goal-<game>-<event>-landscape.mp4`). `--landscape` and `--out` need `--game`/`--event`, and `--date` can't be combined with them; the weekly post is always portrait and unchanged. Event ids are the play-by-play `eventId`s (also in each goal of the game center feed).

`announce` lives in `announcements.py` (2026-11): one-off posts about the app itself, such as a new App Store version. Each campaign is a JSON file in `announcements/` with a list of posts, each with a slug, the ET day it goes out (`post_on`), one or more slides (kicker, title, subtitle and items of a bold head over text, or `"layout": "center"` for a quiet title-only card) and a caption per platform, written for that platform (no "link in bio" swap). `"app_line": false` leaves off the "Free iPhone app" line, for a post that shouldn't sell anything (Veterans Day). The daily run posts every announcement dated that day; nothing dated exits 0, so the schedule stays on between campaigns. The post key is `announce-<slug>`. It is the one post with no Worker slot: GitHub's own schedule (14:00 and 18:00 UTC, which runs hours late) is enough for posts that aren't tied to a game. A missed day goes out with a dispatch of `kind=announce` and `date=YYYY-MM-DD`. `tests/test_announcements.py` renders every checked-in slide, so a slide whose items don't fit fails CI. The first campaign is the 1.68.0 release (`announcements/2026-11-app-1.68.json`, Nov 6–12).

Cards are 1080x1350 JPEGs drawn with Pillow in the site's palette and Barlow fonts (`assets/fonts/`, OFL). They're uploaded to the public Supabase Storage bucket `social`, since both platforms fetch images by URL, and then published through the Graph API. An upload (image or video) that gets a Storage 5xx, a timeout or a dropped connection is retried twice, 10 seconds apart, before the run fails (2026-10-23: a bare 504 Gateway Time-out failed the winners post's first run); a 4xx fails at once. Instagram gets a single image or a carousel. Instagram's `media_publish` is retried for about a minute (12 tries, 5 seconds apart) when it answers "Media ID is not available" (code 9007, subcode 2207027) after the container already reported FINISHED, a known Meta race. Facebook gets a photo post, or several unpublished photo uploads attached to one feed post. Video (`goal-of-week`) goes through `ship_video()` the same way: the MP4 is uploaded to the same bucket, then published as an Instagram Reel (also shown on the profile grid, with the cover frame at the goal) and a Facebook Page video posted by URL to `graph-video.facebook.com`. Instagram transcodes a Reel before it can publish, so its container is polled for up to 10 minutes rather than 2. Every attempt is written to `social_posts`, one row per platform. A `(platform, post key)` pair (post key = `<kind>-<ET date>`) that's already published is never posted again. That makes the backup runs safe: if one platform failed, the backup retries only that one. A GitHub cron fallback run later the same day finds the post already published and exits ("Already published everywhere -- nothing to do"); one that starts after midnight ET would act as the next day, so the workflow skips it (see [Pipeline scheduling](#pipeline-scheduling-2026-10)). Facebook captions swap Instagram's "link in bio" for a real `eyewallanalytics.com` link.

Each post checks its data before it goes out. `rankings` needs all 32 teams ranked today. `winners` needs this morning's `game_win_probs` (the row the recap later grades) and leaves off games that have already started. `recap` needs graded games. Data that isn't ready exits 1, and the backup run tries again. A day with nothing to post (no games, offseason, or rankings not generated yet) exits 0.

One Facebook Login Page access token (`META_PAGE_TOKEN`) covers both platforms. Instagram posts go through the Business account linked to the Page. A Page token made from a long-lived user token doesn't expire, so nothing refreshes it, but Meta's data access on it does (about 90 days; renewed by re-authorising the app, next due 2026-12-17), and posting stops when it lapses. `check` reads both dates from Graph API `debug_token` and fails when either is under 14 days away; `meta-token-check.yml` runs it every Monday at 12:00 UTC and pushes an ops alert on failure (2026-10). The token needs `pages_show_list`, `pages_read_engagement`, `pages_manage_posts`, `instagram_basic` and `instagram_content_publish`.

The token never goes in a URL (2026-10, security audit finding 9): Graph GETs (the container poll, `check`) send it as an `Authorization: Bearer` header and POSTs in the form body, and errors are raised from the status code with Graph's own message, never `raise_for_status()`, whose text includes the URL. Any error printed or stored in `social_posts.error` also passes through `redact()`, which masks `access_token=`/`input_token=` values and the token itself.

```bash
python social_posts.py winners --dry-run                           # render to social_out/, no upload/post
python social_posts.py recap --dry-run --date 2026-10-19           # as if run that day (ET)
python social_posts.py leaders --dry-run --date 2026-04-14 --season 20252026  # a past week, real data
python social_posts_leagues.py pwhl-leaders --dry-run --date 2026-03-10 --season 8  # a past PWHL week
python social_posts_leagues.py minor-winners --dry-run                              # today's AHL + ECHL slides
python social_posts_leagues.py minor-leaders --dry-run --date 2026-03-12            # a past AHL + ECHL week
python social_posts_leagues.py minor-rankings --dry-run --date 2026-10-26           # a Monday's AHL + ECHL rankings
python social_posts_leagues.py pwhl-rankings --dry-run
python milk_carton.py milk-carton --dry-run --date 2026-04-13        # a past week's carton
python goal_of_week.py goal-of-week --dry-run --date 2026-01-16      # a past week's clip (needs ffmpeg)
python goal_of_week.py goal-of-week --game 2025021237 --event 1113                # one goal (Slavin's OT winner), 1080x1920, to social_out/
python goal_of_week.py goal-of-week --game 2025021237 --event 1113 --landscape --out hero.mp4  # 1920x1080
python team_trends.py trends --dry-run --date 2026-01-16 --season 20252026   # a past Friday's NHL Team Trends
python team_trends.py pwhl-trends --dry-run --date 2026-05-01 --season 8
python team_trends.py minor-trends --dry-run --date 2026-04-20 --ahl-season 90 --echl-season 73
python cherry_picked.py cherry-picked --dry-run --date 2026-01-18 --season 20252026 --pwhl-season 8 --ahl-season 90 --echl-season 73
python announcements.py announce --dry-run --date 2026-11-07     # the announcement dated that day
gh workflow run social-posts.yml -f kind=rankings -f dry_run=true  # images (or the video) come back as a run artifact
gh workflow run social-posts.yml -f kind=check                     # read-only: token, Page and Instagram link, publish permission, token/data-access expiry
gh workflow run meta-token-check.yml                                # the same check, as the weekly workflow runs it
```

Requires `docs/sql/session_social_posts.sql` to be run in Supabase first (the `social_posts` table + the `social` bucket), plus `docs/sql/2026-10-09_social_post_facts.sql` for `cherry-picked`, and GitHub secrets `META_PAGE_TOKEN`, `IG_USER_ID` and `FB_PAGE_ID`. A platform without its id isn't published to.

### `power_rankings.py`
32-team nightly rankings. 5 weighted normalized components + early-season roster WAR prior (tapers 15%→0% by game 20). AI narrative per team via `ai_client.py` (the EyeWall AI persona, `ai_persona.py`). Writes to `power_rankings_narratives` (history retained for movement arrows). Writes nothing until every team has 3 GP (`MIN_GAMES_TO_RANK`, 2026-09: at 0 GP the order came from row order and STL #1 went out as the weekly post).

**Formula:**

| Component | Weight | Source |
|-----------|--------|--------|
| Points % | 25% | `team_seasons` |
| L10 points % | 25% | `team_seasons.l10_*` (from `standings/now`, nhl_stats.py) |
| Goal diff/GP | 20% | `team_seasons` |
| 5v5 xGF% | 20% | `team_seasons.xgf_pct` |
| Special teams avg | 10% | `team_seasons` |
| Roster WAR | 0–15% (early season) | `player_seasons.war` |

**Roster WAR, current roster, early-season blend (2026-10):** the roster WAR score covers the players on each team's live NHL roster (`/roster/{team}/current`). For each team it adds up the top 18 skaters' WAR per game and the best goalie's GSAX per game. Each rate is `projected_rate()`: (this season's total + last season's rate × min(last season's GP, 20)) / max(this season's GP + min(last season's GP, 20), 20). From a player's 20th game, this season's rate stands alone, and games missing from a short record count at 0 (replacement level for WAR). If a team's roster can't be fetched, the score uses the players this season's rows file under that team. Until this change the score summed this season's WAR totals only. At 3 GP that's noise plus how many skaters had logged 5v5 time (OTT, with 16 skaters with WAR, normalised to 0.0).

The EyeWall AI prompt's top players are also drawn from the current roster. Until the team's players have 20 GP, they're shown with last season's stats, labeled with that season and the team they played for (plus this season's line so far), and the prompt tells the model not to present those numbers as this season's. Until this change, last season's rows filed under the team were shown unlabeled, including players who had left (TOR: Maccelli, now NYI; Robertson, now PIT).

### `hockeytech_power_rankings.py` (2026-10)
AHL/ECHL/PWHL nightly power rankings → `{league}_power_rankings` (`season_id, run_date, team_id, rank, prior_rank, score, components`), and with `--narratives` an EyeWall AI narrative per team per locale (en, fr) → `{league}_power_rankings_narratives` (`season_id, run_date, team_id, locale, narrative`). Read by eyewall-poller's `/{league}/power-rankings` and the weekly `pwhl-rankings`/`minor-rankings` posts (`social_posts_leagues.py`). Runs in `ahl-/echl-/pwhl-nightly.yml` with `--narratives`; delete the flag from the step's `run:` line to stop the AI calls.

**Formula** (fixed; each component min-max normalised across the league, a missing number sits at the neutral 0.5):

| Component | PWHL | AHL/ECHL | Source |
|-----------|------|----------|--------|
| Points % | 35% | 41.2% | `{league}_team_seasons` (points / (GP × win points)) |
| Last-10 points % | 20% | 23.5% | last 10 finals in `{league}_game_log` (points from `League.standings_points`: AHL/ECHL 2-2-1, PWHL 3-2-1) |
| Goal diff/GP | 20% | 23.5% | `{league}_team_seasons` |
| Corsi for % | 15% | — | `pwhl_team_seasons.corsi_for_pct` (AHL/ECHL have no shot attempts) |
| Special teams (PP% + PK%)/2 | 10% | 11.8% | `{league}_team_seasons` |

The PWHL weights are the ones its League › Power Rankings tab already used client-side; AHL/ECHL drop Corsi and scale the rest proportionally (35/20/20/10 of 85). No xG or WAR term. Writes only once every team has 3 GP and only on a night after games were played (a final in the last 2 days), so breaks and the off-season don't repeat the same table and narratives; `prior_rank` is the rank on the previous run. Narratives: the persona + French addendum from `ai_persona.get_system_prompt()`, `ai_client.generate()`'s retries, 1 s between calls, (team, locale) pairs already written for the night are skipped; the prompt carries only the team's components and the league table, forbids player names (no player data is given) and betting language. Up to teams × 2 calls per league per game night: 148 when all three leagues play (32 + 30 + 12 teams).

```
python hockeytech_power_rankings.py ahl                          # rankings only
python hockeytech_power_rankings.py ahl --narratives --dry-run   # print the first prompt, write nothing
python hockeytech_power_rankings.py echl --season 78 --date 2026-11-02
```

Requires `docs/sql/2026-10-08_hockeytech_power_rankings.sql` (six tables + RLS). Until it's run, the step logs one error and moves on.

### `special_teams.py`
PP/PK unit inference from shift + shot events → `special_teams_units` table.

**Units by game type (2026-09):** inferred per game type, from that type's games only, and stored with `game_type` (2 regular season, 3 playoffs). Preseason games never count; until 2026-09 they did, and 2026-27's units came from preseason alone.
- **Before a team's first regular-season game:** it has no inferred units.
- **Each run** deletes a game type's inferred units before writing new ones, so nothing older survives a run that infers fewer. `source='manual'` units are never touched.
- **Season:** the module now uses the live-resolved `NHL_SEASON`; it used to read the `NHL_SEASON` env var with a hardcoded 20252026 default.
- **Home/away map:** now read in full. It was a single capped request, which covered only about 500 of a season's games.
- **PP and PK gated separately (2026-10):** PP units need `MIN_PP_SHOTS` of the team's own power-play shots, PK units `MIN_PK_SHOTS` of opponents' power-play shots against it (both 10). Both used to hang off the PP count, so a team short on power plays (WSH, 2026-10-06) got no PK units either.

**32-team fix (2026-07):** same `car_game` trap as `line_combinations.py` above — this module's own per-team shot fetch (`fetch_pp_shots_for_team`) was still silently CAR-scoped after that fix landed. Now resolves each team's own `game_id`s from `game_log` first (`fetch_game_ids_for_team`), then fetches PP and PK shots from the same situational-rows fetch (`fetch_situational_shots_for_team` + `filter_pp_shots`/`filter_pk_shots`) instead of a `car_game=True` filter.

### `draft_ingest.py`
Live NHL draft pick polling — NHL API → Supabase + AI analysis via Worker. `--poll-picks` loops every 60s, exits code 99 when all 224 picks complete. `--sync-pick-order` (Session 51) re-derives `draft_pick_order_2026` from `/draft/picks/{year}/all` — the NHL API's authoritative completed-draft results, now that the 2026 draft is over and Tankathon's projected order no longer applies to this table.

### `tankathon_ingest.py`
Draft pick order scraper. No longer scheduled against `draft_pick_order_2026` (Session 51 — see `draft_ingest.py --sync-pick-order` above); its Session 49 year-guard (PR #20) stays in the codebase and would still fire correctly if it were run. Retained for any future Tankathon-sourced use (mock draft, big board, etc.), none of which exist yet in this repo.

### `milestones.py`
Nightly, over the last 3 days' completed games in Eastern time (2026-10; was runner-UTC yesterday only, so a failed night lost its milestones for good). Re-scanning is idempotent: the upsert key makes a repeat a no-op, and threshold milestones are judged on the totals as they stood after that date (`LaterGames` takes off what the player did in games played since, since `player_seasons` and the NHL career totals include them). Detects hat tricks, natural hat tricks (3 *consecutive* goals by one skater, no other scorer of either team between them), shorthanded goals (from real `situation_code`, shootout-period goals excluded), shutouts (goalie played the whole game, 0 goals against), and threshold crossings — season goals (50), season points (100), career points (500/1000/1500, via a live NHL `/player/{id}/landing` call, only for players who crossed a season threshold tonight), career wins (200/300/400, goalie must have earned a credited win tonight). Writes into the shared `milestones` table (see [Shared Tables](#shared-tables-all-leagues-one-table)) with `is_pwhl=false`. Mirrored by PWHL's `pwhl_milestones.py` below — every `milestone_type` string is intentionally identical between the two pipelines except the numeric thresholds themselves, which are tuned per league (see that module's docstring for why PWHL's are much lower).

```bash
python milestones.py                    # the last 3 days' games (ET)
python milestones.py --date 2026-06-15  # specific date
python milestones.py --since 2026-06-01 # date range through yesterday (ET)
```

### `game_scoring.py`
Goal-by-goal scorers/assists from NHL play-by-play → `game_scoring` (incremental: games already in the table are skipped unless `--force`; `python game_scoring.py [season]`, `--backfill`, `--game <id>`). First step of `run.py`'s AI sub-pipeline; read by `ai_context.py` and `milestones.py`.

### AI modules (`ai_client.py`, `ai_summaries.py`, `ai_predictions.py`, `ai_scouting.py`, `ai_results_vs_process.py`, `ai_line_chemistry.py`, `ai_trade_candidacy.py`, `power_rankings.py`, `hockeytech_power_rankings.py`, `trivia_questions.py`, `ai_persona.py`, `ai_context.py`)

#### Model provider: OpenRouter

**`ai_client.py`** (2026-08, model switched 2026-09) — shared `generate(prompt, system=None, max_tokens=1024)` used by every AI-generation script (`ai_scouting.py`, `ai_summaries.py`, `ai_predictions.py`, `power_rankings.py`, `hockeytech_power_rankings.py`, `trivia_questions.py`, and — via `ai_scouting.py`'s re-export — `ai_results_vs_process.py`/`ai_line_chemistry.py`), replacing 5 near-identical copies of the same HTTP call. Calls OpenRouter's `deepseek/deepseek-v4.1-flash`, switched from `google/gemma-4-26b-a4b-it` (itself switched from Cloudflare Workers AI's `llama-3.1-8b-instruct-fp8-fast`) after a side-by-side test on this pipeline's real game-summary prompt found Gemma miscalculating a playoff series record and a derived save-count stat, and leaking untranslated English slang into French output — errors DeepSeek didn't reproduce in the same test. No provider is pinned — OpenRouter's default routing already picks among DeepSeek's own listing and third-party hosts by price/health. Since 2026-10 it retries twice (2 s, then 4 s) on a 429, a 5xx, a timeout or a dropped connection before returning `None`.

**NHL API retries (2026-10):** `pipeline_common.nhl_get` is the one NHL GET helper (`nhl_stats`, `shot_events`, `shift_data`, `zone_starts`, `game_scoring` and `line_combinations` used to carry their own copies, none of which retried). It takes a path under `api-web.nhle.com/v1` or a full URL, tries 3 times with 1 s/2 s backoff on timeouts, connection errors and 429/5xx, fails at once on any other HTTP error, and raises `FetchError` when it gives up — the same shape as the HockeyTech helper. Covered by `test_retries.py`.

Why the switch: side-by-side testing against this pipeline's actual persona prompts (both English and French) found real accuracy problems with the old model that generic benchmarks alone wouldn't have caught — a fabricated power-play goal stat not present in the input data, and wrong-sport vocabulary in French output ("balle"/ball instead of "rondelle"/puck, "coups de poing"/punches instead of "mises en échec"/hits). The new model didn't reproduce either failure in the same test. Cost impact at this pipeline's real volume is negligible either way (well under $1/month).

Why OpenRouter and not Cloudflare's own `@cf/google/gemma-4-26b-a4b-it` (which exists and is cheaper input-side): as tested, it defaults to a hidden "thinking" mode that consumes the entire completion budget on internal reasoning and returns empty `content`, even at 3x the normal `max_tokens`. Neither `reasoning: {enabled: false}` nor other param shapes disabled it via Cloudflare's endpoint. OpenRouter's own `reasoning: {enabled: false}` param works correctly against the same underlying model — that's the param `ai_client.py` sends on every call.

Requires `OPENROUTER_API_KEY` (see Setup above) instead of `CLOUDFLARE_ACCOUNT_ID`/`CLOUDFLARE_API_KEY` for AI generation. Those two secrets are still needed elsewhere in this repo though -- `draft-ingest.yml` uses them directly (curl, not Python) for Cloudflare KV storage access, an unrelated concern. Don't remove them from GitHub Actions secrets or from a local `.env` if you're working on draft ingestion; they're just no longer required for any of the AI scripts.

**`ai_scouting.py`** — Generates AI scouting blurbs for both skaters and goalies. Skaters pulled from `player_seasons` via `get_player_context()`; goalies pulled from `goalie_seasons` via `get_goalie_context()` (new — added this offseason). Goalies get a goalie-specific prompt in `build_player_scouting_prompt()` focused on SV%, GAA, GSAX, and percentile ranks rather than the skater-centric goals/assists framing. Respects `--force`, `--missing`, and `--dry-run` flags for both skaters and goalies.

**French/English localization (Track B Phase B1, complete)** — `player_scouting`, `player_narratives`, `game_summaries`, `trivia_questions` and (since 2026-09, `docs/sql/session_locale_predictions.sql`) `game_predictions` rows all carry a `locale` column (`en`/`fr`), part of each table's upsert conflict key (`docs/sql/session_locale_trackb_b0_schema.sql`, applied to prod). `ai_scouting.py`, `ai_results_vs_process.py`, `ai_line_chemistry.py`, `ai_summaries.py` and `ai_predictions.py` default to generating both locales per run (an outer `for locale in LOCALES` loop, `LOCALES` defined in `ai_scouting.py`); pass `--locale en`/`--locale fr` to generate just one, e.g. for a targeted backfill. French output uses `ai_persona.py`'s `get_system_prompt('fr')`, which appends a Québécois hockey-terminology instruction to the existing English persona rather than replacing it — the persona's accuracy/formatting rules apply the same regardless of output language. `trivia_questions.py` is wired differently since it has no persona voice (a one-sentence phrasing task with a hard guardrail — see its module docstring): `generate_question_text()` takes its own inline French instruction rather than `get_system_prompt()`, and `STAT_CATEGORIES` carries a `label_fr` for each category since the deterministic `explanation` field (not just the AI prompt) is directly user-facing. Live spot-checks against the original model (llama-3.1-8b-instruct-fp8-fast) produced fluent, grammatically sound French that correctly left `RAPM`/`WAR` untranslated and used correct gender agreement (PWHL "patineuses" vs. NHL "patineurs"), but wasn't perfect glossary compliance — one blurb used "power play" in English despite the glossary specifying "avantage numérique," and produced one garbled/invented word ("événance"). Track B Phase B2 (`eyewall-poller` serving + `eyewallanalytics` frontend locale param) shipped in a follow-up session — the whole localization plan (Track A + Track B) is complete. See [Model provider](#model-provider-openrouter) above — the model backing all of this (French and English both) changed again shortly after, superseding the quality notes above.

**`ai_summaries.py` scan scope (2026-10)** — only regular-season and playoff games (`game_type` 2 and 3) get a recap; `game_log` also holds preseason finals, and until 2026-10 every September exhibition got a two-locale summary. The nightly scan covers games dated in the last 7 days (`--days N`, `0` = whole season for a backfill) instead of re-walking the season, and reads the rows already in `game_summaries` in one batched query per run rather than one count query per game × team × locale. Existing preseason rows in `game_summaries` are left alone. Covered by `test_ai_summaries_scan.py`.

**Recap context fixes (2026-10)** — periods are labeled P1–P3/OT/2OT/SO (`early_season.period_label`), and a regular-season shootout is never called overtime. Shootout attempts are kept out of period shots. A playoff series counts every game between the two teams in both arenas. Empty net is read from the scoring side (a 6-on-5 goal is "extra attacker", not "[en]"). Missing stats are left out rather than printed as None/Unknown. No prompt invents a "Player <id>" name: names come from the game's `rosterSpots`, then `players`, else the player is left out.

**`ai_predictions.py` early in a season (2026-09)** — the pre-game context is built for the game's own season (from its game id, not `NHL_SEASON`), and preseason games get no prediction. Until 2026-09-29 the first week of every season got none either: `player_seasons` has no rows for a team until it plays, so the `min_gp=5` player filter left both teams empty and the game was skipped. Now, until a team has played 20 regular-season games, its player list is its **current live roster** (`/roster/{team}/current`) ranked on last season's regular-season stats, each labeled as last season's with the player's line so far this season, plus roster players with no NHL stats last season; a player who changed teams says so, and if the roster can't be fetched the list is last season's players on that team, flagged as unconfirmed. Zone starts (until 10 games) and team Corsi are blended per player/team with last season by games played, `(gp*this + k*last)/(gp+k)` with the same k values as the Worker's `/prediction/analyze` (10 shots/Corsi, 20 goals, 30 special teams; `early_season.py`), and labeled "early-season estimate". Recent form is this season's regular-season/playoff games only (preseason is never form); last season's record is shown while the team is early. A stat neither season has reads "not available" and the prompt tells the model not to cite it — nothing is filled in with 0 or a default. The matchup prompt uses the same player lists and the teams' lines from games of the game's own type (a playoff game gets playoff units). It labels units carried over from last season or, in the playoffs, from the regular season. A team yet to play a regular-season game has no lines of its own, so the prompt uses its projected lines from preseason games (`projected_lines`, basis `preseason`), labeled as a projection, not a confirmed lineup. Covered by `test_ai_predictions_early_season.py`.

**`ai_predictions.py` is game-day only (2026-10)** — the NHL `/schedule/{date}` response is a 7-day `gameWeek`, and until 2026-10 every day of it was predicted on the first run that saw it (up to six days early, with that day's injuries, lines and form), after which the existing-row check never refreshed it. Now only games whose schedule date is today in Eastern time are predicted, so each prediction is written the morning of its game by `ai_pipeline.yml`'s 14:00 UTC run. Covered by `test_ai_predictions_game_day.py`.

**`ai_context.py`** — Added `get_goalie_context(team, season, min_gp=5)` that pulls from `goalie_seasons` with key metrics: SV%, GAA, GSAX, GSAX/60, QS%, EV/HD/MD/PK SV%, and percentile ranks.

**`ai_persona.py`** — `build_player_scouting_prompt()` now branches on `position == 'G'` to give goalies a tailored prompt.

**`power_rankings.py`** — one EyeWall AI narrative per team per night, written with the ranking to `power_rankings_narratives` (no KV).

**`ai_results_vs_process.py`** (Session 56, NHL only) — Generates "results vs. process" blurbs explaining *why* a player's on-ice goal results (`on_ice_gf_pct`) diverge from their underlying process (`ev_off_pct`), not just restating the two numbers. Pulls qualifying skaters (non-null `results_vs_process_diff` — moneypuck.py's GP≥25 guardrail is the only gate; this script never re-checks GP itself) via the new `get_results_vs_process_context()` in `ai_context.py`. Writes to a new `player_narratives` table rather than `player_scouting` — see that table's description below. Respects `--force`, `--missing`, `--dry-run`, `--team`, `--player` flags, same CLI shape as `ai_scouting.py`. Skater-only (MoneyPuck's on-ice GF/GA split doesn't exist for goalies).

**`ai_persona.py`** — new `build_results_vs_process_prompt()`, dumps the player's on-ice GF%/process xGF%/diff and an explicit over/underperforming direction, with task instructions asking the EyeWall AI persona to explain the *why* (finishing luck, goaltending support, sustainability) rather than just restate the numbers.

**`ai_line_chemistry.py`** (2026-07, all 32 teams) — Generates "line chemistry" blurbs explaining *why* an inferred line/D-pair performs the way it does: how its xGF% compares to the team's other units of the same type and to the league-wide average, and what its members' individual 5v5 process stats (`xgf_per60`, `xga_per60`, `goals_per60`, `pct_ev_off`, `pct_ev_def`) suggest is driving that gap. Pulls context via the new `get_line_chemistry_context()` in `ai_context.py`. Writes to `player_narratives` (`narrative_type='line_chemistry'`) — since that table is keyed one row per player, a unit's blurb is written identically to each of its 2-3 members' rows rather than once per unit. Respects `--force`, `--missing`, `--dry-run`, `--team` flags, same CLI shape as `ai_results_vs_process.py` (no `--player` mode — units aren't single-player-addressable the same way).

`get_line_chemistry_context()`'s league-wide average is `None` until `line_combinations` has rows from at least 2 teams for that unit type — a "league average" of one team isn't a real comparison, which matters early in the 32-team backfill.

**`build_line_chemistry_prompt()` precomputes the unit's xGF% rank** among its same-team, same-type siblings rather than handing the model a raw list and trusting it to infer relative position — an 8B model reliably got this wrong in testing (claimed a unit with the *lowest* xGF% of its group "ranks second, just behind the top line"). Doing the comparison in Python and stating the rank as a given fact in the prompt, with an explicit instruction not to recompute it, eliminated the hallucination in spot-checks across CAR's 7 units. The prompt also deliberately avoids inviting claims about zone starts, quality of competition, or matchups — no per-line data source for any of those exists yet.

**`ai_trade_candidacy.py`** (2026-11, NHL only) — One short EyeWall AI paragraph per tiered `trade_candidacy` row and locale, written to `trade_candidacy_ai` (`docs/sql/2026-11-07_trade_candidacy_ai.sql`) and shown in the app's player popup under Candidate signals (trade fit scope §5.5). Its input is only the row's signals and clause plus the player's best three strong/possible `trade_fit` rows' reasons, all worded in Python by `ai_context.build_trade_candidacy_context()` (playoff odds become "projected as a playoff team", ice time stays in minutes, `model_p` is never read). Every reply goes through `wording_problems()` before it's stored: no percentages, odds, chances, likelihood, "will be traded", "rumored", "trade block", betting words or the persona's prompt-only name, and no team abbreviation the facts don't name. A reply that fails twice isn't stored and the player's old paragraph is deleted. Runs only from Jan 1 to the deadline (`trade_candidacy.in_window`), emptying the table otherwise; players who lose their tier lose their paragraph. Each row stores an `input_hash` (facts, locale, `PROMPT_VERSION`, model), and a night whose hash matches makes no model call. Bump `PROMPT_VERSION` when the prompt or the facts' wording changes. Never posted to social. Flags: `--player`, `--locale`, `--force`, `--dry-run [--as-of DATE]`.

---

## Daily Trivia

**`trivia_questions.py`** (Session 92) generates daily trivia questions for the frontend's Trivia tab — **easy** (league-wide) and **medium** (per-team, all 32 NHL + 12 PWHL teams) tiers. **Hard** tier is hand-curated directly in the Supabase SQL editor (no admin UI in v1) — this module never writes `tier='hard'` rows.

**Guardrail (non-negotiable — mirrors `eyewall-poller`'s H2H narrative pattern, `shared.js`'s `buildHeadToHeadPayload` + `/team-seasons/head-to-head/narrative`):** the correct answer and all three distractors are real values queried from `player_seasons`/`pwhl_player_seasons` and shuffled in Python **before** the LLM is ever called. The model is never asked to supply, verify, or rank a fact — its only job is to phrase one question sentence around a stat category name. It never sees which of the four names is correct, so it cannot get that part wrong.

**Two real bugs found generating live, both about the question *sentence*, not the answer (options/`correct_index` were never touched):**
1. A bare team abbreviation (`"SEA"`) got read by the model as "Southeast Asia."
2. Even given the *correct* full team name ("Seattle Torrent"), the model substituted the wrong-but-more-famous NHL team sharing that city ("Seattle Kraken") instead.

Fixed by removing team names from the prompt entirely for medium tier — the frontend conveys team identity via a logo (the row's own real `team` column), never via anything the model says. Full detail in the module's own docstring.

**Real-value sourcing:** one stat category (`goals`/`assists`/`points`/`pp_goals`) applies globally per day, rotating by `question_date.toordinal() % 4` — simpler than per-scope rotation and thematically fine ("today everyone's answering a goals question, at different scopes"). A scope with fewer than 4 qualified players, or where the top 3 distractors can't be made value-distinct from the leader, fails closed (skipped, not guessed) rather than shipping an ambiguous question.

**Early-season fallback (2026-09):** while the current NHL season can't fill a question (too few players at `NHL_MIN_GP` = 10 GP), `nhl_question_source()` uses last season's real numbers, worded from a template "in 2025–26" (the model wrote "this season" when asked to phrase it). The current season takes over once enough players qualify.

```bash
python trivia_questions.py --sport nhl    # what nightly.yml calls — NHL only
python trivia_questions.py --sport pwhl   # what pwhl-nightly.yml calls — PWHL only, first-ever AI step in that workflow
python trivia_questions.py --sport ahl    # what ahl-nightly.yml calls (echl likewise, 2026-10)
python trivia_questions.py --dry-run      # preview without writing, NHL + PWHL
```

**AHL/ECHL (2026-10):** the same tiers from `{league}_player_seasons` (medium for every team in the league config), with the same guardrail and the same fallback to last regular season's real numbers (worded "in 2025–26") while the current season has nobody with 10 GP, or during the playoffs. Only generated when asked for by name; `--sport both` still means NHL + PWHL. About 130 more model calls a night per league (1 easy + ~32 medium, × 2 locales).

Writes to `trivia_questions` (public-read, no owner — same RLS posture as `player_narratives`) via `on_conflict=question_date,tier,sport,team`. Schema + RLS: `docs/sql/session92_trivia_tables.sql`.

---

## Live Season Resolution

Added 2026-07 (replacing a yearly manual flip across ~8 hardcoded locations in 3 repos). `season_lookup.py` is a small shared module that reads the current NHL and PWHL season from the Worker's `GET /config/seasons` endpoint (see `seasons.js` in `eyewall-poller`), which is itself resolved live from the NHL and HockeyTech APIs and cached in KV.

```python
from season_lookup import get_nhl_season, get_pwhl_season

nhl_season = get_nhl_season()  # int, e.g. 20252026
pwhl = get_pwhl_season()  # {"season_id": 8, "season_type": "regular", "start_year": 2025}
```

**`db.py`** and **`pwhl_stats.py`** both call these at import time — `NHL_SEASON` and `PWHL_SEASON` are now the *live-resolved* values, with the `.env` values above used only as a fallback if the Worker is unreachable. `pwhl_salaries.py`'s `SEASON_LABEL` (e.g. `"2025-26"`) and `moneypuck.py`'s `MP_SKATERS_URL`/`MP_GOALIES_URL` year are both derived the same way, closing two separate bugs where those values used to be hardcoded independently of `NHL_SEASON`/`PWHL_SEASON` and could silently drift out of sync.

**The seasons around the current PWHL one (2026-10):** the Worker's `pwhl` entry also names the upcoming regular season (`next`, the one its 14-day lookahead is still holding back, with its own `preseason`) and the current season's `preseason`. `get_pwhl_next_season()` returns the former; `get_pwhl_upcoming_seasons()` returns all of them except the current season (`[]` when there are none, `None` when the Worker is unreachable or predates these fields: "unknown", not "none"); `get_pwhl_season_start_date(season_id)` returns HockeyTech's `start_date` for any season the entry describes. They back `pwhl_stats.py --upcoming-game-logs` and its game dates (below).

**PWHL-specific gotcha, found the hard way (2026-07):** `get_pwhl_season()` deliberately resolves to the most recent **regular** season, not just the most recent season of any type — because almost every `pwhl.js` Worker endpoint filters `season_type=eq.regular`, and resolving to a playoffs-type season_id (which briefly shipped and broke Cypress across every PWHL view) makes those queries return nothing at all. This means `PWHL_SEASON` is *not* the right value for everything, though — see the `fetch_roster()` note below.

**KV override escape hatch:** if live resolution ever misjudges the real season boundary (most likely risk window: the Sept/Oct transition), it can be forced without a redeploy:
```bash
wrangler kv key put --binding=CACHE "config:season:nhl:override" '"20262027"'
wrangler kv key put --binding=CACHE "config:season:pwhl:override" '{"seasonId":11,"seasonType":"regular","startYear":2026}'
```
Delete the override key(s) once live resolution is confirmed correct again.

---

## PWHL Pipeline Modules

All PWHL modules use HockeyTech API (no authentication required) and write to `pwhl_*` Supabase tables.

### `pwhl_stats.py`
Main PWHL stats pipeline. Accepts `season_id` argument (e.g. `8` for 2025-26 regular, `9` for 2025-26 playoffs).

**What it does:**
- `fetch_roster()` — upserts to `pwhl_players`; the nightly run (no season given) also sets `on_roster` (see the `pwhl_players` row under Database Schema)
- `fetch_skater_stats()` — upserts to `pwhl_player_seasons`
- `fetch_goalie_stats()` — upserts to `pwhl_goalie_seasons`
- `fetch_team_stats()` — two HockeyTech calls (`special=false` + `special=true`): standings + PP%/PK%/special teams raw counts → `pwhl_team_seasons`
- `fetch_game_log()` — upserts to `pwhl_game_log` including `game_date` (parsed from `date_with_day` via `_parse_game_date()`), `venue_name`, `venue_city`
- `ensure_season_row()` (2026-09) — runs first in both `run()` and `--game-log-only`: inserts the `pwhl_seasons` row for the season being processed if it's missing, from HockeyTech's `bootstrap` `seasons[]` entry (name, start date) via `build_season_row()`. `pwhl_game_log.season_id` has a foreign key to `pwhl_seasons`, which was only ever hand-seeded, so every new HockeyTech season_id used to fail with a `23503` FK violation until someone added the row. Never guesses — a season missing from bootstrap is logged and left unseeded, so the FK error still surfaces

**`run_team_shot_totals()` — computes CF/CA/FF/FA from `pwhl_shot_events` joined to `pwhl_game_log` → `pwhl_team_seasons`.** Run separately via `python pwhl_stats.py --shot-totals-only [season_id]`, NOT as part of the default `run()` above (split out Session 51). It has to run *after* `pwhl_shot_events.py` ingests that night's newly-completed games in `pwhl-nightly.yml` — `run()` runs *before* that step (it needs to write a current `pwhl_game_log` first, which `pwhl_shot_events.py` itself depends on to know which games to fetch). Computing shot totals as part of the original `run()` meant `corsi_for_pct` was silently ~24-48h stale on exactly the days a game just finished — found while scoping a PWHL prediction feature that needed same-night-accurate Corsi.

**`compute_gw_goals()` — rolls up `pwhl_shot_events.is_game_winning_goal` into `pwhl_player_seasons.gw_goals`.** `fetch_skater_stats()` above hardcodes that column to 0 (HockeyTech's league-wide `players` view doesn't carry it), but the per-goal flag exists on `pwhl_shot_events` via that module's `gameSummary` merge. Run separately via `python pwhl_stats.py --gw-goals-rollup-only [season_id]` — same merge-upsert-only-existing-rows shape `compute_toi_per_game()`'s `--toi-rollup-only` uses for `toi_per_game` — must run *after* `pwhl_shot_events.py` has ingested that night's goals.

**`--game-log-only [season_id]` — runs `fetch_game_log()` alone, skipping roster/player/goalie/team-stats.** Added for preseason: `run()`'s default `season_id` is always `PWHL_SEASON` (the live-resolved most recent *regular* season), so preseason's own `season_id` (10 = `2026-27 Pre-Season`, confirmed live 2026-09) is never swept by the main nightly step — same gap playoffs already had, which needed a manual per-round backfill. `pwhl-nightly.yml` ran `python pwhl_stats.py --game-log-only 10` every night (until 2026-10, see `--upcoming-game-logs` below), since preseason (unlike a playoff round) is a month-long window with new results day to day. It was a no-op until the 2026-27 preseason schedule was published (2026-09), which then broke the step three nights running (2026-09-11 → 09-13) in two ways, both fixed: (1) HockeyTech sends `"-"` as the goal count for unplayed games — now parsed by `_goal_count()` as 0 (the game's state, not its score, marks it Final); (2) season 10 had no `pwhl_seasons` row — now seeded automatically by `ensure_season_row()` above. The same investigation found `SEASON_YEAR_MAP` (season → start year, used to add the year to HockeyTech's year-less schedule dates) missing season 10 and off by one for seasons 3 and 6, which had dated every 2023-24 and 2024-25 playoff game a year late; corrected and backfilled (`--game-log-only 3` / `6`), verified by matching every computed date's weekday against the weekday HockeyTech prints.

**`--upcoming-game-logs` — the nightly replacement for `--game-log-only 10` (2026-10).** Runs `fetch_game_log()` for every season `season_lookup.get_pwhl_upcoming_seasons()` names: the current season's preseason, and the next regular season and its preseason, per the Worker. Nothing to bump each year. On 2026-10-01 that's 7, 10 and 11, so the 2026-27 opener (Dec 5, season 11) is already in `pwhl_game_log` when the Worker switches to season 11 around Nov 20, and the Nov 22–30 preseason (10) keeps updating after the switch. It's the last step of `pwhl-nightly.yml` (`if: !cancelled()`), so a failure there can't skip the others. It exits 1, failing loudly, when the Worker can't say which seasons these are, or when a season's dates fail the weekday check below; that season writes nothing.

**Special teams note:** HockeyTech `view=teams&special=true` returns PP%/PK% as strings like `"23.0%"`. `_parse_pct()` converts to float (0.23).

**Game date note:** HockeyTech returns `"Fri, Apr 30"` not a full ISO date. `_parse_game_date()` places it on the first such date on or after the season's floor: its real HockeyTech `start_date` minus 60 days when the Worker's `/config/seasons` describes the season (current, next, and their preseasons, so a brand-new season_id needs no map entry), otherwise Sep 1 of its `SEASON_YEAR_MAP` start year (months Sep-Dec use start year, Jan-Aug use start year + 1). Since 2026-10 the result is checked against the weekday HockeyTech prints. A mismatch means the year is wrong, so it raises `GameDateError` and nothing is written. A season neither source knows also raises, where it used to fall back to 2025 silently. Checked on every live schedule date of seasons 1–3 and 5–11 (season 4, 2024-25 preseason, has no map entry and now raises instead of being dated 2025). `SEASON_YEAR_MAP` is hardcoded per historical season_id (season types: `season_lookup.PWHL_SEASON_TYPE_MAP` / `resolve_pwhl_season_type()` since 2026-10), but the *current* season's entry is filled in live via `season_lookup.get_pwhl_season()` (`.setdefault()`, so it never overwrites a real historical entry) — no more manual map edit needed each October for the current season specifically. Historical IDs still need a manual entry if HockeyTech ever renumbers past seasons, which hasn't happened.

**Expansion team IDs (added 2026-07):** `TEAM_ID_MAP` and `CITY_TEAM_MAP` include DET=10, HAM=11, LV=12, SJS=13, confirmed via HockeyTech's real signing data + team-filter dropdown. `scripts/inspect/find_hat_trick_candidates.py`, `scripts/inspect/get_candidate_game_info.py`, and `pwhl_milestones.py` all `import TEAM_ID_MAP` from here rather than keeping their own copy, so they picked up the new entries automatically. `pwhl_salaries.py` has its own separate `TEAM_NAME_MAP` (PWHLPA city names, not HockeyTech IDs) — updated independently, see below.

**`fetch_roster()` season_id gotcha, found 2026-07:** unlike stats (which correctly want `PWHL_SEASON`, the current *regular* season), roster data for brand-new expansion teams only exists under whatever season HockeyTech has them assigned to *right now* — during the 2026-27 preseason window, that's season **10** (`2026-27 Pre-Season`), not `PWHL_SEASON` (which resolves to `8`, the 2025-26 regular season, where DET/HAM/LV/SJS didn't exist). `run()` currently passes the same `season_id` to every fetch step including `fetch_roster()`, so a normal pipeline run won't backfill a new expansion team's roster until it's called explicitly against the season where HockeyTech actually has that data:
```python
from pwhl_stats import fetch_roster

fetch_roster(sb, "10")
```
`pwhl_players` has no season dimension at all (`on_conflict="player_id"` — one row per player, current team assignment only), so this is always safe to re-run and won't create duplicates or touch any other table. If this comes up again for a future expansion wave, worth considering whether `run()` should call `fetch_roster()` with the bootstrap's raw `current_season_id` instead of `PWHL_SEASON` by default, rather than needing a manual one-off call each time.

**Timing note:** the first attempt at this backfill (2026-07-05) silently only partially succeeded — Detroit got 2 of 15 players, the other three got 0 — not from a code bug (parsing and the JSONP unwrap both checked out fine against the raw response), but because HockeyTech's own roster data for these brand-new teams was still being populated at that exact moment. Re-running the same call a bit later succeeded completely. Worth trying again before assuming a code bug if this happens with some future expansion wave.

**Backfill:**
```bash
python pwhl_stats.py 1   # 2023-24 regular
python pwhl_stats.py 3   # 2023-24 playoffs
python pwhl_stats.py 5   # 2024-25 regular
python pwhl_stats.py 6   # 2024-25 playoffs
python pwhl_stats.py 8   # 2025-26 regular
python pwhl_stats.py 9   # 2025-26 playoffs
```

### `pwhl_common.py` (2026-10)
Shared by the five PWHL per-game modules (`pwhl_shot_events`, `pwhl_pbp_events`, `pwhl_game_boxscore`, `pwhl_penalty_shots`, `pwhl_goal_on_ice`), which used to carry five copies of it:
- the client config, which is `hockeytech_leagues.PWHL`'s since 2026-10;
- `hockeytech_get()`: the retrying `statviewfeed` GET keyed on `game_id`. It makes 3 attempts and raises `FetchError` when they run out; an error payload returns `None`, meaning no data;
- `fetch_game_summary()`;
- the per-game queue helpers: `get_completed_games` / `get_skipped_games` / `get_processed_games(table)` / `mark_skipped(pipeline)`.

Each module keeps wrappers under its old names and signatures. Covered by `test_pwhl_common.py`.

Since 2026-10:
- The JSONP unwrap is `hockeytech_leagues.strip_jsonp`, as AHL/ECHL use. It strips the `(...)` wrapper only when one is there. The old unwrap sliced from the first `(` to the last `)` of any body, which corrupted plain JSON with a `(` in a value.
- The two play-by-play fetches are one: `pwhl_common.fetch_pbp()`. A list comes back, an error payload is `None` (the game is marked skipped), and anything else is retried and then raises `FetchError`, so the game is retried next run. `pwhl_shot_events.fetch_pbp` used to turn an odd-shaped response into `None` at once, which marked the game skipped for good.

### `pwhl_pbp_events.py`
Ingests PWHL PBP events (faceoffs, hits, penalties, goalie changes) from HockeyTech. Incremental by default — skips already-processed games.

```bash
python pwhl_pbp_events.py          # Current season (live-resolved via season_lookup; PWHL_SEASON env only if the Worker is unreachable)
python pwhl_pbp_events.py 9        # Specific season
python pwhl_pbp_events.py --force  # Re-ingest all games
python pwhl_pbp_events.py --game 338  # Single game (debug)
```

### `pwhl_shot_events.py`
Ingests PWHL shot coordinates from HockeyTech PBP. Writes to `pwhl_shot_events` with `x_norm`, `y_norm`, `event_type`, `shooter_id`, `team_id`, `period_id`, `time_seconds`.

**Coordinate note:** `x_norm` is inverted vs NHL convention (positive = defending end). Frontend negates x before folding to attacking half. A pipeline-level fix is deferred.

**gameSummary merge (added Session 34):** After shot events are ingested for a game, a second fetch against `statviewfeed/gameSummary` pulls `periods[].goals[]`, which carries real assists (full player objects) and ground-truth per-goal flags the PBP feed doesn't have. Each gameSummary goal is matched to its existing `pwhl_shot_events` goal row on `(game_id, period_id, time_seconds, team_id, shooter_id)` and that row is updated in place with:
- `assist1_id`, `assist2_id` — primary/secondary assist, NULL if unassisted
- `is_power_play`, `is_short_handed`, `is_empty_net`, `is_game_winning_goal` — ground truth, supersedes any heuristic derivation
- `game_goal_id` — HockeyTech's own unique-per-goal ID (reference only, not used as a dedup key)

This unblocked PWHL season/career points milestones and lets `pwhl_milestones.py` use the ground-truth `is_short_handed` flag instead of its old penalty-window heuristic.

**Gotcha (fixed Session 34):** gameSummary's `properties` booleans (`isPowerPlay`, `isShortHanded`, etc.) come through as the **strings** `"true"`/`"false"`, not JSON booleans — a naive `bool(val)` marks every goal `true` for every flag, since `bool("false")` is `True` in Python for any non-empty string. `_gs_parse_bool()` handles this explicitly. Worth checking any other HockeyTech boolean field before trusting a bare `bool()` call on it.

```bash
python pwhl_shot_events.py                     # Ingest current season, merge gameSummary for newly-ingested games
python pwhl_shot_events.py 9                    # Specific season
python pwhl_shot_events.py --backfill-goals     # Merge gameSummary onto ALREADY-ingested goal rows missing it
python pwhl_shot_events.py --backfill-goals 9   # Backfill a specific season
python pwhl_shot_events.py --game 338           # Single game_id (debug -- ingest + merge just this game)
```

**Penalty shots moved out (Session 42):** penalty-shot goals are NOT ingested here anymore — `extract_gamesummary_goals()` explicitly skips any goal with `isPenaltyShot=true` rather than trying to match it against a `pwhl_shot_events` row that will never exist (penalty shots have no coordinates at all, confirmed live for both makes and misses; see `pwhl_penalty_shots.py`). `is_penalty_shot` remains a column on this table but will only ever read `false` going forward — likely dead weight, left in place rather than dropped this session.

### `pwhl_game_boxscore.py` (added Session 41, wired into nightly Session 50)
Ingests `gameSummary`'s `homeTeam`/`visitingTeam.skaters[]`/`goalies[]` — full per-player, per-game stat lines (TOI, hits, blocked shots, faceoffs, etc.) that don't exist anywhere else in the pipeline. Writes to `pwhl_skater_game_box` / `pwhl_goalie_game_box`, one row per player per game. Independent fetch from `pwhl_shot_events.py`'s gameSummary merge (that one reads `periods[].goals[]` for per-goal data; this one reads `homeTeam`/`visitingTeam` for full box-score lines).

Was manual-only from Session 41 until Session 50 added it to `pwhl-nightly.yml` — like every other nightly PWHL step, the default (no season arg) invocation only sweeps the live-resolved **regular** season (`resolvePWHLSeason()` deliberately prefers "most recent regular" over "most recent of any type"), so a completed playoff season needs an explicit manual backfill, same as `pwhl_shot_events.py`/`pwhl_pbp_events.py`.

```bash
python pwhl_game_boxscore.py            # Ingest current (live-resolved regular) season
python pwhl_game_boxscore.py 9          # Specific season (e.g. a completed playoffs)
python pwhl_game_boxscore.py --game 338 # Single game_id (debug)
```

### `pwhl_penalty_shots.py` (added Session 42)
Ingests penalty shots (makes AND misses) from `gameSummary`'s `penaltyShots.homeTeam[]`/`visitingTeam[]` — not the PBP `"penaltyshot"` event and not `periods[].goals[]` (which only has goals, so misses are invisible there). Confirmed via a full scan of all 329 completed games: 9 games had a penalty shot, only 1 was a goal (game 277) — misses dominate 8-to-1. No coordinate data exists for these events at all, on a make or a miss, so `pwhl_penalty_shots` has no x/y columns and these rows are never written to `pwhl_shot_events` (a coordinate-based shot-map table).

```bash
python pwhl_penalty_shots.py            # Ingest current season, mark no-penalty-shot games skipped
python pwhl_penalty_shots.py 9          # Specific season
python pwhl_penalty_shots.py --game 277 # Single game_id (debug)
```

### `pwhl_goal_on_ice.py` (added Session 42)
In `pwhl-nightly.yml` since 2026-10 (with `pwhl_penalty_shots.py`; both were manual-only until then), and a thin wrapper over `hockeytech_goal_on_ice.py`, which serves AHL/ECHL too (see the AHL section). Output unchanged, pinned by `test_goal_on_ice_characterization.py`. eyewall-poller's `/pwhl/game-box` builds its `goals` array from these rows.

Ingests `gameSummary`'s `periods[].goals[].plus_players[]`/`minus_players[]` — the full on-ice skater roster (by team) at the moment of each goal — one row per `(game_goal_id, player_id)` in `pwhl_goal_on_ice`. Convention (empirically validated against `pwhl_skater_game_box.plus_minus`, full historical backfill, 10,669/10,669 player-games matched): summing `on_ice_for` (+1)/not (-1) across every goal **except power-play goals** reproduces HockeyTech's own `plusMinus` exactly — short-handed, empty-net, and penalty-shot goals all count toward it, only power-play goals are excluded. Each row carries `is_power_play`/`is_short_handed`/`is_empty_net`/`is_penalty_shot` directly so consumers don't need to join back to `pwhl_shot_events`.

This is goal-scoped, not continuous shift data — it does **not** change the WAR/RAPM October-2026 blocker calculus (see "PWHL Analytics Roadmap" below) and is too coarse a signal (goals are rare relative to total ice time) to substitute for real line-combination detection the way `line_combinations.py` does for NHL.

`scripts/inspect/pwhl_on_ice_differential.py` is the first consumer: computes each player's on-ice goals-for/against split (not just the net `+/-` number `pwhl_player_seasons`/`pwhl_skater_game_box` already have) for a season. Currently a report/script, not yet a persisted table or frontend surface — see its docstring.

```bash
python pwhl_goal_on_ice.py            # Ingest current season
python pwhl_goal_on_ice.py 9          # Specific season
python pwhl_goal_on_ice.py --game 277 # Single game_id (debug)
python -m scripts.inspect.pwhl_on_ice_differential 8  # Print GF/GA leaderboard for a season
```

### `pwhl_salaries.py`
Scrapes PWHLPA salary guide PDF and upserts to `pwhl_salaries`.

```bash
python pwhl_salaries.py            # Download latest PDF and upsert
python pwhl_salaries.py --dry-run  # Parse only, print matches, no upsert
python pwhl_salaries.py --pdf path/to/local.pdf  # Use local PDF (skip download)
```

**How it works:**
1. Fetches `https://www.pwhlpa.com/salary-guide` to find current PDF URL
2. Downloads PDF, parses with `pdfplumber`
3. Matches players to `pwhl_players` by name (with alias map for legal vs nickname mismatches)
4. Upserts to `pwhl_salaries` on `(first_name, last_name, season)`

**Name alias map** (in `NAME_ALIASES` dict): Abigail→Abby Boreen, Jennifer→Jenn Gardiner, Gabrielle→Gabbie Hughes, Abigail→Abbey Levy, Kimberly→Kim Newell. Update if new mismatches appear.

**`SEASON_LABEL` (fixed 2026-07):** used to be a separately hardcoded `"2025-26"` string, decoupled from `PWHL_SEASON` — same bug shape as `moneypuck.py`'s old `MP_URL`. Now derived from `season_lookup.get_pwhl_season()['start_year']` (e.g. `2025` → `"2025-26"`). This feeds the Supabase upsert's conflict key (`first_name,last_name,season`), so getting it right matters for correctness, not just cosmetics.

**Expansion team cities (added 2026-07):** `TEAM_NAME_MAP` and the `_parse_text_page()` regex fallback both include Detroit=10, Hamilton=11, Las Vegas=12, San Jose=13. Two separate places in this file enumerate team names (the map and the regex), and both needed the update — easy to fix one and miss the other.

**2025-26 results:** 194 rows parsed, 190 matched (97.9%). 4 unmatched (Kaley Doyle, Kristyna Kaltounkova, Kimberly Newell, Megan Warrener) — in `pwhl_salaries` with `player_id = null`.

**PWHL CBA:** Average target $58,349.50/player (±10%), team ceiling ~$1.3M, increases 3%/yr through 2031.

### `pwhl_news.py`
Fetches PWHL news from RSS sources and POSTs to the Worker's `/pwhl/news/ingest` endpoint. Since 2026-10 a thin wrapper over `hockeytech_news.py` (shared with `ahl_news.py`/`echl_news.py`); PWHL's sources and keyword list are the `PWHL` config in `hockeytech_leagues.py`. A source marked `"filter": True` keeps only items whose title or excerpt mention one of the keywords.

**Why GH Actions and not the Worker directly:** Cloudflare datacenter IPs are blocked by most RSS sources (ESPN 503, IIHF 403, Sportsnet varies). GH Actions runner IPs are not blocked.

```bash
python pwhl_news.py    # Fetch and POST to Worker
```

**Sources:** The Athletic's women's-hockey feed, Sportsnet, The Hockey Writers, Women's Hockey Life (`womenshockeylife.com/feed`) and OurSports Central (`oursportscentral.com/feeds/l277.xml`) — added after TSN (404) and The Score (0 items) were removed. WHL requires PWHL keyword filtering; OSC is PWHL-only press releases (no filter needed). Result: 1 → 22 articles per run.

**Worker endpoint:** `POST /pwhl/news/ingest` — merges new articles with existing cached articles, deduplicates by ID, keeps top 60, stores in `pwhl:news` KV with a 25hr TTL (fixed from 30min during the news-ingestion investigation — the short TTL meant `pwhl:news` sat empty most of the day between this script's own infrequent runs).

### `pwhl_milestones.py`
A thin wrapper over `hockeytech_milestones.py` since 2026-10, which serves AHL/ECHL too (see the AHL section); PWHL output unchanged, pinned by `test_milestones_characterization.py`.

Mirrors `milestones.py` (NHL) in structure — see that module's entry above for the shared detection categories. Same shared `milestones` table, `is_pwhl=true`. Key differences from the NHL version:
- Thresholds are tuned to real PWHL scoring volume (30 GP/season, not NHL's 82) rather than scaled proportionally — season goals 15/20, season points 20/30, career points 50/100, career wins 25/50. All verified against real data (career wins confirmed 2026-08-14: leader is Ann-Renée Desbiens at 42, 25 already fired for the top 3 goalies, 50 is a real future target).
- Same 3-day ET catch-up window and as-of-date threshold totals as `milestones.py` (2026-10).
- Career point/win totals need no external API call — the PWHL launched Jan 2024, so summing every historical `season_type='regular'` row already covers full career history.
- Shorthanded-goal detection uses HockeyTech's ground-truth `is_short_handed` flag where available (merged from `gameSummary`), falling back to a penalty-window heuristic for older/un-merged rows.
- `milestone_type` values are identical to `milestones.py`'s across every category, including `"sh_goal"` — this diverged as `"shorthanded_goal"` for a period (until 2026-08-13), which silently broke the frontend's icon/label lookup and detail-line rendering for every PWHL shorthanded goal (both keyed only on the literal string `"sh_goal"`). If you ever add a new milestone type to either pipeline, keep the string identical on both sides unless there's a real reason not to.

```bash
python pwhl_milestones.py                    # the last 3 days' games (ET)
python pwhl_milestones.py --date 2026-03-15   # specific date
python pwhl_milestones.py --since 2026-01-01  # date range through yesterday (ET)
python pwhl_milestones.py --game 261          # single game_id (debugging/spot-checks)
```

### `pwhl_goalie_percentiles.py` (added 2026-08)
A thin wrapper over `hockeytech_goalie_percentiles.py` since 2026-10 (as `pwhl_percentiles.py`/`pwhl_shot_xg.py` over theirs — see the AHL section); PWHL output unchanged.

Goalie-side analogue of `pwhl_percentiles.py` (skaters) — a category NHL's own `moneypuck.py`/`goalie_seasons` already had (GSAX, GSAX/60, 5v5/HD/MD/PK SV%) but PWHL never built, since `pwhl_percentiles.py` explicitly excludes goalies. Computes:
- **GSAX-proxy**: same 3-bucket danger-zone xG proxy `pwhl_shot_xg.py` uses for shooters (independent copy, this codebase's usual convention for feed-derived math), applied to shots *against* a goalie. `gsax = xg_against - actual_goals_against`.
- **GSAX/60**: rate-adjusted using `pwhl_goalie_seasons.toi` (an `"MM:SS"` string from HockeyTech, reliably populated).
- **5v5 SV% / PK SV%**: reuses `pwhl_strength_state.py`'s penalty-window logic (same machinery `pwhl_milestones.py`'s SH-goal detection and `pwhl_stats.py`'s 5v5 Corsi already use), applied per-shot. "PK for the goalie" = the *other* team in that shot's game (not the shooter's own) has an active penalty window — this sidesteps needing the goalie's own `team_id` via `game_log` home/away.
- **HD/MD SV%**: same distance buckets as the xG proxy.

`MIN_GP = 10`, matching the skater convention — 11 of 20 current-season-8 goalies qualify.

**Danger-zone values recalibrated (2026-08)**: the bucket values were originally ported verbatim from `rapm.py` -- described at the time as "NHL's own calibration," though it turned out in 2026-09 that those values had never been calibrated either, running about double the NHL's real per-band rates (see `nhl_shot_xg.py` above) -- unvalidated against PWHL's actual shot-danger distribution — this made absolute GSAX magnitude run high relative to NHL norms (+22 to +66 for current-season starters, vs NHL's typical -15 to +25). Fixed by computing real PWHL goal-conversion rates per bucket from 24,885 historical shot attempts across every season with shot-event coverage: high 0.14 (was 0.20), medium 0.08 (was 0.07), low 0.03 (unchanged). Same fix applied to `pwhl_shot_xg.py`'s skater-side `finishing` metric, which shares this constant. Production `gsax`/`finishing`/percentile columns backfilled with the recalibrated values.

**The real cause, fixed (2026-09)**: that recalibration didn't bring GSAX down (strong starters still read +40 to +56) because the bucket values weren't the problem. Both `pwhl_shot_xg.shot_xg()` and this module's `_shot_xg()` valued every goal at a flat 1.0. So a shooter's `xg_for` was goals + every miss's xG, about 2x the goals actually scored (1,081 vs 550 in 2025-26), and `finishing` was negative for every skater. A goalie's `gsax` was just the xG of every save: always positive, growing with workload. Goals are now valued by location like any other attempt. Shooters use each bucket's goal rate over all attempts (0.141 / 0.081 / 0.027). Goalies use the rate over shots that reached them (`DANGER_XG_FACED`: 0.148 / 0.101 / 0.043), since blocked shots never do. Both sum to within ~1% of actual goals over every season with shot data, and the tests pin that. 2025-26 after the fix: league xG 570 vs 549 goals; top finisher Pannek +9.6; top GSAX Desbiens +21.1.

**Bug caught building this**: a first version wrongly counted `blocked_shot` events as shots the goalie faced — a blocked shot never reaches the goalie at all (stopped by a teammate defender in front of them). This inflated both shots-faced and xG-against by ~20% (blocked_shot's share of the feed), silently boosting every goalie's GSAX. Fixed by scoping goalie-faced shots to `("goal", "shot")` only — see `GOALIE_FACED_TYPES` in the module.

```bash
python pwhl_goalie_percentiles.py             # current season (PWHL_SEASON)
python pwhl_goalie_percentiles.py 8           # specific season_id
```

---

## PWHL Season ID Map

| ID | Season | Type |
|----|--------|------|
| 1 | 2023-24 | Regular |
| 2 | 2023 | Showcase (9 games, Dec 4–7) |
| 3 | 2023-24 | Playoffs |
| 4 | 2024-25 | Pre-Season |
| 5 | 2024-25 | Regular |
| 6 | 2024-25 | Playoffs |
| 7 | 2025-26 | Pre-Season |
| 8 | 2025-26 | Regular |
| 9 | 2025-26 | Playoffs |
| 10 | 2026-27 | Pre-Season (Nov 22–30) |
| 11 | 2026-27 | Regular (opens Dec 5; the Worker makes it current around Nov 20) |

Preseason ids are hidden from standings; types are in `season_lookup.PWHL_SEASON_TYPE_MAP`.

**Discrepancy, now resolved (2026-09):** the PWHL season-type map (`pwhl_stats.py`'s `SEASON_TYPE_MAP` then; `season_lookup.PWHL_SEASON_TYPE_MAP` since 2026-10) labels ID `2` as `"showcase"` (comment: "2024 Showcase, 9 games, pre-launch tournament"), while the `bootstrap` response (confirmed 2026-07-05) names it `"2024 Preseason"`. `SEASON_TYPE_MAP` is right, per the season's own game data: `pwhl_game_log` has exactly 9 games for season 2, all played across four days, 2023-12-04 to 2023-12-07 — three and a half weeks before the inaugural regular season (ID 1) opened on 2024-01-01 — with all six teams playing 3 apiece. That's the pre-launch showcase slate, not a preseason warm-up to it. Left labeled `"showcase"`.

**Season 2 is also the one PWHL season whose feed calls Montréal `MON` instead of `MTL`** (every other season, and season 2's own game log, use `MTL`/`Montréal`). `TEAM_CODE_ALIASES` maps it (`pwhl_stats.py` takes it from `hockeytech_leagues.PWHL.team_code_aliases`). Before that (fixed 2026-09), its 21 skaters and 3 goalies were written with `team_id` NULL, which never matches the `player_id,team_id,season_id,season_type` conflict key — so every run inserted another copy of them. `team_id_for()` is now the single lookup for all three of `fetch_skater_stats` / `fetch_goalie_stats` / `fetch_team_stats`, and a code it can't place is skipped with a `Skipped N ... rows with no known team: CODE (n)` warning rather than stored team-less. Same failure and same fix as the ECHL's Iowa/Utah rows — see `hockeytech_leagues.py`.

---

## PWHL Analytics Roadmap (post-launch)

The PWHL currently has no equivalent to MoneyPuck WAR/RAPM. Building it requires:

### What we have
- ✅ `pwhl_shot_events` — coordinates, event_type, shooter_id, team_id, game_id, period, time (~6,000+ shots/season)
- ✅ `pwhl_pbp_events` — faceoffs, hits, penalties, goalie changes
- ✅ Per-game skater/goalie box scores, `pwhl_goal_on_ice` (on-ice skaters per goal), penalty shots
- ✅ Shot-location xG proxy (`pwhl_shot_xg.py`) + skater/goalie percentiles
- ✅ Elo win probabilities, playoff odds, power rankings (`hockeytech_elo.py` / `hockeytech_playoff_odds.py` / `hockeytech_power_rankings.py`)
- ✅ 3 completed seasons of data (2023-24, 2024-25, 2025-26); 2026-27 (season 11) opens Dec 5

### Build plan

**Step 1 — PWHL xG model** (`pwhl_xg.py`)
Train logistic regression on `pwhl_shot_events`: distance + angle → goal probability. Store per-shot xG in new `xg` column on `pwhl_shot_events`. ~6,000 shots/season is sufficient for a basic model.
**Status:** built instead as a distance-bucket proxy (`pwhl_shot_xg.py`, calibrated 2026-08/09; no per-shot `xg` column). A fitted distance+angle model is still open.

**Step 2 — Shift data** (`pwhl_shift_data.py`)
HockeyTech PBP confirmed to have NO `player_change` events across all 3 seasons (checked June 2026), so shift intervals can't be derived from PBP. But `modulekit&view=gameshifts` returned populated shifts for a PWHL control game during the 2026-08 AHL/ECHL investigation (see [Known Limitations](#known-limitations)). Nothing ingests that view yet; check its coverage across PWHL seasons before scoping shift-based RAPM.

**Correction (Session 42):** `pwhl_goal_on_ice` (goal-level on-ice rosters, see above) does **not** change this calculus, despite being "independent of the shift-derivation approach" in a narrow sense. It's goal-scoped, not continuous — it only captures on-ice composition at the instant of a goal, and goals are rare relative to total ice time, so it's far too coarse/sparse a signal to substitute for real shift intervals. Don't treat it as a lighter-weight WAR/RAPM path.

**Alternative:** Use lineup-based approach — derive approximate on-ice time from faceoff events + penalties from `pwhl_pbp_events`. Less accurate but buildable from existing data.

**Step 3 — Zone starts** (`pwhl_zone_starts.py`)
Count OZ/DZ/NZ faceoffs per player from `pwhl_pbp_events`. Not started (needs shifts).

**Step 4 — RAPM** (`pwhl_rapm.py`)
Ridge regression marginal xG/60 at 5v5. Mirror `rapm.py`. Needs shift data from Step 2. Not started.

**Step 5 — Surface in UI**
Add Analytics tab to `PWHLPlayerPopup`. Show CF%, FF%, xGF%, Corsi rank. Near-term alternative: surface team-level Corsi/Fenwick rankings (already in `pwhl_team_seasons`) as a League Analytics view.
**Status:** partly done: player percentiles feed the player popup; team Corsi/Fenwick feeds the League view and PWHL power rankings.

**Estimated effort:** 3-4 sessions.

---

## AHL Pipeline Modules

All AHL modules use the same HockeyTech/LeagueStat vendor API as PWHL (`lscluster.hockeytech.com`) but a different client config (`client_code=ahl`, `key=ccb91f29d6744675`, `league_id=4`, `site_id=3`) and write to `ahl_*` Supabase tables. Dedicated tables rather than a shared NHL/PWHL-shaped schema with a league discriminator column — deliberate choice (see `docs/sql/ahl_new_tables_ddl.sql`'s header comment): AHL's real data shape has no shift/TOI/attempts-based-Corsi/faceoff/hits data at all, so forcing it into PWHL's schema would mean permanently-null columns on every row. No `ahl_teams` table exists either — same as PWHL, team display metadata lives in the frontend, and `hockeytech_leagues.py` hardcodes each league's team map the same way `pwhl_stats.py` does. Full investigation notes and endpoint-by-endpoint findings: `docs/hockeytech-ahl-api-notes.md`.

**AHL and ECHL share one implementation** (and PWHL shares the live-refresh and news ones: `pwhl_live_refresh.py`/`pwhl_news.py` pass the `PWHL` config, pinned by the same characterization tests). Each `ahl_*.py`/`echl_*.py` script is a thin wrapper over a `hockeytech_*.py` module (`hockeytech_stats`, `_game_boxscore`, `_shot_events`, `_penalty_shots`, `_live_refresh`, `_news`), whose functions take a `League` config from `hockeytech_leagues.py` — keys, IDs, Referer, team maps, fallback season, news sources, and the one real difference in how the modules behave (ECHL's `players` view carries `team_name`, so skaters are matched to teams by name). The script names and arguments are unchanged. `test_hockeytech_characterization.py` runs every entry point for both leagues against fake feeds and compares the result to `tests/golden/hockeytech/`.

**The current season comes from the Worker's `/config/seasons`** through `season_lookup.get_hockeytech_season()`, the same Worker-backed pattern `pwhl_stats.py`/`nhl_stats.py` use, so the pipeline and the frontend agree and the Worker's `config:season:ahl:override` / `config:season:echl:override` KV keys steer both (env var `AHL_SEASON`/`ECHL_SEASON`, then 90/73, if the Worker is unreachable). Until 2026-09 the pipeline resolved this itself from HockeyTech's `seasons` feed. Any season's type and its start/end dates (the game-log date window) now come from the Worker too, via `/config/seasons/ahl-seasons` / `/echl-seasons` and `season_lookup.get_hockeytech_seasons()`, so the pipeline no longer reads that feed at all; if the Worker is unreachable it assumes a regular season and a wide date window, and logs it. The Worker picks the most recent `career="1"` season whose `start_date` has already passed — **not simply the max `season_id`**. This matters in practice: confirmed live 2026-08-29 that the feed's highest `career=1` season_id (94, "2026-27 Regular Season") has a `start_date` of 2026-10-02, still in the future — naively taking the max would return a season with zero games, the same mistake `docs/hockeytech-api-notes.md`'s PWHL section already documents avoiding. Every other AHL/ECHL module uses `hockeytech_stats.py`'s `resolve_current_season()`/`resolve_season_type()` rather than re-deriving season logic itself.

### `ahl_stats.py`
Fetches skater/goalie stats, then rosters, then team stats and the game log. Rosters come after the stats sweep, as in `pwhl_stats.py` (2026-10). The skater and goalie views also upsert `{league}_players` stubs, with `team_id` taken from the stats row, which can still name a traded player's old team. Written first, the roster's `team_id` was overwritten by those stubs, so the roster now gets the last write (`test_hockeytech_roster_order.py`). Structurally mirrors `pwhl_stats.py` (same vendor, same `sections[].data[].row` shape for `feed=statviewfeed` views — `extract_rows()` is an unmodified copy), but `feed=modulekit` views (`roster`, `teamsbyseason`, `seasons`, `scorebar`) nest everything under a top-level `"SiteKit"` key instead, handled by a separate `_modulekit_get()` helper.

```bash
python ahl_stats.py                  # current season (live-resolved), plus the upcoming season's game log
python ahl_stats.py 90               # specific season_id (90 = 2025-26 Regular)
python ahl_stats.py --upcoming-game-logs   # only the upcoming season's game log
```

**Upcoming season's game log (2026-10):** the nightly run (no season given) also writes the game log of every regular season that starts after the current one, per the Worker's `/config/seasons/{league}-seasons` (`upcoming_seasons()`), so the app can show a season's schedule before the Worker makes it current. The case that prompted it was ECHL 2026-27 (season 78), which opens 2026-10-17 while 2025-26 (73) stays current until then. If the Worker's season list is unavailable, this step logs a warning and skips. `echl_stats.py` behaves the same way.

**Real field/param differences from PWHL, confirmed live and written up in `docs/hockeytech-ahl-api-notes.md`:**
- `feed=modulekit&view=roster` wants `season_id`, not `season` — sending `season` silently returns an empty roster rather than an error. `teamsbyseason` takes `season_id` too: checked 2026-10-05, `season` is ignored and returns the current season's teams (ECHL `season=73` came back as season 77, without Iowa and Utah).
- Roster is a flat list (no Forwards/Defenders/Goalies sections the way PWHL's is), height is hyphenated feet-inches (`"6-3"`, its own `_parse_height_inches()` — not PWHL's apostrophe-format regex), and `weight` is real data (PWHL's is always `"0"`, never ingested there).
- **Skater and goalie season rows are per (player, team)** (2026-10). The league-wide `players` view has one row per player, his whole season under his last team, so a traded player vanished from his earlier teams and the last one got his totals (AHL 2025-26: Graeme Clarke 65 GP / 43 pts under BEL; 50 GP / 24 pts of it came with HER). Each team's rows now come from the same view with `team=<id>` (teams from `teamsbyseason`). That view lists a player's latest team with his season total, and can list a team he was only registered with, so a player listed by more than one team gets his per-team lines from his own `view=player` (`careerStats`), and his rows for teams he has no line with are deleted. Checked live against AHL season 90 and ECHL season 73: every player's lines add up to his league-wide GP and points. The league-wide view still feeds the `{league}_players` stubs (current team).
- The skater `players` view has no `shooting_percentage`/`power_play_assists`/`short_handed_assists` fields at all — confirmed absent, not occasionally null — so `ahl_player_seasons` has no columns for them.
- `wins` on the team-stats view is already the season total (regulation + OT/SO) — no PWHL-style `regulation_wins + non_reg_wins` addition needed. `ot_losses` and `shootout_losses` are reported as two separate columns, unlike PWHL's single combined `non_reg_losses`.
- The game log comes from `feed=modulekit&view=scorebar` — a completely different view from PWHL's `feed=statviewfeed&view=schedule`, found via live network capture. It gives `HomeID`/`VisitorID` directly, no PWHL-style city-name-to-team_id mapping needed.

**`_modulekit_get()`'s JSONP-unwrap bug — the "roster-fetch mystery," RESOLVED 2026-08-30:** for weeks this function treated the FIRST `"("` anywhere in a response as a JSONP wrapper's open-paren and the LAST `")"` as its close. `modulekit/roster` responses are plain JSON, never actually JSONP-wrapped, but routinely contain literal parentheses in real field values (e.g. a `draft_status` string like `"Prince George Cougars (WHL) (College) 2019"`) — the old logic sliced straight through the middle of otherwise-valid JSON and corrupted it. This silently broke ~23 of 32 teams' roster fetches on every nightly run, non-deterministically by team (whichever teams happened to have a parenthesized affiliation string on a player that night). Three earlier diagnostic PRs (#91, #92, #93) each guessed a specific failure *shape* ("truly empty HTTP body," then "well-formed JSONP envelope with nothing between the parens") and were each disproven by checking the diagnostic's own output against a real run — the response was never malformed on the wire, the unwrap step was mangling a well-formed one. Found while building `echl_stats.py` (hit the identical symptom via a real Florida Everblades player's `draft_status`), then reproduced directly against AHL data: 32 of 33 teams' rosters failed under the old logic, 0 failed after changing the guard to `if text.startswith("(") and text.endswith(")")`. Fixed in both `ahl_stats.py` and the new `echl_stats.py` in the same PR (#98). **Lesson, kept in the code's own comments:** a diagnostic that keeps returning "no answer" across several iterations is a sign the working theory (a cache-regeneration race, in this case) may be entirely wrong, not just under-instrumented — the real bug was in code that had shipped untouched since the original PR and was never itself a suspect. Note `ht_get()` (the `statviewfeed` fetcher) still uses the older unconditional unwrap (`if "(" in text: ...`) — left as-is because `statviewfeed` responses genuinely are JSONP-wrapped and haven't shown this failure mode; only the `modulekit` views (roster/scorebar/seasons) needed the fix.

**A real historical franchise rename, not a bug:** Bridgeport Islanders (`team_id` 317, code `"BRI"`) relocated to become the Hamilton Hammers (`team_id` 457, code `"HAM"`) for 2026-27. `teamsbyseason` only ever returns each franchise's CURRENT identity, even when queried with an old `season_id` — so ingesting a historical season (e.g. 90, 2025-26) needs the OLD code merged in separately. These sit at the end of AHL's team map in `hockeytech_leagues.py` (currently just `317: "BRI"`), under a comment marking them as historical — add future renames there.

**`_season_day_window()` — a real production bug, not a hypothetical:** the game-log fetch (`feed=modulekit&view=scorebar`) does NOT filter by `season_id` the way PWHL's `schedule` view does. A blanket `numberofdaysback=10000&numberofdaysahead=10000` (the pattern this was originally copied from PWHL with) returns games sorted OLDEST-first across the league's entire 20+-year history, and `limit` truncates the response before ever reaching a recent season — confirmed live: a 5000-game pull returned only seasons 1-69, zero season-90 games. `_season_day_window()` fixes this by computing a day-window that actually brackets the target season's own `start_date`/`end_date` (padded ±3 days), instead of a huge blanket window.

**Bigger-than-a-bug finding: AHL's entire 2025-26 regular season was never ingested.** The original PR only ever ran a "current season" ingestion, and by the time it first ran, `resolve_current_season()` was already returning season 92 (2026 Calder Cup Playoffs, 24 games) — so `season_id` 90 (the actual ~72-game regular season) sat with ZERO rows anywhere in Supabase for weeks. This silently affected every AHL view already shipped in the frontend, not just a new one — every AHL page was quietly showing playoffs-only data instead of the full season. Fixed by adding a `workflow_dispatch` `season_id` input to `ahl-nightly.yml` (the scripts already accepted a `season_id` CLI arg; the workflow just never passed one through, PR #94) and triggering a manual backfill (`gh workflow run ahl-nightly.yml --ref <branch> -f season_id=90`, ~41 minutes for all 32 teams).

### `ahl_game_boxscore.py`
Per-game, per-player box score — fetches `statviewfeed/gameSummary`'s `homeTeam`/`visitingTeam.skaters[]`/`goalies[]` and writes one row per player per game to `ahl_skater_game_box`/`ahl_goalie_game_box`. Fills the per-game granularity gap `ahl_player_seasons`/`ahl_goalie_seasons` (season aggregates only) don't have. Structurally mirrors `pwhl_game_boxscore.py`.

```bash
python ahl_game_boxscore.py                  # current season
python ahl_game_boxscore.py 90               # specific season_id
python ahl_game_boxscore.py --game 1028992   # single game_id (debug)
```

**Confirmed real gap, not a data-entry hole:** every skater's `hits`, `faceoffAttempts`, `faceoffWins`, `blockedShots`, and `toi` field in `gameSummary` reads exactly `0`/`"0:00"` regardless of real ice time (confirmed against a real completed game, 1028992 — a skater with a recorded shot and assist still shows `toi: "0:00"`), consistent with AHL's PBP having no hit/faceoff event types at all. These fields are NOT ingested at all — no columns for them on `ahl_skater_game_box` — rather than stored as a fabricated always-zero value. Goalie fields (`timeOnIce`/`shotsAgainst`/`goalsAgainst`/`saves`) are unaffected and real (confirmed: Levi 59:49 TOI / 32 SA / 5 GA / 27 SV in the same game) and are kept.

### `hockeytech_goal_on_ice.py` (2026-10)
`pwhl_goal_on_ice.py` generalised over `League`: the skaters on the ice for every goal, one row per `(game_goal_id, player_id)` in `{league}_goal_on_ice`, same shape as `pwhl_goal_on_ice`. AHL/ECHL `gameSummary` goals have the same `plus_players`/`minus_players` and the same `game_goal_id` as their play-by-play goal events (checked live on AHL game 1028992), so one extractor serves all three leagues. eyewall-poller's `/{league}/game-box` reads the rows for its `goals` array. Nightly after the box-score step; the tables come from `docs/sql/2026-10-07_hockeytech_goal_on_ice.sql`, and until that's run the step logs one error and skips.

```bash
python hockeytech_goal_on_ice.py ahl                 # current season
python hockeytech_goal_on_ice.py echl 73             # specific season_id (backfill)
python hockeytech_goal_on_ice.py ahl --game 1028992  # single game_id (debug)
```

### `ahl_shot_events.py`
Fetches play-by-play for completed games and extracts shot attempts + goals with coordinates. Structurally mirrors `pwhl_shot_events.py`, but the underlying PBP schema is simpler for AHL (and ECHL) than for PWHL.

```bash
python ahl_shot_events.py                    # current season
python ahl_shot_events.py 90                 # specific season_id
python ahl_shot_events.py --game 1028362     # single game_id (debug)
```

**Real, confirmed schema difference from PWHL that simplifies this module considerably:** `goal` is its own distinct PBP event type here, unlike PWHL (whose PBP only has goals embedded in `shot` events via an `isGoal` flag — no separate `goal` event exists there). AHL's `goal` event already carries `assists[]`, `properties` (`isPowerPlay`/`isShortHanded`/`isEmptyNet`/`isPenaltyShot`/`isInsuranceGoal`/`isGameWinningGoal`), and `plus_players[]`/`minus_players[]` directly — no separate `gameSummary` fetch/merge step is needed the way `pwhl_shot_events.py`'s `merge_game_summary()` requires. Confirmed across 16+ real games (both AHL and ECHL) that `shot`-with-`isGoal=true` and `goal` describe the same goal with near-exact 1:1 counts, `goal` being a strict superset — so `shot` rows are ingested only when NOT a goal, `goal` rows separately, with no dedup/merge logic needed at all.

Also confirmed absent from AHL's (and ECHL's) PBP entirely, across the same 16+-game sample: `blocked_shot`, `hit`, `faceoff` event types — not a parsing gap, genuinely not charted for either league. Coordinate transform reuses PWHL's unmodified `CANVAS_W`/`CANVAS_H` (600×300) fold — an 8-game AHL sample landed in the same x/y range as PWHL's own sample. Do one visual overlay check against a real rink before fully trusting this on a shot map — numeric range matching alone doesn't catch an axis swap.

**Real production bug, fixed same-day as the initial ship (PR #90):** the first real `ahl-nightly.yml` run wrote 526 skater rows / 34 goalie rows / 23 team rows / 89 games cleanly, but crashed on 5 of 89 games with Postgres error `21000` ("ON CONFLICT DO UPDATE command cannot affect row a second time"). Root cause: the natural key omitted `x_raw`/`y_raw`, so two shots by the same player in the same recorded second collided within a single upsert batch — the exact failure mode `pwhl_shot_events.py` had already solved the same way. Fixed by widening the key to include coordinates (`docs/sql/ahl_shot_events_constraint_fix.sql`); `echl_shot_events.py` was built with this fix already in place from day one rather than rediscovering it.

### `ahl_penalty_shots.py`
Ingests the PBP `penaltyshot` event (makes AND misses) directly — unlike `pwhl_penalty_shots.py`, which deliberately avoids the PBP `penaltyshot` event (PWHL's version has a thinner team object) in favor of `gameSummary`'s `penaltyShots[]` key. AHL's PBP `penaltyshot` event already has a fully-resolved `shooter_team` object plus full shooter/goalie player objects, so no `gameSummary` fetch is needed at all here.

```bash
python ahl_penalty_shots.py                  # current season
python ahl_penalty_shots.py 90               # specific season_id
python ahl_penalty_shots.py --game 1028362   # single game_id (debug)
```

No coordinate data exists for penalty shots (make or miss) — same as PWHL, `ahl_penalty_shots` has no x/y columns and these events are never written to `ahl_shot_events`.

### `hockeytech_shot_xg.py` / `hockeytech_percentiles.py` / `hockeytech_goalie_percentiles.py` (2026-10)
The PWHL xG proxy and percentile modules, generalised over `League` so AHL and ECHL get the player-popup percentile radar (audit 2026-10-06 §8). `pwhl_shot_xg.py`, `pwhl_percentiles.py` and `pwhl_goalie_percentiles.py` are now thin wrappers; their output is unchanged, pinned by `test_pwhl_percentiles_characterization.py` (golden master of every upsert, recorded before the move).

AHL/ECHL differ where their data does (`League.toi_rates`):
- **Rates are per game played.** Their box scores have no skater TOI, so every rate (goals, primary assists, -PIM, finishing; goalie GSAx) is divided by GP instead of per 60. Rows carry `rate_basis_per_gp = true`; `gsax_per60`/`pct_gsax60` keep PWHL's names but hold GSAx per GP.
- **Own tables**, not columns on the season tables: `{league}_player_xg`, `{league}_player_percentiles`, `{league}_goalie_percentiles`, with the columns the PWHL routes read (`docs/sql/2026-10-07_hockeytech_percentiles.sql`). Until that's run, each step logs one error and skips.
- **xG buckets from the season's own data.** Same three distance buckets as PWHL, but each bucket's value is that season's goals / attempts over every located goal and shot (no blocked or missed shots exist in these feeds), so league xG equals league goals and nothing is borrowed from PWHL's calibration. Shootout attempts and penalty shots are left out.
- **Per team.** A traded player's xG, primary assists and finishing split by the team he had them for (shot rows' `team_id` is the shooter's own team here, unlike PWHL's blocked shots).
- **Goalies.** Goal rows carry no goalie, so each goal is credited to the defending team's only goalie in `{league}_goalie_game_box` who allowed a goal that game, or with two (a mid-game change) to the goalie the scoring team's nearest shot in that period faced. Empty-net goals aren't shots faced. 5v5 and PK SV% stay NULL: shot rows have no strength state, and the PBP's penalties aren't ingested yet.

Nightly in `ahl-nightly.yml`/`echl-nightly.yml` after the penalty-shots step: xG, then skater, then goalie percentiles. Backfill a past season with `python hockeytech_shot_xg.py ahl 90 && python hockeytech_percentiles.py ahl 90 && python hockeytech_goalie_percentiles.py ahl 90` (ECHL: `echl 73`).

### `ahl_live_refresh.py`
Lightweight, frequent refresh of just `ahl_game_log`'s live-volatile fields (`game_state`, `game_status_code`, `home_score`, `away_score`, `ended_in`) for games in a ±1-day window around today.

**`ended_in` (2026-10):** `'OT'`/`'SO'` for a final that went past regulation, else null, read by `hockeytech_leagues.ended_in()` from scorebar's `GameStatusStringLong` ("Final OT"/"Final SO"). The short `GameStatusString` stored in `game_state` says "Final" for all three. Written here and by `hockeytech_stats.py`'s `fetch_game_log()`, for both AHL and ECHL; needs `docs/sql/hockeytech_game_log_ended_in.sql` run first. `pwhl_live_refresh.py` (a wrapper over the same `hockeytech_live_refresh.py` since 2026-10; the `PWHL` config's `ot_shootout_columns`) sets `pwhl_game_log.ot`/`shootout` from the same field instead, so a PWHL OT final shows the same night instead of after the nightly run. Run by hand via `live-score-refresh.yml` (`workflow_dispatch` only since 2026-10), separate from `ahl_stats.py`'s full nightly ingest.

**The Worker writes finals now (2026-10).** eyewall-poller's per-minute HockeyTech poll (`hockeytech.js` `pollGame`, `pwhl.js` `pollPWHLGame`) PATCHes `{league}_game_log` twice per game: live state and scores at puck drop, and `game_state` 'Final' / `game_status_code` / scores / `ended_in` when it sends the final push. The old `*/5` schedule of `live-score-refresh.yml` actually fired every 3–10 hours (GitHub cron lateness), so it was removed; the scripts stay as manual backfill tools for a game the Worker missed.

**Why this exists:** `ahl_stats.py` only runs once nightly (3:40 AM ET) and writes the whole season including future/scheduled games — nothing updates `game_state`/scores again until the following night. A game happening today would sit at whatever status the last nightly snapshot showed for the entire day, even after it goes live or finishes, meaning the Worker's per-minute live-game polling could never actually see a live game. This traced back to a real gap found while building AHL/PWHL live-tracking parity: `pwhl_game_log.game_state` had exactly the same problem, so `pwhl_live_refresh.py` was built as a companion fix in the same PR (#97) rather than an AHL-only patch.

**`game_status_code`** is HockeyTech's numeric `GameStatus` field from `scorebar` — a companion to the existing string `game_state` (`GameStatusString`). Needed because a not-yet-started game's `GameStatusString` is literally its scheduled clock time (e.g. `"7:00PM"`), not a state word, so string-only matching can't reliably distinguish "scheduled" from an unrecognized live state. Confirmed live: `1`=scheduled, `4`=final; `2`/`3` unconfirmed (no in-progress game observed during this build) — the Worker treats "not 1, not 4" as live rather than guessing the exact code. Requires `docs/sql/live_score_refresh_ddl.sql` (adds `game_status_code` to `ahl_game_log`/`pwhl_game_log` — `echl_game_log` got the column from day one in its own foundation DDL, no retrofit needed).

```bash
python ahl_live_refresh.py
```

### `ahl_news.py`
Fetches AHL news from RSS and POSTs to the Worker's `/ahl/news/ingest` endpoint. Runs from GitHub Actions (Cloudflare Workers IPs are blocked by most RSS sources — same reason `pwhl_news.py` runs from Actions). Same module as `pwhl_news.py` (`hockeytech_news.py`); AHL's sources need no keyword filter.

```bash
python ahl_news.py
```

**Sources — all 3 AHL-scoped by construction, unlike PWHL's, so no keyword filter (`AHL_KEYWORDS`) is needed anywhere in this file:** `theahl.com/feed` (the official league site — no PWHL equivalent exists, since pwhl.com has no news RSS at all), `thehockeywriters.com/category/ahl/feed/` (a dedicated AHL category feed), and `oursportscentral.com/feeds/l17.xml` (AHL press releases, league id 17 on that site — mirrors PWHL's `osc-pwhl` pattern on the same site).

### `hockeytech_milestones.py` (2026-10)
`pwhl_milestones.py` generalised over `League`, so AHL and ECHL get milestones (audit 2026-10-06 §8). Same shared `milestones` table and `milestone_type`/`event_key` values. AHL/ECHL rows have `is_pwhl = false`, `sport = 'ahl'|'echl'` and `season` = the HockeyTech season_id; NHL/PWHL rows are untouched. eyewall-poller filters AHL/ECHL on `sport` + `season`. The `sport` column comes from `docs/sql/2026-10-07_milestones_sport.sql`; until that's run, the AHL/ECHL upsert logs once and moves on. Differences from PWHL, all from the data:
- **Thresholds** are from real 2025-26 scoring (72 games; via the Worker's `/{league}/league-players`): season goals 20/30 (AHL 79/9 players reached them, ECHL 71/12) and season points 50/70 (AHL 63/2, ECHL 56/6).
- **No career milestones.** `{league}_player_seasons` only holds the seasons this pipeline has ingested, so summing it isn't a career total. A player's earlier seasons aren't there, so those totals would be wrong.
- **Shutouts** come from `{league}_goalie_game_box`, because goal rows don't name the goalie. The goalie must be his team's only one with ice time, and the opponent must have no goal rows at all, empty-net goals included.
- **Shootout attempts** (period 7) aren't counted as goals. A traded player's season total sums his team rows, and the milestone names the team he played for that night.

Nightly in `ahl-/echl-nightly.yml` after the Elo and playoff-odds steps, followed by `trivia_questions.py --sport ahl|echl` and the power rankings.

```bash
python hockeytech_milestones.py ahl --since 2026-10-02   # backfill the season so far
python hockeytech_milestones.py echl --game 24296        # single game (debug)
```

---

## AHL Season ID Map

| ID | Season | Type | Notes |
|----|--------|------|-------|
| 46 | 2004-05 | Regular | Earliest cleanly-listed season |
| 90 | 2025-26 | Regular | Most recent completed regular season |
| 92 | 2026 | Calder Cup Playoffs | 24 games, Apr-Jun 2026 |
| 94 | 2026-27 | Regular | Current (opened 2026-10-02) |

Confirmed live via `feed=modulekit&view=seasons`, 2026-08-29 — season_id is NOT sequential-by-year the way it might look (seasons back to 2004-05 exist). Never hardcode a "current" value here: it comes from the Worker's `/config/seasons` (`season_lookup.get_hockeytech_season()`), which `hockeytech_stats.resolve_current_season()` reads.

---

## ECHL Pipeline Modules

All ECHL modules use the same HockeyTech/LeagueStat vendor as AHL/PWHL (confirmed live 2026-08-30) and write to `echl_*` tables — the same `hockeytech_*.py` code as AHL with a different config (`client_code=echl`, `key=2c2b89ea7345cae8`, `league_id=1`, `site_id=0`, same base URL). Dedicated tables, same reasoning as AHL's own. Full DDL: `docs/sql/echl_new_tables_ddl.sql`/`docs/sql/echl_game_boxscore_ddl.sql` — both straight `ahl_` → `echl_` renames of AHL's DDL, confirmed live to have the identical data-shape ceiling (no shift data, no hit/faceoff/blocked_shot PBP events, hits/faceoffs hardcoded `"0"` in box scores). ECHL was deliberately scoped as a foundation + basic-display pass, NOT full AHL parity, in its first build — matching AHL's own two-pass history (foundation first, parity-with-PWHL as a later, separate pass).

**One real operational difference from AHL/PWHL/OHL/WHL/QMJHL, worth remembering if this key ever breaks:** ECHL's HockeyTech key is NOT exposed on echl.com's own site — the site was rebuilt on Laravel/Livewire and renders stats server-side, so the "open the network tab" recovery path AHL/PWHL use doesn't work here. This key was recovered from `sportsdataverse-py`'s league registry (`sportsdataverse/hockeytech/_leagues.py`) and independently re-verified live against the real feed. If it ever stops working, re-check that registry first — a network-tab hunt on echl.com will not work, for the same reason it didn't during the original investigation.

### `echl_stats.py`
Fetches rosters, skater/goalie/team stats, and game log. Same season resolution as `ahl_stats.py` (the Worker's `/config/seasons`, then `ECHL_SEASON`, then 73; the Worker picks the most recent started `career=1` season, not simply max `season_id`), and the same nightly upcoming-season game log (78, 2026-27).

```bash
python echl_stats.py                  # current season (live-resolved)
python echl_stats.py 73               # specific season_id (73 = 2025-26 Regular)
```

**One real field-shape difference from AHL, confirmed live 2026-08-30 (not assumed to transfer):** ECHL's `players` (skaters) `statviewfeed` view carries `team_name` (e.g. `"Kansas City Mavericks"`), NOT `team_code` the way AHL's (and ECHL's own goalie/team views) do — `fetch_skater_stats()` resolves `team_id` via ECHL's `team_id_by_name` map (in `hockeytech_leagues.py`) instead of the code map for that one view only. Goalie and team views both carry `team_code` normally.

`_modulekit_get()` was built with the fixed JSONP-unwrap guard (`if text.startswith("(") and text.endswith(")")`) from day one — this module is actually what originally surfaced AHL's own long-standing roster-fetch bug (see `ahl_stats.py`'s writeup above): a Florida Everblades player's `draft_status` field containing literal parentheses hit the identical corrupted-JSON symptom while this file was being written, which is what triggered re-examining (and fixing) `ahl_stats.py`'s copy of the same helper in the same PR (#98).

### `echl_game_boxscore.py`
Same purpose/shape as `ahl_game_boxscore.py` — per-game skater/goalie box scores from `gameSummary`. Same confirmed data wall: every skater's `hits`/`faceoffAttempts`/`faceoffWins`/`blockedShots`/`toi` reads exactly `0`/`"0:00"` regardless of real ice time (confirmed live, game 24296 — Wyatt McLeod has a real recorded shot but `toi: "0:00"`), not ingested at all. Goalie fields are real (confirmed: Hunter Jones 59:16 TOI / 28 SA / 5 GA / 23 SV, same game) and kept.

```bash
python echl_game_boxscore.py                # current season
python echl_game_boxscore.py 73             # specific season_id
python echl_game_boxscore.py --game 24296   # single game_id (debug)
```

### `echl_shot_events.py`
Same disjoint `shot`/`goal` event-pair structure as `ahl_shot_events.py` — confirmed live 2026-08-30 against a real game (24296: 81 events — `goalie_change` x4, `shot` x59, `penalty` x7, `goal` x11). Same confirmed absence of `blocked_shot`/`hit`/`faceoff` event types. Same coordinate canvas (confirmed live: x∈[36,579], y∈[12,282], matching AHL/PWHL's range). Built with the natural key already widened to include `x_raw`/`y_raw` from day one — AHL's own pipeline needed a follow-up migration for this (see `ahl_shot_events.py`'s writeup above); ECHL shipped correctly the first time.

```bash
python echl_shot_events.py                  # current season
python echl_shot_events.py 73               # specific season_id
python echl_shot_events.py --game 24296     # single game_id (debug)
```

### `echl_penalty_shots.py`
Same reasoning and shape as `ahl_penalty_shots.py` — reads the PBP `penaltyshot` event directly (confirmed live 2026-08-30, games 24320/24340, identical shape to AHL's: fully-resolved `shooter_team`, full shooter/goalie objects, no coordinates).

```bash
python echl_penalty_shots.py                # current season
python echl_penalty_shots.py 73             # specific season_id
python echl_penalty_shots.py --game 24320   # single game_id (debug)
```

### `echl_live_refresh.py`
Mirrors `ahl_live_refresh.py` exactly. Confirmed live 2026-08-30 that ECHL's own `modulekit&view=scorebar` has the identical `GameStatus`/`GameStatusString` shape as AHL's (1=scheduled, 4=final; 2/3 unconfirmed). **No DDL retrofit was needed for this module** — unlike AHL, `echl_game_log` already had `game_status_code` from the original foundation-pass DDL (`docs/sql/echl_new_tables_ddl.sql` included it from day one).

```bash
python echl_live_refresh.py
```

### `echl_news.py`
Mirrors `ahl_news.py`, with one real difference: only **2** sources exist for ECHL, not 3. `echl.com` has no discoverable RSS feed at all (confirmed live 2026-08-30: `/feed` and `/rss` both 404 — same Laravel/Livewire rebuild reason its HockeyTech key isn't network-tab-discoverable either).

```bash
python echl_news.py
```

**Sources:** `thehockeywriters.com/category/echl/feed/` (dedicated ECHL category feed) and OurSportsCentral's ECHL press-release feed — **league id 18, NOT 17 like AHL's** (searched for it live rather than assumed; league ids on that site aren't sequential-by-launch-date). Both ECHL-scoped by construction, no keyword filter needed.

---

## ECHL Season ID Map

| ID | Season | Type | Notes |
|----|--------|------|-------|
| 73 | 2025-26 | Regular | Last completed full season |
| 75 | 2026 | All-Star | |
| 76 | 2026 | Kelly Cup Playoffs | |
| 77 | 2026 | Preseason | |
| 78 | 2026-27 | Regular | Game log ingested nightly ahead of the opener |

Confirmed live via `feed=modulekit&view=seasons`, 2026-08-30. ECHL's playoffs-season label convention is `"{year} Kelly Cup Playoffs"` — a real, different format from AHL's bare `"{year} Playoffs"` string (checked directly against `echl.com` rather than assumed to transfer from AHL, a recurring lesson across every league addition in this system).

---

## Database Schema

### NHL Tables
| Table | Description |
|-------|-------------|
| `players` | Player master. `team` (current-team affiliation) added for the Combined Prediction Calibration work — was previously fetched per-team by `fetch_roster()` but discarded before the upsert, leaving no way to answer "which team is player X on right now" anywhere in the codebase |
| `player_seasons` | Per-player stats + WAR/RAPM/percentiles. 21 total percentile categories as of Session 81 (10 MoneyPuck-derived + 11 NHL box-score), each with a league-wide `pct_*`, plus `pct_*_conf`/`pct_*_div` conference/division-scoped variants (63 `pct_*` columns total). Unique on `(player_id, season, game_type)` — `team` was dropped from this key in Session 81 after it caused 338 duplicate rows in production, see `nhl_stats.py`'s writeup above |
| `goalie_seasons` | Per-goalie stats + GSAX/percentiles. Same `(player_id, season, game_type)` uniqueness fix as `player_seasons` (Session 81) |
| `team_seasons` | Per-team stats + `xgf_pct` + `roster_war_score` + `faceoff_win_pct` (Session 80 — from the same `team/summary` endpoint already fetched for PP%/PK%/shots-per-game, just previously unmapped) + `hits`/`penalties` season totals (Session 81, rolled up from `game_log`). Regular-season rows also carry standings (`division_abbrev`/`conference_abbrev`/`wildcard_sequence`/`regulation_wins`/`clinch_indicator`, Session 57) and computed playoff race (`magic_number`/`tragic_number`/`clinched`/`eliminated`, `playoff_race.py`) — all `NULL` for playoff rows |
| `game_log` | All-team game-by-game results (one row per team per game), including per-game `hits`/`penalties` (Session 81) |
| `shot_events` | League-wide shot coordinates |
| `game_shot_xg` | Each team's xG per game from `nhl_xg_model.py`, `all` and `5v5` (`game_shot_xg.py`); `{pwhl,ahl,echl}_game_shot_xg` hold the HockeyTech leagues' band-model totals |
| `shift_events` | Per-player shift times |
| `zone_starts` | OZ/DZ/NZ start counts |
| `player_score_state_dist` | Score state distribution weights |
| `skipped_games` | Games skipped per pipeline module |
| `rapm_validation` | RAPM validation history |
| `game_summaries` | AI post-game summaries |
| `game_predictions` | AI pre-game predictions |
| `player_scouting` | AI scouting blurbs |
| `player_narratives` | (Session 56) AI narrative blurbs keyed on `(player_id, season, team, narrative_type)` — supports multiple blurb types. Written by `ai_results_vs_process.py` (`narrative_type='results_vs_process'`) and `ai_line_chemistry.py` (`narrative_type='line_chemistry'`, one row per unit member). **Found broken 2026-07:** RLS was enabled on this table at some point after creation with zero policies attached, silently blocking every anon-key read (`eyewall-poller`'s `/player-results-vs-process`) while writes kept succeeding via the pipeline's service-role key — the feature had real content (1,092 rows) that nobody could actually see. Fixed by `docs/sql/player_narratives_rls_fix.sql` (adds the missing public-read policy); worth checking any other table for the same gap if this comes up again. |
| `game_scoring` | Goal-by-goal scoring data |
| `game_xg` | Per-game expected goals |
| `line_combinations` | Inferred lines and D pairs, all 32 teams (2026-07 — previously CAR-only) |
| `player_injuries` | (2026-09) NHL injury status from ESPN's injuries feed, current state only (full refresh each run), including body part/side/detail/return date — see `injuries.py` above |
| `player_injury_history` | (2026-09) Daily snapshots of `player_injuries`, one row per `(snapshot_date, team, player_name)` — see `injuries.py` above |
| `game_scratches` | (2026-09) One row per scratched player per game, classified healthy/injured/suspended/unknown — see `scratches.py` above |
| `nhl_transactions` | (2026-09) ESPN NHL transactions feed, one row per ESPN entry with keyword categories + trade counterparties — see `transactions.py` above; plus (2026-11) `source = 'wikipedia'` rows for trades ESPN misses, and `date_status` / `source_url` for corrected or unconfirmed dates — see `wiki_trades.py` |
| `draft_pick_history` | (2026-09) Every NHL draft pick since 1963 with its chain of owners (`pick_chain`), one row per `(draft_year, overall_pick)` — see `draft_history.py` above |
| `trades` | (2026-09) One row per NHL trade, paired from `nhl_transactions` entries — see `trade_trees.py` above |
| `trade_assets` | (2026-09) Every player / pick / consideration in each trade, picks resolved to the drafted player, `next_trade_id` linking to where it went next — see `trade_trees.py` above |
| `nhl_contracts` | (2026-10) One row per nhl-contracts dataset `contract_key` (players with an NHL id only), with `is_current`, `years_left`, `expiry_type` (+ `expiry_type_derived`) — see `nhl_contracts.py` above |
| `nhl_contract_seasons` | (2026-10) Per-season cap hit / salary structure per contract, with `player_id` and `team` denormalized — see `nhl_contracts.py` above |
| `nhl_contract_clauses` | (2026-10) NMC / NTC / M-NTC clauses per contract and season range — see `nhl_contracts.py` above |
| `nhl_contract_clause_status` | (2026-11) clause / none / none_likely / unknown per contract-season — see `nhl_contracts.py` above |
| `nhl_ltir` | (2026-11) Long-term injured reserve stints (active and past) with stated relief and source conflicts — see `nhl_contracts.py` above |
| `nhl_contract_gaps` | (2026-10) Current roster players the dataset has no public contract / money / structure for — see `nhl_contracts.py` above |
| `nhl_cap_limits` | (2026-10) Cap ceiling / floor / minimum salary per announced season (2026-27 only today) — see `nhl_contracts.py` above |
| `nhl_contracts_loads` | (2026-10) One row per successful dataset load; the latest row is the skip-check state — see `nhl_contracts.py` above |
| `playoff_odds` | (2026-09) Simulated playoff/division odds and projected points, one row per `(season, run_date, team)`, with a `change` explanation — see `playoff_odds.py` above |
| `playoff_odds_game_impacts` | (2026-09) Each team's playoff odds under each result of the next game-day's games (that game flipped in the same simulated seasons), one row per `(season, run_date, game_id, outcome, team)` — see `playoff_odds.py` above |
| `team_elo_ratings` | (2026-09) NHL Elo per team, full nightly replay — `elo_ratings.py` |
| `game_win_probs` | (2026-09) Pre-game Elo win probability per game, today's/tomorrow's games — `win_probs.py` |
| `prediction_scorecard` | (2026-09) Live + backtest grades, one row per model × kind × period — `prediction_scorecard.py` |
| `goalie_game_starts` / `goalie_start_probs` | (2026-09) Who started / probability each candidate starts the next game — `goalie_starts.py` / `starting_goalie.py` |
| `injury_games_lost` / `team_injury_impact` | (2026-09) Man-games and WAR lost — `injury_impact.py` |
| `projected_lines` | (2026-09) Next-game projected lines, replaced each run — `projected_lines.py` |
| `team_needs` | (2026-11) Lineup slots rated and ranked league-wide, replaced each run — `team_needs.py` |
| `trade_fit` / `trade_fit_players` | (2026-11) Which teams each player fits, tiers and reasons, replaced each run — `trade_fit.py` |
| `trade_candidacy` | (2026-11) Candidate signals and tier per player, Jan 1 to the deadline, replaced each run — `trade_candidacy.py` |
| `trade_candidacy_ai` | (2026-11) EyeWall AI paragraph per tiered trade candidate, keyed `(player_id, locale)`, with the `input_hash` that skips unchanged inputs — `ai_trade_candidacy.py` |
| `power_rankings_narratives` | Nightly rankings + AI narrative history |
| `special_teams_units` | PP/PK unit inference |
| `draft_rankings_2026` | NHL Central Scouting rankings |
| `draft_picks_2026` | Live/completed draft picks |
| `draft_pick_order_2026` | Pick order per team (NHL API, `draft_ingest.py --sync-pick-order` — Session 51; Tankathon-sourced before the 2026 draft concluded) |

### PWHL Tables
| Table | Description |
|-------|-------------|
| `pwhl_players` | Player master (player_id, first_name, last_name, position, team_id). **No season dimension** — `on_conflict="player_id"`, one row per player reflecting their current team assignment, not versioned historically. `on_roster` (2026-10, `docs/sql/2026-10-06_on_roster.sql`): true for players on their team's roster feed in the last nightly run, false for the team's other rows (released, sent down, traded), null if never marked; the Worker's Roster tab and call-up watch hide false. Shared by `ahl_players`/`echl_players` and written by `pipeline_common.OnRosterMarker`. An explicit-season backfill doesn't touch it. Until the column exists the ingest logs once per run and writes rosters without it. |
| `pwhl_player_seasons` | Per-player per-season stats (GP, G, A, PTS, shots, PP/SH/GW goals, +/-, PIM, shot_pct) |
| `pwhl_goalie_seasons` | Per-goalie per-season stats (GP, W, L, OTL, GAA, SV%, SO, saves, GA) |
| `pwhl_team_seasons` | Per-team per-season stats + PP%/PK%/special teams + Corsi/Fenwick + reg_wins/non_reg_wins |
| `pwhl_game_log` | Game results with scores, dates, venue, OT/SO flags |
| `pwhl_shot_events` | Shot coordinates (x_norm, y_norm), event_type, shooter_id, team_id, period, time; goal rows also carry `assist1_id`/`assist2_id`, `is_power_play`/`is_short_handed`/`is_empty_net`/`is_game_winning_goal`, `game_goal_id` (merged from gameSummary, Session 34 — NULL until merged). `is_penalty_shot` always `false` now (Session 42 — see `pwhl_penalty_shots` below) |
| `pwhl_pbp_events` | PBP events: faceoffs (homeWin string), hits, penalties, goalie changes |
| `pwhl_skater_game_box` | (Session 41, nightly since Session 50) Per-skater per-game box score: G/A/P, PIM, +/-, faceoff attempts/wins, shots, hits, blocked_shots, toi_seconds, position_raw/position_group, starting/status. Sourced from `gameSummary`'s `homeTeam`/`visitingTeam.skaters[]` |
| `pwhl_goalie_game_box` | (Session 41, nightly since Session 50) Per-goalie per-game box score: G/A/P, PIM, +/-, faceoff attempts/wins, toi_seconds, shots_against, goals_against, saves, starting/status. Sourced from `gameSummary`'s `homeTeam`/`visitingTeam.goalies[]` |
| `pwhl_penalty_shots` | (Session 42) Penalty shots (makes + misses), no coordinates: game_id, season_id, team_id, player_id (shooter), goalie_id, period_id, time_seconds, is_goal. Sourced from `gameSummary.penaltyShots`, not PBP |
| `pwhl_goal_on_ice` | (Session 42) On-ice skater roster per goal, one row per (game_goal_id, player_id): team_id, on_ice_for, is_power_play/is_short_handed/is_empty_net/is_penalty_shot. Sourced from `gameSummary`'s `plus_players[]`/`minus_players[]` |
| `pwhl_salaries` | Player salary data from PWHLPA PDF (first_name, last_name, player_id, team_id, salary, season) |
| `pwhl_game_summaries` | AI post-game summaries (PWHL) (no current writer in this repo or the Worker — legacy/empty) |
| `pwhl_game_predictions` | AI pre-game predictions (PWHL) (no current writer in this repo or the Worker — legacy/empty) |
| `pwhl_player_scouting` | AI scouting blurbs (PWHL) (no current writer in this repo or the Worker — legacy/empty) |
| `pwhl_power_rankings_narratives` | PWHL power rankings + AI narrative history, written by `hockeytech_power_rankings.py --narratives` since 2026-10, alongside `pwhl_power_rankings` |
| `pwhl_team_elo_ratings` / `pwhl_game_win_probs` / `pwhl_playoff_odds` / `pwhl_power_rankings` | (2026-09/10) Same shape as the AHL tables — `hockeytech_elo.py` / `hockeytech_playoff_odds.py` / `hockeytech_power_rankings.py` |
| `pwhl_seasons` | PWHL season metadata |
| `pwhl_teams` | PWHL team master. **`pwhl_players.team_id` has a foreign key constraint against this table** — a new team_id (e.g. an expansion team) must be seeded here first, or `fetch_roster()`'s upsert fails with a `23503` FK violation. Not automated: insert the `pwhl_teams` row by hand (SQL editor) before the first roster fetch for a new team_id. |
| `pwhl_shift_events` | PWHL shift events (sparse — no player_change in HockeyTech PBP; see [Known Limitations](#known-limitations)) (no current writer in this repo or the Worker — legacy/empty) |
| `pwhl_skipped_games` | Games skipped per PWHL pipeline module |

### AHL Tables
| Table | Description |
|-------|-------------|
| `ahl_players` | Player master. `on_roster` as in `pwhl_players` (set by `hockeytech_stats.fetch_roster()` on the nightly run). Unlike `pwhl_players`, carries a real `weight_lbs` (AHL's roster feed has real weight data; PWHL's is always `"0"` and never ingested there) |
| `ahl_player_seasons` | Per-player per-season stats (GP, G, A, PTS, +/-, PIM, shots, PP/SH goals). No `shot_pct`/`pp_assists`/`sh_assists` columns — confirmed absent from AHL's `players` view entirely, not just occasionally null |
| `ahl_goalie_seasons` | Per-goalie per-season stats (GP, W/L/OTL, SV%, GAA, shutouts, TOI as HockeyTech's `MM:SS` text) |
| `ahl_team_seasons` | Per-team per-season stats + PP%/PK%/special-teams counts. `wins` is already the season total (no `regulation_wins`/`non_reg_wins` split needed, unlike PWHL); `ot_losses`/`shootout_losses` are separate columns, unlike PWHL's combined `non_reg_losses` |
| `ahl_game_log` | Game results/schedule from `feed=modulekit&view=scorebar` (a different view from PWHL's `schedule`) — `game_status_code` (numeric HockeyTech `GameStatus`) added via `docs/sql/live_score_refresh_ddl.sql` for live-game tracking |
| `ahl_shot_events` | Shot coordinates (`x_norm`/`y_norm`), `event_type` ('shot'\|'goal'). Goal rows carry `assist1_id`/`assist2_id`/PP/SH/EN/GWG flags directly from the PBP `goal` event — no PWHL-style `gameSummary` merge needed. Natural key includes `x_raw`/`y_raw` (see `ahl_stats.py`'s writeup above — a real production Postgres 21000 crash without it) |
| `ahl_penalty_shots` | Penalty shots (makes + misses), no coordinates — sourced directly from the PBP `penaltyshot` event (unlike PWHL, which needs `gameSummary`) |
| `ahl_goal_on_ice` | (2026-10) Skaters on the ice for each goal, one row per `(game_goal_id, player_id)`, same shape as `pwhl_goal_on_ice` — `hockeytech_goal_on_ice.py` |
| `ahl_skater_game_box` | Per-skater per-game box score: G/A/P, PIM, +/-, shots. No hits/faceoff/blocked-shots/TOI columns — confirmed always 0/`"0:00"` in the source feed |
| `ahl_goalie_game_box` | Per-goalie per-game box score: G/A/P, PIM, TOI (real data), shots/goals against, saves |
| `ahl_player_xg` | (2026-10) Shot-location xG proxy per (player, team, season): attempts, goals, `xg_for`, `finishing` — `hockeytech_shot_xg.py` |
| `ahl_player_percentiles` | (2026-10) Skater percentiles per game played (`pct_goals`/`pct_a1`/`pct_penalties`/`pct_finishing`, `rate_basis_per_gp`) — `hockeytech_percentiles.py` |
| `ahl_goalie_percentiles` | (2026-10) Goalie GSAx, HD/MD SV% and percentiles per game played — `hockeytech_goalie_percentiles.py` |
| `ahl_team_elo_ratings` / `ahl_game_win_probs` / `ahl_playoff_odds` / `ahl_power_rankings` / `ahl_power_rankings_narratives` | (2026-09/10) Elo ratings, pre-game win probabilities, playoff odds, power rankings and EyeWall AI narratives — `hockeytech_elo.py` / `hockeytech_playoff_odds.py` / `hockeytech_power_rankings.py` (PWHL and ECHL have the same five) |
| `ahl_skipped_games` | Games skipped per AHL pipeline module (mirrors `pwhl_skipped_games`) |

### ECHL Tables
| Table | Description |
|-------|-------------|
| `echl_players` | Player master, same shape as `ahl_players` (real `weight_lbs`) |
| `echl_player_seasons` | Per-player per-season stats, same shape as `ahl_player_seasons` |
| `echl_goalie_seasons` | Per-goalie per-season stats, same shape as `ahl_goalie_seasons` |
| `echl_team_seasons` | Per-team per-season stats, same shape as `ahl_team_seasons` |
| `echl_game_log` | Game results/schedule, same `scorebar` source as AHL. `game_status_code` was included from day one in the original foundation DDL — no retrofit needed here, unlike AHL |
| `echl_shot_events` | Same shape as `ahl_shot_events`; natural key already includes `x_raw`/`y_raw` from day one (built after AHL's own fix was known) |
| `echl_penalty_shots` | Same shape as `ahl_penalty_shots` |
| `echl_goal_on_ice` | (2026-10) Same shape as `ahl_goal_on_ice` |
| `echl_skater_game_box` | Same shape as `ahl_skater_game_box`, same confirmed hits/faceoff/TOI-always-zero gap |
| `echl_goalie_game_box` | Same shape as `ahl_goalie_game_box` |
| `echl_player_xg` / `echl_player_percentiles` / `echl_goalie_percentiles` | (2026-10) Same shape as the AHL tables |
| `echl_team_elo_ratings` / `echl_game_win_probs` / `echl_playoff_odds` / `echl_power_rankings` / `echl_power_rankings_narratives` | (2026-09/10) Same shape as the AHL tables |
| `echl_skipped_games` | Games skipped per ECHL pipeline module |

### Shared Tables (all leagues, one table)

| Table | Description |
|-------|-------------|
| `milestones` | Every league's milestones; NHL/PWHL by `is_pwhl`, AHL/ECHL by `sport` + `season` (`docs/sql/2026-10-07_milestones_sport.sql`) |
| `social_posts` | One row per platform per post (`platform, post_key`); a post already published to a platform is never re-published |
| `social_post_facts` | Cherry Picked facts already posted, for the 28-day rotation — `cherry_picked.py` |
| `trivia_questions` | (Session 92) Daily trivia — one row per `(question_date, tier, sport, team)`, `team` defaults to `'ALL'` for easy/hard so the unique constraint enforces one question per exact scope per day. Public-read, no owner (same RLS posture as `player_narratives`) — see [Daily Trivia](#daily-trivia). `tier='easy'`/`'medium'` written nightly by `trivia_questions.py`; `tier='hard'` is hand-inserted directly in the Supabase SQL editor. |
| `trivia_answers` | (Session 92) Signed-in users' trivia answers — `auth.uid()`-scoped RLS, same posture as `user_preferences` below. **Not written by this pipeline** — the frontend writes directly via the Supabase JS client (the one deliberate exception to "the frontend never talks to Supabase directly," same as `user_preferences`). Documented here because its DDL lives in this repo's `docs/` folder alongside every other schema reference. |
| `user_preferences` | (Session 90-91) One row per signed-in user — `favorite_team`/`favorite_sport`, `followed_teams`, `preferred_locale`, synced from the frontend's Settings. **Not written by this pipeline** — same Supabase-Auth-direct exception as `trivia_answers` above. DDL: `docs/sql/session90_user_preferences_table.sql` + `docs/sql/session91_favorite_sport_column.sql` (`favorite_sport` widened to the AHL/ECHL by `docs/sql/favorite_sport_all_leagues.sql`), `docs/sql/followed_teams_column.sql`, `docs/sql/session101_preferred_locale_column.sql`; account deletion RPC: `docs/sql/delete_own_account_rpc.sql`. |

---

## GitHub Actions Workflows

| Workflow | Schedule | Description |
|----------|----------|-------------|
| `nightly.yml` | Worker dispatch 07:00 UTC; cron 07:00 UTC fallback | NHL-only pipeline (`run.py`, then `milestones.py`, then an informational Ruff lint that can't block ingest — `ci.yml` is the real gate) — `run.py`'s AI sub-pipeline now includes `trivia_questions.py --sport nhl` (Session 92) alongside `ai_summaries`/`ai_scouting`/`ai_results_vs_process`/`ai_line_chemistry`/`ai_trade_candidacy` |
| `pwhl-nightly.yml` | Worker dispatch 07:20 UTC; cron fallback | PWHL stats/rosters, shot events, PBP events, game box scores, skater + goalie percentiles, milestones, news, daily trivia, power rankings, Elo, playoff odds, upcoming schedules (order below). `trivia_questions.py --sport pwhl` (Session 92) is the first-ever AI-generation step in this workflow. `workflow_dispatch` accepts an optional `season_id` (2026-10), passed to every per-season step, so a playoff round can be backfilled from GitHub (`gh workflow run pwhl-nightly.yml -f season_id=<id>`) |
| `ahl-nightly.yml` | Worker dispatch 07:40 UTC; cron fallback | AHL news, stats/rosters/standings, per-game box scores, goal on-ice, shot events, penalty shots, xG + percentiles, Elo, playoff odds, milestones, trivia, power rankings (order below). `workflow_dispatch` accepts an optional `season_id` to backfill a specific season (added after AHL's entire 2025-26 regular season was found to have never been ingested — see `ahl_stats.py` above) |
| `echl-nightly.yml` | Worker dispatch 08:00 UTC; cron fallback | Same step order and `season_id` input as `ahl-nightly.yml` (order below) |
| `ai_pipeline.yml` | Worker dispatch 14:00 UTC; cron fallback | Morning job: `ai_predictions.py`. A bare dispatch (the Worker's) runs the morning job only (`job` input defaults to `morning`). The night job (summaries, scouting, results-vs-process, trade candidacy paragraphs) has no schedule, since `run.py` already runs those every night; run it by hand with `-f job=night` or `-f job=all` |
| `live-score-refresh.yml` | Manual only (2026-10) | Runs `ahl_live_refresh.py` + `pwhl_live_refresh.py` + `echl_live_refresh.py`. The Worker now writes live state and finals to `{league}_game_log` itself (see `ahl_live_refresh.py` above); this is a manual backfill for a game it missed. Its old `*/5` cron fired every 3–10 hours in practice |
| `sbnation-ingest.yml` | Every 4 hours | 24 SBNation/Vox team-blog RSS/Atom feeds → Worker `/atom/ingest` (Session 61 — was `reddit-ingest.yml`, ran every 30 min and also fetched 32 subreddits despite Reddit having blocked GH Actions runner IPs the whole time; dropped the dead Reddit half and cut the cadence. Expanded from 5 to 24 feeds in the news ingestion investigation session — covers 28 of 32 NHL teams now, up from 5) |
| `social-posts.yml` | Worker dispatch at each post's slot (2026-10-15); 36 crons (18 posts + backups) fallback, plus `announce` on its own 2 daily crons | Instagram + Facebook posts, see `social_posts.py` above |
| `tankathon-sync.yml` | Weekly (Tue 8am ET) | `draft_pick_order_2026` sync from NHL API results (Session 51; runs `draft_ingest.py --sync-pick-order`, despite the filename — Tankathon is no longer this table's source) |
| `meta-token-check.yml` | Weekly (Mon 12:00 UTC) | `social_posts.py check`: Meta Page token reaches the Page and Instagram, and neither the token nor its data access ends within 14 days (2026-10) |
| `draft-ingest.yml` | Jun 26 + Jun 27 | Live NHL draft pick polling loop |
| `ci.yml` | Every PR | Ruff check + format check + pytest; `pip-audit -r requirements.txt` (runtime dependencies only, fails on any known advisory); `dependency-review` job (PRs only) fails a PR whose added or changed dependencies, actions included, carry a high or critical advisory |

Every action is pinned to a full commit SHA with its version in a comment (`uses: actions/checkout@<sha> # v7.0.1`); Dependabot's `github-actions` entry in `.github/dependabot.yml` opens the weekly bump PRs. Workflow inputs, step outputs and secrets reach `run:` scripts through `env:` (`"$SEASON_ID"`, `$POLL_SECRET`), never as `${{ }}` inside the script, so a value can't be read as shell. Every workflow declares a top-level `permissions:` block for `GITHUB_TOKEN` (`contents: read`, plus `actions: read` in the six that need it; #226). Logs of this public repo are public: don't echo API responses that list account resources (`draft-ingest.yml` prints only whether its KV namespace lookup worked).

### HockeyTech nightly step order (AHL / ECHL / PWHL)

The steps as they run in each workflow. Steps marked † have `if: !cancelled()`, so they still run after an earlier step failed (they read nothing the failed step would have written that night, or tolerate yesterday's copy).

`ahl-nightly.yml` and `echl-nightly.yml` (identical order; `{l}` = `ahl`/`echl`):

1. `{l}_news.py`
2. `{l}_stats.py` (rosters, player/goalie/team stats, game log)
3. `{l}_game_boxscore.py`
4. `hockeytech_goal_on_ice.py {l}`
5. `{l}_shot_events.py`
6. `{l}_penalty_shots.py`
7. `hockeytech_shot_xg.py {l}`
8. `hockeytech_percentiles.py {l}`
9. `hockeytech_goalie_percentiles.py {l}`
10. `hockeytech_elo.py {l}` †
11. `hockeytech_playoff_odds.py {l}` † (reads the ratings step 10 wrote)
12. `hockeytech_milestones.py {l}`
13. `trivia_questions.py --sport {l}`
14. `hockeytech_power_rankings.py {l} --narratives` †

`pwhl-nightly.yml`:

1. `pwhl_news.py`
2. `pwhl_stats.py` (rosters, player/goalie/team stats, game log)
3. `pwhl_shot_events.py`
4. `pwhl_stats.py --gw-goals-rollup-only`
5. `pwhl_pbp_events.py`
6. `pwhl_stats.py --shot-totals-only`
7. `pwhl_game_boxscore.py`
8. `pwhl_goal_on_ice.py`
9. `pwhl_penalty_shots.py`
10. `pwhl_stats.py --toi-rollup-only`
11. `pwhl_shot_xg.py`
12. `pwhl_percentiles.py`
13. `pwhl_goalie_percentiles.py`
14. `pwhl_milestones.py`
15. `trivia_questions.py --sport pwhl`
16. `hockeytech_power_rankings.py pwhl --narratives` †
17. `hockeytech_elo.py pwhl` †
18. `hockeytech_playoff_odds.py pwhl` † (reads the ratings step 17 wrote)
19. `pwhl_stats.py --upcoming-game-logs` †

The per-season steps take the workflow's optional `season_id` input; news, Elo, playoff odds, milestones, trivia, power rankings and the upcoming-schedules step resolve their own season (or need none).

### Pipeline scheduling (2026-10)

GitHub's cron runs 3–8 hours late for this repo (the 07:00 UTC nightlies started 12:00–16:40 UTC in October 2026), so the five daily workflows above are **dispatched by the Worker's minute cron** (eyewall-poller `src/dispatch.js`, which needs the `GITHUB_DISPATCH_TOKEN` Worker secret: a fine-grained PAT with Actions: write on this repo). Each keeps its `schedule:` as a fallback, and the fallback's first step, "Skip if already ran today", ends the run when `gh run list` finds a successful run of the same workflow since 00:00 UTC. A `workflow_dispatch` run never skips. Until the Worker secret is set, the cron fallbacks run exactly as before.

`social-posts.yml` is **Worker-dispatched too** (2026-10-15; GitHub had been starting it 4–5 hours late, so the 15:30 UTC winners card went out near 19:30 UTC). The Worker dispatches every post kind's first slot and its backup an hour later, on the weekdays in the workflow's schedule comment, each with `-f kind=<kind> -f dry_run=false` (the input defaults to true on a dispatch). A slot is only dispatched within 45 minutes of its time, and posts go out at least 5 minutes apart, because the workflow's concurrency group keeps one pending run and cancels it when another queues. The 36 crons stay as the fallback. A scheduled run later the same day finds the post already in `social_posts` and exits, and if the dispatched runs found stale data (exit 1), the fallback is one more retry. GitHub has also started these crons 10–14 hours late, past midnight ET, where the scripts' "today" is the next day: daily posts failed on stale data and date-keyed weekly posts were published twice (9 duplicates, 2026-11-24 to 12-10). So the workflow's first step skips (exit 0, nothing posted or reported) a scheduled run that starts before 14:00 UTC, the earliest cron; `announce`, which has no Worker slot and isn't date-keyed, is exempt. Adding or moving a post means changing both the workflow's crons and `SOCIAL_SLOTS` in eyewall-poller's `src/dispatch.js`. The Worker records each kind's latest dispatch under `health:ops:dispatch-social-posts.yml:<kind>`.

Every writer workflow has `concurrency: { group: <workflow>, cancel-in-progress: false }`, so a manual dispatch that overlaps a late scheduled run queues instead of double-running the delete-then-insert writers (`line_combinations.py`, `projected_lines.py`, `injuries.py`, `special_teams.py`), and every job has a `timeout-minutes`.

**Failure alerts:** every workflow except `ci.yml` ends with a "Notify on failure" step that POSTs `{source: "<workflow file>", status: "failure", title, body: <run url>, url: <run url>}` to the Worker's `/ops/notify`, with the secret in an `X-Poll-Secret` header (secrets `WORKER_URL`, falling back to the production Worker URL, and `EYEWALL_POLL_SECRET`, which must equal the Worker's `POLL_SECRET`; a mismatch makes the step fail with a 401). No workflow puts a secret in a URL: a query string lands in Cloudflare's request logs and breaks on URL-special characters. The Worker records it under `health:ops:<workflow>` (shown on `/admin/health`) and sends a push to the devices subscribed to ops alerts, at most one per workflow per 30 minutes. A matching "Report success" step posts `status: "ok"` on a clean run, which clears the record (the Worker never pushes for an ok). `ci.yml` is left out: a failing PR check is the author's feedback, not an ops event.

---

## October Season Prep

**Most of this is now automatic (2026-07)** — `NHL_SEASON`, `PWHL_SEASON`, `CURRENT_SEASON`/`PWHL_CURRENT_SEASON` in the frontend, the Worker's own internal season usage, and `MP_SEASON`/`SEASON_LABEL` all resolve live via `season_lookup.py`/`seasons.js`. See [Live Season Resolution](#live-season-resolution). What's left:

### NHL
1. ~~Update `NHL_SEASON` GH Actions secret~~ — automatic now (fallback only, safe to leave stale)
2. ~~Update `MP_SEASON` in `moneypuck.py`~~ — automatic now, derived from `NHL_SEASON`
3. Run `python tankathon_ingest.py` for new draft year — still manual, unrelated to season resolution

### PWHL
1. ~~Update `PWHL_SEASON` GH Actions secret~~ — automatic now (fallback only)
2. ~~Update `SEASON_YEAR_MAP` in `pwhl_stats.py` / `PWHL_SEASON_TYPE_MAP` in `season_lookup.py`~~ — current season's entry fills in live now; only needed if a *historical* season_id ever needs correcting
3. ~~Update `PWHL_CURRENT_SEASON` in frontend `pwhlConfig.js`~~ — automatic now, fetched from the Worker at app boot
4. ~~Add expansion team IDs to `pwhlConfig.js`~~ — done 2026-07 (DET=10, HAM=11, LV=12, SJS=13)
5. Run `python pwhl_salaries.py` when PWHLPA publishes the new salary guide — still manual
6. Run backfill for the new season: `python pwhl_stats.py {new_season_id}` — still manual (this is a real data ingest, not a config flip)
7. **New for future expansion waves:** if HockeyTech assigns a new team_id mid-cycle again, remember the `fetch_roster()` season-mismatch gotcha above — roster data needs the literal current/preseason season_id, not `PWHL_SEASON`, and `pwhl_teams` needs the new team_id seeded before `fetch_roster()` can succeed at all (FK constraint). Also bust the Worker's KV cache for the new team+season combos *after* confirming the backfill actually succeeded, not before — busting first just repopulates the same stale/empty entry if the data isn't there yet.

### AHL / ECHL
Both leagues resolve through the Worker (`season_lookup.get_hockeytech_season()` / `get_hockeytech_seasons()`); `AHL_SEASON`/`ECHL_SEASON` are fallback-only, same as `NHL_SEASON`/`PWHL_SEASON`. The nightly run also writes the next regular season's game log (`--upcoming-game-logs`, 2026-10). A `workflow_dispatch -f season_id=<id>` backfill is still needed for a season the resolver has moved past (e.g. a just-finished regular season once playoffs are current) — see `ahl_stats.py`'s "2025-26 regular season never ingested" writeup above for why this matters in practice. AHL 2026-27 (94) opened 2026-10-02; ECHL 2026-27 is season 78. No salary source, no shift/Corsi/WAR data for either league — see [Known Limitations](#known-limitations).

---

## RAPM Methodology

True RAPM via ridge regression (alpha=2500):
- **Pool:** 3-year rolling window (~420k 5v5 shot attempts, all 32 teams), regular-season games only (playoff RAPM is a separate fit, 60-minute floor, shrunk toward the regular season)
- **Formulation:** Signed xG differential; zone-start adjusted
- **Minimum sample:** 150 min EV ice time
- **Validation:** r ≥ 0.85 vs Evolving Hockey; YoY stability r=0.90 (measured before the #168 sign fix — re-run `validate_rapm.py` and update)
- **Target and scale (2026-11):** `--target bands|model` picks the per-attempt xG (`nhl_shot_xg.py`'s bands, every attempt; or `nhl_xg_model.py`, unblocked attempts, each game scored as a whole) and `--scale fixed|measured` the per-60 multiplier (`SHOTS_PER_60` = 25, or the pool's measured rows per 60 minutes of 5v5 play, about 116-122 for the bands and 84-87 for the model over 2023-24..2025-26). Defaults are still `bands` / `fixed`: on `scripts/backtest/backtest_rapm_target.py` the model target predicted next-season on-ice goal differential a little better (0.305 vs 0.299) but repeated season to season less well (0.447 vs 0.526), so it missed the switch rule set before the run (`docs/rapm_target_backtest_results.md`). Keyset page reads retry a dropped connection (4 tries).
- **Stint design (the default since 2026-11-20):** `rapm.py` runs `rapm_stints.py`, the standard RAPM design (`rapm-rework-scope-2026-11-20.md`): rows are 5v5 stints (the same ten skaters on, goalies left out), two per stint with offence and defence columns plus home / leading / trailing covariates, target = the attacking team's xG/60 (`nhl_xg_model.py` by default) weighted by the stint's seconds. Coefficients are xG/60 directly (no per-60 constant); writes `rapm` (net = offence - defence), `rapm_off`, `rapm_def` (needs `docs/sql/2026-11-20_rapm_off_def.sql`) and `rapm_toi_min` as 5v5 minutes. Playoff RAPM shrinks toward the regular season's offence and defence. `STINT_ALPHA` (3e5) is what cross-validation chose in two of three seasons. `scripts/backtest/backtest_rapm_design.py` (step 2) scored it against production on held-out stints and next season: it met all three parts of the pre-set ship rule (held-out goals skill 0.0035 vs 0.0022, xG skill 0.0015 vs 0.0012, players who changed teams 0.207 vs 0.188; `docs/rapm_design_backtest_results.md`). Default since 2026-11-20 (`RAPM_DESIGN`; `--design attempts` runs the old per-attempt design). Offence and defence are each centred on 0 over the rated players. If `rapm_off`/`rapm_def` don't exist yet, `write_rapm` logs once and writes `rapm` alone. A 3-season pool is ~1.3M stints; the fit takes ~20 s. Covered by `test_rapm_stints.py`.

**Known limitations:**
- ~~Draisaitl/Makar rank anomalously low due to dominant linemate collinearity~~ — not a model artifact: `validate_rapm.py`'s `KNOWN_ELITE` had the wrong NHL ids for 9 of 11 players (2026-05-30 to 2026-11-23), so the check ranked Marner, Pionk and others under those names. With the right ids all 11 clear the 60th percentile in 2025-26 and 2026-27; the check now verifies each id's name in `players`.
- Non-primary-team players have high variance (only 2-5 games in pool)

---

## Known Limitations

- **PWHL news:** CF datacenter IPs blocked by some RSS sources; `pwhl_news.py` (GH Actions) fetches successfully every night. Session: news ingestion investigation found the real gap wasn't the sources — `/pwhl/news/ingest`'s KV write used a 30min TTL for a once-nightly job, so the real articles it found were only ever visible for 30 minutes a day. Fixed to 25hr, and the Worker's own on-demand `fetchPWHLNews()` now merges with (rather than overwrites) whatever this nightly job already wrote. Also swapped the broken `espn-pwhl` source (ESPN has no working hockey/PWHL RSS category at all) for The Athletic's dedicated women's-hockey feed.
- **PWHL Corsi/Fenwick:** No missed shots in HockeyTech — FF% is SOG-based proxy only.
- **RAPM linemate collinearity:** Documented in `validate_rapm.py`.
- **Contracts / cap space:** contract figures come from the open nhl-contracts dataset (`nhl_contracts.py`), which covers 92% of current roster players (82% with a cap hit) and has no retained salary, buyouts or LTIR, so a team's cap space cannot be computed; the same contract can also appear under an id-keyed and a name-keyed row. See `nhl_contracts.py` above.
- **Transactions/Injuries:** the NHL API has neither; both come from ESPN's unofficial site API (`injuries.py`, `transactions.py`), which has no player ids (name matching), can carry stale injury entries, and blocks custom User-Agents. ESPN's trade coverage is incomplete and its 2021-01..2024-06 dates run ~5 days early; `wiki_trades.py` fills trades and corrects their dates from Wikipedia's cited lists, but non-trade moves in that window keep ESPN's date (flagged `espn_early`), and waiver claims missing from ESPN aren't filled. See those modules above.
- **Reddit ingest:** removed (Session 61) rather than fixed — GH Actions IPs blocked by Reddit, new app registration blocked by Responsible Builder Policy, and every 30-min cron run was pure wasted GH Actions minutes with zero working output. Re-confirmed live (Session: news ingestion investigation) with a real GH Actions runner — still a 403 bot-block page. The per-team `TEAM_NEWS_SOURCES` reddit-* entries and the now-permanently-no-op `/reddit/ingest` route (both in `eyewall-poller`) were removed in the same session; 25 teams had reddit as their *only* team-specific source, and 21 of those 25 got a real replacement blog instead (see `sbnation-ingest.yml`'s comment for the list). MIN/STL/SEA/UTA still have no team-specific blog source at all (28 of 32 teams now do). Revisit Reddit only if a workaround surfaces; not planned for October 2026.
- **PWHL WAR/RAPM:** not built. HockeyTech PBP has no `player_change` events (checked June 2026), but `modulekit&view=gameshifts` returned populated shifts for a PWHL control game during the 2026-08 AHL/ECHL investigation (next bullet). Nothing ingests that view yet; check its coverage across PWHL seasons before scoping shift-based RAPM.
- **AHL/ECHL WAR/RAPM/Corsi: not buildable, a harder wall than PWHL's own shift-data gap, no revisit date set.** Confirmed live (2026-08-28/29: 4 AHL games across 3 seasons including the 2025 Calder Cup Finals G5, and 5 ECHL games) that `modulekit&view=gameshifts` returns `{"home":[],"visitor":[]}` for every real game tested — verified against a real PWHL control game (which DOES return populated shifts through the identical request shape), so this isn't a request-shape mistake on this pipeline's part. AHL/ECHL's PBP also has no `hit`/`blocked_shot`/`faceoff` event types at all (only `goal`/`shot`/`penalty`/`goalie_change`/`penaltyshot` confirmed present across 16+ games each) — the box-score schema even carries `faceoff_wins`/`faceoff_attempts`/`hits` fields per player, but they're hardcoded `"0"` in every game checked for both leagues, confirming it's genuinely not charted, not a PBP-only omission. Consequence: not even attempts-based Corsi/Fenwick is computable for either league, only shots-on-goal + goals — parity with a plain box score, not an advanced stat. Unlike PWHL's shift gap, there's no known future HockeyTech data source that would unblock this, so no revisit date is set.
- **No AHL/ECHL salary data source exists anywhere** — no PWHLPA-equivalent salary guide has been found for either league.
- **AHL/ECHL `_modulekit_get()` JSONP-unwrap bug ("the roster-fetch mystery"), RESOLVED 2026-08-30:** the unwrap logic treated the first `"("` anywhere in a `modulekit` response as a JSONP wrapper's open-paren and the last `")"` as its close, but `modulekit/roster` responses are plain JSON and routinely contain literal parentheses in real field values (e.g. a `draft_status` string like `"Prince George Cougars (WHL) (College) 2019"`), corrupting otherwise-valid JSON. Silently broke ~23 of 32 AHL teams' roster fetches per nightly run for weeks; three earlier diagnostic PRs (#91/#92/#93) each guessed the wrong failure shape before this was found while building `echl_stats.py`. Fixed in both `ahl_stats.py` and `echl_stats.py` by only stripping parens when the response actually starts/ends with them (PR #98). See `ahl_stats.py`'s README writeup above for the full history.
- **`ahl_shot_events`/`echl_shot_events` same-second-shot collision:** two shots by the same player in the same recorded second are real (confirmed live) and crash a same-batch upsert with Postgres error `21000` unless the natural key includes `x_raw`/`y_raw` — the same failure mode `pwhl_shot_events.py` already solved this way. AHL needed a follow-up migration (`docs/sql/ahl_shot_events_constraint_fix.sql`) after hitting this in a real production run; `echl_shot_events.py` shipped with the wider key from day one.
- **Ruff formatting is a repo-wide CI gate, not per-league:** a new `echl_*.py` file that didn't match ruff's canonical line-wrapping for two chained Supabase query-builder calls broke the completely unrelated NHL nightly workflow's `ruff format --check .` step — that gate runs against the whole repo regardless of which league's files changed. Fixed via `ruff format .` pinned to the workflow's exact version (0.15.20), pure formatting, no logic change (PR #99). Run `ruff check .`/`ruff format --check .` locally before committing any new file to this repo, regardless of which league it's for. Since 2026-10 the NHL nightly's Ruff step runs *after* ingest with `continue-on-error: true`, so a formatting nit can no longer skip a night of data; `ci.yml` gates every PR with the same pins.
- **HockeyTech boolean fields:** gameSummary's `properties` booleans arrive as strings (`"true"`/`"false"`), not JSON booleans — confirmed Session 34 via `pwhl_shot_events.py`'s gameSummary merge (a naive `bool(val)` marked every goal `true` for every flag). `gameCenterPlayByPlay`'s `isPowerPlay`/`isBench` on penalty events appear to be real JSON booleans by contrast (real `False` values already observed in production, pre-Session-34). Check any new HockeyTech boolean field against real data before trusting a bare `bool()` call on it.
- ~~`pwhl_milestones.py` undocumented~~ — resolved 2026-08-13: both `milestones.py` (NHL) and `pwhl_milestones.py` (PWHL) now have their own README sections. Same session found and fixed a real bug this gap likely helped hide: PWHL wrote shorthanded goals as `milestone_type: "shorthanded_goal"` while NHL wrote `"sh_goal"` — the one unintentional divergence out of every shared milestone type — which silently broke the frontend's icon/label lookup and detail-line rendering for every PWHL shorthanded goal. Also added current-season filtering to the Worker's `/milestones` and `/milestones/latest` routes (see `eyewall-poller`'s README) after a stale prior-season milestone sat as the *only* NHL row in the table for over a month with nothing newer to push it off.
- **Cache-busting order matters (learned 2026-07):** busting the Worker's KV cache *before* confirming the underlying data fix has actually landed just repopulates the same stale/empty entry on the next request. Always confirm the data is correct first (direct Supabase query, or hit the Worker endpoint with a fresh/never-cached key), then bust. This bit us twice during the expansion-team rollout — once for the season-resolution fix, once for the roster backfill.
- **HockeyTech `bootstrap` feed type:** it's `feed=statviewfeed`, not `feed=modulekit` — the latter returns a 200 OK with no real payload (`{"SiteKit":{"Undefined":"Undefined Tab bootstrap"}}`), which silently masqueraded as a fallback-triggering failure for a while before being caught. If a URL for this endpoint looks like it's built from a written description rather than a captured real request, verify it against actual DevTools traffic before trusting it.
- **Supabase caps a read at 1,000 rows silently;** page any multi-row read with `pipeline_common.select_all()`.
- **The NHL stats REST API (`api.nhle.com/stats/rest`) returns at most 100 rows a request, `limit=-1` included (found 2026-12);** read reports with `pipeline_common.nhl_stats_get_all()`, which pages with `start`/`limit` over a sort with a `playerId` (and, per game, `gameId`) tiebreaker. Without the tiebreaker, page boundaries shift on ties: an unsorted read of 2026-27's 799 skaters came back with 30 duplicates and 30 missing. Until the fix, `nhl_stats.py` kept only the top 100 skaters by points (and realtime stats for the top 100 by hits), and the `leaders` post ranked an arbitrary 100. A query's `total` still tops out at 10,000; the helper raises there instead of truncating.
- **One-off scripts in this repo:** `test_season_lookup.py` is a real, permanent pytest suite — keep it. `scripts/backfill/backfill_pp_stats.py` (thin driver around `nhl_stats.enrich_game_log(..., force_all=True)`, kept as the reusable pattern for re-running the PP/PK enrichment against an arbitrary past season) and `scripts/inspect/diagnose_narrative_impact.py`/`scripts/backfill/regenerate_affected_narratives.py` (one-time tools for the 2026-07 PP-goals-bug narrative regeneration — the latter reads `narrative_impact_result.json`, a scratch data file from the former, not checked in) were built in 2026-07 — safe to delete once no longer needed.

---

## Disclaimer

EyeWall Analytics is an independent, fan-built analytics project and is not
affiliated with, endorsed by, or sponsored by the National Hockey League
(NHL), the Professional Women's Hockey League (PWHL), or any of their
member teams. All team names, logos, and related marks are the property of
their respective owners and are used here for informational and editorial
purposes only.
