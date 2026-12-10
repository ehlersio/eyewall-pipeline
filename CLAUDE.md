# eyewall-pipeline

Python data pipeline for EyeWall Analytics, run nightly via GitHub Actions. Ingests NHL and PWHL stats, shot events, milestones, salaries, draft data into Supabase.

## Stack
- Python, `db.py` as the consolidated Supabase access point
- GitHub Actions cron (`nightly.yml` for NHL, `pwhl-nightly.yml` for PWHL — kept separate)
- pytest for tests (in `tests/`); one-off backtests, backfills and diagnostics live in `scripts/` and run as `python -m scripts.<dir>.<name>` from the repo root (README "Repository layout")
- Ruff for linting

## Sibling repos
Lives in `eyewall/` alongside `eyewall-poller` (Cloudflare Workers backend) and `eyewall-analytics` (React frontend). This repo writes to Supabase; `eyewall-poller` and the frontend read from it (plus live APIs directly for some things).

## Git branch hygiene (standing rule — read before any session)

Before making any file changes in a new session, always run:

```
git status
git branch
```

If the current branch is not `main`, or if `main` locally is behind `origin/main`, stop and do this first:

```
git checkout main
git pull origin main
```

Then sweep local branches from prior sessions: for each `sessionNN-*` branch still present locally, confirm on GitHub that its PR merged, then delete the local branch (`git branch -d <branch>`; use `-D` only if it's confirmed merged but not fast-forward-mergeable locally). Remote branches auto-delete on merge in this repo (and the other two EyeWall repos), so this sweep is local-only. Do not delete a branch whose PR hasn't merged, even if it looks stale.

Once `main` is current and stale local branches are cleared, cut a fresh branch for the new session:

```
git checkout -b <new-branch-name-for-this-session>
```

Only start editing files after confirming you're on a fresh branch cut from an up-to-date `main`. Do not assume the working directory is already in the right state, even if the previous session ended with a merge — branch switches are a manual step and are easy to forget.

Name the new branch for what the session is actually doing (e.g. `session43-line-combinations`), not a generic name, so it's identifiable later if it needs recovering.

## README hygiene (standing rule — read before opening any PR)

Before opening a PR, check whether the change affects anything `README.md` documents — setup/install steps, environment variables, available scripts/commands, API routes or endpoints, known limitations, test counts, or architecture description. If yes, update the README in the same PR. Purely internal changes (refactors, bug fixes with no behavior/interface change) don't need a README touch — don't pad PRs with unnecessary doc churn.

## Python environment hygiene (standing rule — read before any Python command)

This repo uses a project-local venv at `.venv/` (not the global system Python). Before running any Python command (`pip`, `pytest`, `python <script>.py`, etc.), confirm the venv is active and matches `requirements.txt` — don't assume it's already activated just because it exists.

Quick check:

```
pip show supabase
```

This should report whatever `requirements.txt` currently pins (`Version: 2.34.1` as of 2026-12; Dependabot bumps it, so check the file rather than trusting this number). If it reports something older (e.g. `2.3.4`), the venv is either not activated or out of sync — stop and flag this before proceeding, rather than silently running against a stale/global interpreter. Do not assume a passing or failing test result reflects the real dependency state without this check first — a stale environment can produce misleading import errors that look like code bugs but are actually local environment drift (this happened once already, in Session 42).

CI runs Python 3.11 (`.python-version`) with `requirements.txt` plus the pinned test/lint tools in `requirements-dev.txt`. Build the venv from the same versions so local results match CI:

```
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
```

If the venv needs activating: `source .venv/bin/activate` (macOS/Linux) or `.venv\Scripts\Activate.ps1` (Windows). `ruff --version` should match the pin in `requirements-dev.txt`; a globally installed ruff of a different version can format differently than CI.

If it's active but out of sync with `requirements.txt`, ask before running `pip install -r requirements.txt` rather than assuming it's safe to just sync silently.

## Ruff: check and format together (standing rule — read before every commit/PR)

`ruff check` alone is not sufficient — always run `ruff format` in the same pass before committing or opening a PR. CI (`ci.yml`, every PR) enforces formatting separately from linting, so a clean `ruff check` with un-formatted files will still fail in GitHub Actions (happened 2026-07-09: `ruff check .` passed, `ruff format --check .` didn't — and back then the lint ran *before* ingest in `nightly.yml`, so it cost a whole night of NHL data; since 2026-10 the nightly's Ruff step runs after the pipeline with `continue-on-error: true`, informational only). Run both locally before every commit:

```
ruff check . && ruff format --check .
```

If `ruff format --check .` reports files that would be reformatted, run `ruff format .` (no `--check`) to actually fix them before committing.

## Supabase RLS audit (standing check — run when creating or touching any table's RLS)

`player_narratives` had RLS enabled with zero policies attached for an unknown period (2026-07) — Postgres RLS with no policies denies every operation for every role except one with `BYPASSRLS` (`service_role`), so this repo's own writes (service-role key, bypasses RLS) kept succeeding silently while `eyewall-poller`'s anon-key reads returned `[]` with no error. 1,092 real rows existed the whole time; nothing surfaced that they weren't reaching anyone. The table's original creation (`docs/sql/session56_new_columns.sql`) never enabled RLS at all — something turned it on afterward without adding a policy, unclear when or why. Fixed in `docs/sql/player_narratives_rls_fix.sql`.

Run this in the Supabase SQL editor whenever adding a new table or touching RLS on an existing one — it surfaces both this failure mode and its mirror image (RLS never enabled at all — wide open to anyone with the anon key):

```sql
select
  t.schemaname,
  t.tablename,
  case
    when t.rowsecurity = false then 'RLS DISABLED (open to any grant-permitted role)'
    when count(p.policyname) = 0 then 'RLS ENABLED, ZERO POLICIES (silently denies anon/authenticated)'
  end as risk,
  t.rowsecurity as rls_enabled,
  count(p.policyname) as policy_count
from pg_tables t
left join pg_policies p
  on p.schemaname = t.schemaname and p.tablename = t.tablename
where t.schemaname = 'public'
group by t.schemaname, t.tablename, t.rowsecurity
having t.rowsecurity = false or count(p.policyname) = 0
order by risk, t.tablename;
```

Zero rows back = clean (confirmed 2026-07, right after the `player_narratives` fix — nothing else in `public` has either gap). Properly-configured tables (RLS on, at least one real policy) never show up, so any row returned here is a real, previously-invisible problem, not noise.

## Live season resolution (built Session 35–36)

`season_lookup.py` reads `GET /config/seasons` from the `eyewall-poller` Worker (with an env-var fallback if the Worker is unreachable), and is the entry point other modules use instead of hardcoding season constants:

- `db.py` — `NHL_SEASON` now live-resolved
- `pwhl_stats.py` — `PWHL_SEASON` live-resolved; `TEAM_ID_MAP`/`CITY_TEAM_MAP` have expansion entries; `SEASON_YEAR_MAP` auto-fills the current season via `setdefault`; season types come from `season_lookup.resolve_pwhl_season_type()` (below). Since 2026-10, `--upcoming-game-logs` (nightly) ingests the schedules of the current season's preseason and the next season and its preseason (`season_lookup.get_pwhl_upcoming_seasons()`, from the Worker's `pwhl.next`/`pwhl.preseason`). `_parse_game_date()` dates those from their real start date and verifies every date's weekday, raising `GameDateError` (nothing written) rather than writing a wrong year. There's no yearly season_id to bump.
- `pwhl_salaries.py` — `SEASON_LABEL` live-derived; `TEAM_NAME_MAP` + regex fallback have expansion entries
- `moneypuck.py` — `MP_URL` derived from `NHL_SEASON` instead of a separately hardcoded year
- `hockeytech_stats.py` (AHL/ECHL, and every `ahl_*`/`echl_*` module through it) — `resolve_current_season()` reads the Worker's `ahl`/`echl` entries via `get_hockeytech_season()` (2026-09). `resolve_season_type()` and `_season_day_window()` read the Worker's `/config/seasons/{ahl,echl}-seasons` via `get_hockeytech_seasons()` (2026-09), so nothing reads HockeyTech's `seasons` feed directly anymore. `get_hockeytech_seasons()` returns `None` (not a guess) when the Worker is unreachable; those two then fall back to `"regular"` and a wide date window, logged.
- `pwhl_pbp_events.py` — `PWHL_SEASON` live-resolved, season types from `season_lookup.resolve_pwhl_season_type()` (closed the gap noted in Session 35–36; was previously reading `PWHL_SEASON` env var directly). Follow-up fix: `run()`'s single-game (`--game`) debug mode was leaking the sweep-level `season_id`/`season_type` (i.e. `PWHL_SEASON`, the regular-season-preferring value) onto rows for games from other season types. Now reads the game's own `season_id` off its `pwhl_game_log` row instead. Regression-covered in `test_pwhl_pbp_events_season.py`.

