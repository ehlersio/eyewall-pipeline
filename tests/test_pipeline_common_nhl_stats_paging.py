"""
test_pipeline_common_nhl_stats_paging.py -- pipeline_common.nhl_stats_get_all(),
which pages an NHL stats REST report past the API's 100-rows-a-request cap
(limit=-1 stopped returning everything, 2026-12), and nhl_stats_sort(), the
unique tiebreaker that keeps page boundaries stable. Mocked HTTP only.
"""

import json
import os

os.environ.setdefault("SUPABASE_URL", "https://example.supabase.co")
os.environ.setdefault("SUPABASE_SERVICE_KEY", "test-service-key")

import pytest

import milk_carton
import nhl_stats
import pipeline_common
import social_posts
from pipeline_common import (
    NHL_STATS_TOTAL_CAP,
    FetchError,
    NhlStatsTruncatedError,
    nhl_stats_get_all,
    nhl_stats_sort,
)


class FakeStatsApi:
    """Stands in for nhl_get: serves `rows` like the stats API does, at most
    `cap` per request from `start`, with `total` (overridable) on every page."""

    def __init__(self, rows, cap=100, total=None):
        self.rows, self.cap = rows, cap
        self.total = len(rows) if total is None else total
        self.calls = []

    def __call__(self, url, params=None, **kwargs):
        self.calls.append((url, dict(params), kwargs))
        start, limit = params["start"], params["limit"]
        n = min(limit, self.cap) if limit > 0 else self.cap
        return {"data": self.rows[start : start + n], "total": self.total}


def _rows(n):
    return [{"playerId": 8470000 + i} for i in range(n)]


@pytest.fixture
def api(monkeypatch):
    def install(rows, **kw):
        fake = FakeStatsApi(rows, **kw)
        monkeypatch.setattr(pipeline_common, "nhl_get", fake)
        return fake

    return install


@pytest.fixture
def sleeps(monkeypatch):
    calls = []
    monkeypatch.setattr(pipeline_common, "_sleep", calls.append)
    return calls


class TestNhlStatsGetAll:
    def test_pages_until_it_has_the_total(self, api, sleeps):
        fake = api(_rows(250))
        rows = nhl_stats_get_all("skater/summary", "seasonId=20262027 and gameTypeId=2")
        assert rows == _rows(250)
        assert [c[1]["start"] for c in fake.calls] == [0, 100, 200]
        assert {c[1]["limit"] for c in fake.calls} == {100}
        url, params, _ = fake.calls[0]
        assert url == "https://api.nhle.com/stats/rest/en/skater/summary"
        assert params["cayenneExp"] == "seasonId=20262027 and gameTypeId=2"
        assert params["isAggregate"] == "false"
        assert params["isGame"] == "false"
        assert sleeps == []  # no pause unless asked for

    def test_stops_at_an_exact_total_without_an_extra_request(self, api, sleeps):
        fake = api(_rows(200))
        assert len(nhl_stats_get_all("skater/summary", "x")) == 200
        assert len(fake.calls) == 2

    def test_stops_on_an_empty_page(self, api, sleeps):
        # total claims more rows than the API will serve: stop, don't spin
        fake = api(_rows(150), total=180)
        assert len(nhl_stats_get_all("skater/summary", "x")) == 150
        assert [c[1]["start"] for c in fake.calls] == [0, 100, 150]

    def test_pages_until_empty_when_total_is_missing(self, monkeypatch, sleeps):
        pages = iter([{"data": _rows(100)}, {"data": _rows(100)[:30]}, {"data": []}])
        monkeypatch.setattr(pipeline_common, "nhl_get", lambda *a, **k: next(pages))
        assert len(nhl_stats_get_all("skater/summary", "x")) == 130

    def test_advances_by_rows_returned_when_the_server_caps_lower(self, api, sleeps):
        fake = api(_rows(120), cap=50)
        assert nhl_stats_get_all("skater/summary", "x") == _rows(120)
        assert [c[1]["start"] for c in fake.calls] == [0, 50, 100]

    def test_runaway_paging_raises_instead_of_looping(self, monkeypatch, sleeps):
        # a server that ignores `start` returns the same full page forever
        monkeypatch.setattr(
            pipeline_common, "nhl_get", lambda *a, **k: {"data": _rows(100), "total": 500}
        )
        with pytest.raises(NhlStatsTruncatedError, match="after 3 pages"):
            nhl_stats_get_all("skater/summary", "x", max_pages=3)

    def test_a_total_at_the_api_cap_raises(self, api, sleeps):
        api(_rows(100), total=NHL_STATS_TOTAL_CAP)
        with pytest.raises(NhlStatsTruncatedError, match="cap"):
            nhl_stats_get_all("skater/summary", "seasonId=20252026", is_game=True)

    def test_truncation_is_a_fetch_error(self):
        # so callers that already skip a stage on FetchError keep doing so
        assert issubclass(NhlStatsTruncatedError, FetchError)

    def test_fetch_errors_propagate(self, monkeypatch, sleeps):
        def boom(*a, **k):
            raise FetchError("NHL GET failed")

        monkeypatch.setattr(pipeline_common, "nhl_get", boom)
        with pytest.raises(FetchError):
            nhl_stats_get_all("skater/summary", "x")

    def test_sends_a_unique_sort_and_per_game_flag(self, api, sleeps):
        fake = api(_rows(5))
        nhl_stats_get_all(
            "goalie/summary",
            "x",
            is_game=True,
            sort=[{"property": "wins", "direction": "DESC"}],
        )
        params = fake.calls[0][1]
        assert params["isGame"] == "true"
        assert json.loads(params["sort"]) == [
            {"property": "wins", "direction": "DESC"},
            {"property": "playerId", "direction": "ASC"},
            {"property": "gameId", "direction": "ASC"},
        ]

    def test_params_and_retry_settings_pass_through(self, api, sleeps):
        fake = api(_rows(150))
        nhl_stats_get_all(
            "skater/bios", "x", params={"isAggregate": "true"}, pause=2, timeout=120, retries=6
        )
        assert fake.calls[0][1]["isAggregate"] == "true"
        assert fake.calls[0][2] == {"timeout": 120, "retries": 6}
        assert sleeps == [2]  # between pages only, not before the first


class TestNhlStatsSort:
    def test_none_sorts_by_player(self):
        assert json.loads(nhl_stats_sort()) == [{"property": "playerId", "direction": "ASC"}]

    def test_appends_tiebreakers_to_the_callers_sort(self):
        assert json.loads(nhl_stats_sort([{"property": "points", "direction": "DESC"}])) == [
            {"property": "points", "direction": "DESC"},
            {"property": "playerId", "direction": "ASC"},
        ]

    def test_accepts_a_json_string_and_keeps_an_existing_tiebreaker(self):
        s = '[{"property":"points","direction":"DESC"},{"property":"playerId","direction":"DESC"}]'
        assert json.loads(nhl_stats_sort(s)) == json.loads(s)

    def test_per_game_rows_tiebreak_on_player_and_game(self):
        got = json.loads(nhl_stats_sort([{"property": "gameId", "direction": "ASC"}], True))
        assert got == [
            {"property": "gameId", "direction": "ASC"},
            {"property": "playerId", "direction": "ASC"},
        ]


class TestCallersPage:
    """The callers that used to send limit=-1 now read every row."""

    def test_nhl_stats_season_fetches(self, api, sleeps):
        rows = [{**r, "points": 0, "hits": 0, "wins": 0} for r in _rows(350)]
        fake = api(rows)
        assert len(nhl_stats.fetch_skater_stats(20262027, 2)) == 350
        assert len(nhl_stats.fetch_skater_scoring(20262027, 2)) == 350
        assert len(nhl_stats.fetch_skater_realtime(20262027, 2)) == 350
        assert len(nhl_stats.fetch_goalie_stats(20262027, 2)) == 350
        assert all(c[1]["limit"] == 100 for c in fake.calls)
        assert json.loads(fake.calls[0][1]["sort"])[0] == {
            "property": "points",
            "direction": "DESC",
        }

    def test_nhl_stats_fetch_failure_is_empty(self, monkeypatch, sleeps):
        def boom(*a, **k):
            raise FetchError("down")

        monkeypatch.setattr(pipeline_common, "nhl_get", boom)
        assert nhl_stats.fetch_skater_stats(20262027, 2) == []
        assert nhl_stats.fetch_skater_realtime(20262027, 2) == {}

    def test_social_posts_fetch_nhl_stats(self, api, sleeps):
        fake = api(_rows(1872))
        assert len(social_posts.fetch_nhl_stats("skater", "x", True)) == 1872
        assert fake.calls[0][0].endswith("/skater/summary")
        assert fake.calls[0][1]["isGame"] == "true"

    def test_milk_carton_fetch_report(self, api, sleeps):
        fake = api(_rows(420))
        assert len(milk_carton.fetch_report("skater", "realtime", "x")) == 420
        assert fake.calls[0][0].endswith("/skater/realtime")
        assert fake.calls[0][1]["isGame"] == "true"