## Arbitrary season_id → season_type lookup (`get_season_type()`, Session 37)

`SEASON_TYPE_MAP.get(id, "regular")` — used across `pwhl_pbp_events.py`, `pwhl_stats.py`, `pwhl_shot_events.py`, and `pwhl_milestones.py` — silently mislabeled any season_id with no hardcoded entry as `"regular"` instead of raising. Fixed by adding `season_lookup.get_season_type(season_id) -> str | None`, which proxies the Worker's new `GET /config/seasons/pwhl-types` route (see `eyewall-poller`'s CLAUDE.md). That route is backed by HockeyTech's **full** bootstrap `seasons[]` list — every season_type for every season_id it has ever assigned — unlike `/config/seasons`, which only ever returns the single resolved "current" season. `get_season_type()` returns `None` (not a guess) if the id genuinely isn't recognized; cached per-process like `get_pwhl_season()`, but in its own cache slot (different endpoint) — no TTL needed since a pipeline run is short-lived anyway.

Since 2026-10 there is one resolver, `season_lookup.resolve_pwhl_season_type(season_id)` (each PWHL module's `_resolve_season_type` is that function, or `pwhl_stats._resolve_season_type`, which is the same thing): **hardcoded `season_lookup.PWHL_SEASON_TYPE_MAP` first, then the Worker's current season (`get_pwhl_season()`), then `get_season_type()`.** It replaced nine copies of `SEASON_TYPE_MAP`, some of which lacked season 10. The map comes first on purpose: it holds manual corrections that live bootstrap data would silently overwrite if trusted outright — season "2" (see "PWHL season 2 is the 2023 showcase" below) and season "10" (HockeyTech's hyphenated "2026-27 Pre-Season", which the Worker's `deriveSeasonType()` reads as regular). When neither source recognizes an id, behavior splits by call-site shape:
- **Unattended sweep/loop paths** (`pwhl_pbp_events.py run()`, `pwhl_stats.py run()`, `pwhl_shot_events.py run()`, `pwhl_milestones.py get_games_for_date()`) — log an error and skip (the whole run, or just that one game in a per-date loop). One bad/future season_id shouldn't crash a nightly cron job.
- **`--game` debug paths** (all four modules have one) — raise `ValueError`. A human is watching that output directly; a loud failure beats a silently-wrong label.

**Important distinction:** the resolver deliberately prefers "most recent **regular** season" over "most recent season of any type" (a real bug once resolved to a playoffs season_id and silently broke every query filtering `season_type=eq.regular`). But roster/preseason-specific fetches (e.g. `fetch_roster()`) need the **literal current/preseason season ID** instead — these two concepts intentionally disagree. Check which one any given module actually needs before wiring it through `season_lookup.py`.

## PWHL team IDs
HockeyTech IDs, including 2026-27 expansion teams: DET=10, HAM=11, LV=12, SJS=13. This map is duplicated across `hockeytech_leagues.PWHL.team_id_map` (which `pwhl_stats.py`'s `TEAM_ID_MAP` and `hockeytech_elo.py` use), `pwhl_stats.py`'s `CITY_TEAM_MAP`, `pwhl_salaries.py`'s `TEAM_NAME_MAP` + regex fallback, and independently in `eyewall-poller`'s `pwhl.js` and `eyewall-analytics`'s `pwhlConfig.js`. Any future expansion wave needs all of these touched — confirm via grep, don't assume from memory.

New teams also need a `pwhl_teams` row seeded before `pwhl_players.team_id` FK inserts will work — not automated: insert the `pwhl_teams` row by hand (SQL editor) before the first roster fetch for a new team_id.

## `shot_events.car_game` — means "Carolina played," not "the requested team played"

`shot_events.py` writes a `car_game` boolean to every row of the league-wide `shot_events` table (`is_car_game = home_abbr == 'CAR' or away_abbr == 'CAR'`) — a holdover from when this app was Carolina-only. It is **not** a generic "this team's game" flag, and reusing it as one is a trap that's already been hit twice: `line_combinations.py` and `special_teams.py` both originally filtered `shot_events` on `car_game=True` before matching the actual requested team, which silently restricted every non-CAR team's results to that team's handful of games against Carolina. Both are now fixed the same way — resolve the team's own `game_id`s from `game_log` first (`fetch_all(..., "game_log", ...)` / `fetch_game_ids_for_team()`), then filter `shot_events` by that `game_id` list instead of `car_game`. If you're adding a new per-team query against `shot_events`, use that pattern from the start — don't reach for `car_game`.

Renaming/removing the column outright would be a breaking schema change spanning this repo (writer), `eyewall-poller` (reader via raw Supabase REST query strings, not an ORM), and indirectly `eyewall-analytics` — not attempted as part of the 2026-07 fixes, which only changed query-side filtering.

## Known open items
- ~~Season ID 2 naming discrepancy~~ — resolved 2026-09, see "PWHL season 2 is the 2023 showcase" below.
- ~~`gameSummary`'s homeTeam/visitingTeam box score payload (rich per-player TOI/hits/blocked-shots/faceoffs) is not yet wired into any pipeline module~~ — resolved Session 41: wired into `pwhl_game_boxscore.py` / `pwhl_skater_game_box` + `pwhl_goalie_game_box`. Was manual-only until Session 50 added it to `pwhl-nightly.yml` (`pwhl_goal_on_ice.py`/`pwhl_penalty_shots.py` followed in 2026-10). Default nightly sweep only covers the live-resolved regular season; playoff seasons need a manual backfill run, same as PBP (season 9's playoffs backfilled Session 50).
- ~~`gameSummary`'s `goal.plus_players[]`/`minus_players[]`~~ — resolved Session 42: wired into `pwhl_goal_on_ice.py` / `pwhl_goal_on_ice` table, convention validated against `pwhl_skater_game_box.plus_minus` (10,669/10,669 player-games matched across the full historical backfill: sum `on_ice_for` excluding power-play goals only). Does NOT change the WAR/RAPM October-2026 blocker below — goal-scoped, not continuous shift data, too coarse a signal to substitute.
- Penalty shots (`"penaltyshot"` PBP event / `gameSummary.penaltyShots`) — resolved Session 42: own table (`pwhl_penalty_shots.py` / `pwhl_penalty_shots`), sourced from `gameSummary.penaltyShots` (has misses; `periods[].goals[]` doesn't). No coordinate data exists for these at all. `pwhl_shot_events.is_penalty_shot` now always reads `false` — likely dead weight, not dropped this session.
- ~~`pwhl_goal_on_ice.py`/`pwhl_penalty_shots.py` manual-only~~ — in `pwhl-nightly.yml` since 2026-10. `pwhl_goal_on_ice.py` is a wrapper over `hockeytech_goal_on_ice.py`, which also writes `ahl_goal_on_ice`/`echl_goal_on_ice`.
- `scripts/inspect/` diagnostics and `scripts/backfill/` one-offs are intentionally kept around (not scratch files to delete) — not audited recently though.

## PWHL season 2 is the 2023 showcase — keep `SEASON_TYPE_MAP`'s label
HockeyTech's `bootstrap` calls season 2 `"2024 Preseason"`; `season_lookup.PWHL_SEASON_TYPE_MAP` calls it `"showcase"`, and the map is right. Its games settle it: 9 games over 2023-12-04 to 12-07, all six teams three apiece, before the inaugural regular season (ID 1) opened 2024-01-01. Resolved 2026-09 (README has the detail).

It's also the one PWHL season whose feed calls Montréal `MON` rather than `MTL` — mapped by `TEAM_CODE_ALIASES` in `pwhl_stats.py` (defined as `hockeytech_leagues.PWHL.team_code_aliases`), as are the expansion teams' feed codes (`VEG`/`VGS` for 12, `SJ` for 13; the app's codes are `LV`/`SJS`). `team_id_for()` prefers the row's own feed team id (`prop.team_code.teamLink`, copied by `extract_rows()` to `_team_link`) over its code. Go through `team_id_for()` for any feed `team_code`, never a reverse scan of `TEAM_ID_MAP`: an unplaced code must be skipped and logged, not written as `team_id` NULL. NULL never matches the season tables' conflict keys, so every run inserts another copy (how season 2 reached 96 duplicate rows by 2026-06, and ECHL's Iowa/Utah 356).

## `special_teams.py` is NHL-only — not a PWHL PP%/PK% source
Despite the generic name, `special_teams.py` uses `NHL_SEASON` and the NHL
`game_log`/`shot_events`/`shift_events` tables, and it infers **PP/PK unit
compositions** (which players form PP1/PP2/PK1/PK2) — it does not compute
PP%/PK% *percentages* for either league. There is no PWHL-side module that
independently derives PP%/PK% from shot/shift data. PWHL's actual PP%/PK%
(`pwhl_team_seasons.pp_pct`/`pk_pct`) comes from a second HockeyTech call in
`pwhl_stats.py::fetch_team_stats` (`view=teams&special=true`) — i.e. it's
already a server-computed HockeyTech value, same as `gameCenterPreview`'s
`powerPlayStats`/`penaltyKillStats`. Confirmed via live pull (Session 41,
game 326 — season 8's actual final game): the two are consistent, with
`gameCenterPreview`'s numbers reflecting the cumulative record *entering*
that game rather than the season's final total. Don't conflate this module
with a PWHL special-teams calculator when scoping future work.

## HockeyTech API facts (hard-won, from direct DevTools inspection — see `docs/hockeytech-api-notes.md`)
- `feed=statviewfeed` is the only valid feed (not `modulekit` — silently returns a fake 200 with no payload)
- Real leaderboard view is `leadersExtended`, not `leaders`
- Standings uses `view=teams` with `statsType=inline`
- `view=bootstrap` resolves season names/dates/clinch prefixes and `current_season_id`
- `view=player` has career stats, per-game logs, shot-location data
- `lineupPairingReport` is always null (confirmed across 10 games) — not viable for line analysis
- `getGameSettings` confirms icing/offside/odd-man-rush are not tracked
- PWHL WAR/RAPM blocked until October — no `player_change` shift events in HockeyTech PBP yet
- `time_seconds` in PBP events is **elapsed** time (0→1200), not countdown — don't assume otherwise

## Supabase returns at most 1,000 rows per request — page every multi-row read

A bare `sb.table(...).select(...).execute()` silently stops at the project's row cap (1,000 today; 999 at one point, see `moneypuck.py`). No error, just a truncated list. Found 2026-09 in the per-game pipelines' `get_completed_games`/`get_processed_games`/`get_skipped_games` (AHL/ECHL `hockeytech_*` and the five PWHL modules): "completed" saw only 1,000 of AHL's 1,152 regular-season games (152 never got box scores, 127 no shot events; ECHL 80 of 1,080), and "processed" reads one row per player/event, so it recognised only ~20–30 games as done and every run re-ingested nearly the whole season. Fixed with `pipeline_common.select_all(lambda: <query>)`, which pages with `.order().range()` until an empty page. Use it (or an existing `.range()` loop like `shift_data.py`'s) for any read that can exceed 1,000 rows. A test fake for such a read must honour `.range()`; `select_all` raises after 1,000 pages instead of looping forever on one that doesn't.

## NHL stats REST API returns at most 100 rows per request — use `nhl_stats_get_all`

`api.nhle.com/stats/rest/en/...` reports (`skater/summary`, `skater/realtime`, `goalie/summary`, etc.) return at most 100 rows whatever `limit` asks for, `-1` included, while `total` reports the real count. They used to honour `limit=-1`, so every caller relying on it silently got the first 100 rows of its sort order. Found 2026-12-02 when the Instagram "Season Leaders" card ranked an arbitrary 100 of 799 skaters (Aho leading, not McDavid); the nightly `nhl_stats.py` ingest had been refreshing only the top 100 skaters by points, and realtime stats only the top 100 by hits. Fixed in PR #289 with `pipeline_common.nhl_stats_get_all(report, cayenne, ...)`, which pages with `start`/`limit=100` until `total`. Use it for any stats-REST read. Two more traps it handles: paging needs a unique sort (`nhl_stats_sort()` appends `playerId`, plus `gameId` for `isGame=true`; without it ~30 of 799 rows duplicated and ~30 went missing), and `total` never exceeds 10,000 (a full season of per-game rows), so it raises `NhlStatsTruncatedError` there rather than return a short list. Narrow such queries by date. Not affected: `records.nhl.com/site/api/draft` (`draft_history.py`) still honours `limit=-1`, and `team/summary` (32 rows) fits in one page.

## `rapm.py`/`score_state.py` shift_events query — needs a *covering* index, not just a composite one
Session 47 diagnosed `rapm.py`'s league-wide, season-only `shift_events` keyset query as prone to `57014` statement timeouts even with cursor pagination, and proposed a composite `(season, id)` index as the fix. Session 50 found that index alone doesn't work: Postgres's planner kept choosing `shift_events_pkey` (scan by `id`, filter by `season`) over it, discarding 1M+ non-matching rows before finding a match — a genuine planner blind spot, not stale stats (`ANALYZE` made no difference) or query shape (`ORDER BY season, id` didn't help either). Root cause: `season = 20232024`'s matching rows are clustered at the high end of the `id` range (backfilled after other seasons already had lower ids), so Postgres's uniform-distribution cost assumption for `ORDER BY id LIMIT 999` badly underestimates the pkey-scan-then-filter plan's real cost. The actual fix was making the index **covering** (`INCLUDE`-ing the queried columns) so Postgres can do an `Index Only Scan` — that cost advantage was enough to flip the planner's choice; no code changes needed. See `docs/sql/session47_shift_events_index.sql` for the full diagnosis and the exact index. If a future `57014` shows up on a different table/query, check `EXPLAIN (ANALYZE, BUFFERS)` for which index is actually chosen before assuming an index is missing — it may already exist and just not be picked.

## Testing
`test_season_lookup.py` covers live success, network-failure fallback, malformed responses, shared-cache behavior (including `get_season_type()`'s separate cache). `test_pwhl_pbp_events_season.py` covers the single-game season-leak fix and the sweep-skips/`--game`-raises split for unrecognized season_ids. Run the full pytest suite before pushing, especially before touching anything season- or team-ID-related.

## Deploy
GitHub Actions. The five daily workflows (`nightly`, `pwhl-/ahl-/echl-nightly`, `ai_pipeline`) are dispatched by the Worker's minute cron since 2026-10; their `schedule:` is a fallback whose first step skips if the workflow already succeeded that UTC day. `social-posts.yml` is Worker-dispatched too, one dispatch per post kind per slot (2026-10-15); its crons are the fallback: a same-day fallback run finds the post already in `social_posts` and exits, and one starting before 14:00 UTC (GitHub has run them 10-14h late, into the next ET day) is skipped, `announce` excepted. Moving a post's time means changing eyewall-poller's `SOCIAL_SLOTS` too. Every workflow but `ci.yml` reports failures to the Worker's `/ops/notify`. See README "Pipeline scheduling". Don't reconstruct HockeyTech URLs from written notes — pull real requests from DevTools; both real season-resolution bugs traced back to exactly that shortcut.
