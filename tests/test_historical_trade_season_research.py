from datetime import UTC, datetime, timedelta

import pytest

from fsffl.forecast.models import ForecastMetric
from fsffl.forecast.league_scoring import derive_league_scoring_result
from fsffl.providers.sleeper import SleeperNormalizer, SleeperPayloadBundle
from fsffl.state.models import Position
from scripts.research.historical_market_terms import HistoricalMarketTerms
from scripts.research.historical_preseason_projection import (
    conditional_lineup_change, positional_snapshots, usable_preseason_release,
)

PUBLISHED = datetime(2024, 8, 1, tzinfo=UTC)
OFFER = PUBLISHED + timedelta(days=20)
KICK = OFFER + timedelta(days=10)
TE = 'Player,Team,REC,YDS,TDS,FL,FPTS\nReceiver,X,20,100,1,0,999\n'


def world(sf, rosters):
    players = {p: {"full_name": p, "position": "TE" if p == "receiver" else "QB"}
               for p in ("starter", "addition", "receiver")}
    league = {"league_id": "superflex" if sf else "single", "season": "2024",
              "roster_positions": ["QB", "SUPER_FLEX" if sf else "BN", "BN"],
              "settings": {"num_teams": 2, "draft_rounds": 2 if sf else 1},
              "scoring_settings": {"rec": .5 if sf else 1., "rec_yd": .1, "rec_td": 6., "pass_yd": .04}}
    return SleeperNormalizer().normalize(SleeperPayloadBundle(
        league, [], [{"roster_id": i, "players": ids} for i, ids in enumerate(rosters, 1)], players
    ), as_of=OFFER)


def projected(source, position, mapping):
    records, _ = positional_snapshots(source, position, identities=mapping, available_at=PUBLISHED,
                                      retrieved_at=OFFER, period_start=KICK,
                                      period_end=KICK + timedelta(days=120), version="fixture")
    return tuple(record.to_observation() for record in records)


@pytest.mark.parametrize("sf,delta,receiver_points", [(True, 94., 26.), (False, 0., 36.)])
def test_league_specific_scoring_and_lineup(sf, delta, receiver_points):
    before = world(sf, [["starter", "receiver"], ["addition"]])
    after = world(sf, [["starter", "receiver", "addition"], []])
    source = 'Player,Team,ATT,CMP,YDS,TDS,INTS,ATT,YDS,TDS,FL,FPTS\n' + (
        'Starter,X,200,160,4000,20,10,2,1,0,0,0\nAddition,Y,170,120,3000,15,8,2,1,0,0,0\n')
    raw = projected(source, Position.QB, {(p.title(), Position.QB): "sleeper:player:"+p
                                          for p in ("starter", "addition")})
    raw += projected(TE, Position.TE, {("Receiver", Position.TE): "sleeper:player:receiver"})
    scores = derive_league_scoring_result(raw, rules=before.league.rules).authoritative_forecasts
    assert next(o for o in scores if o.position == Position.TE).distribution.mean == receiver_points
    args = dict(team_id=before.teams[0].team_id, cutoff=OFFER, first_kickoff=KICK,
                acquired=["sleeper:player:addition"], disposed=[])
    lineups, reason = conditional_lineup_change(before, after, scores, **args)
    assert reason is None and lineups[1].expected_points-lineups[0].expected_points == delta
    later = scores[0].model_copy(update={"as_of": KICK, "distribution":
                                scores[0].distribution.model_copy(update={"mean": 9999.})})
    assert conditional_lineup_change(before, after, (*scores, later), **args)[0] == lineups
    assert conditional_lineup_change(before, after, (), **args)[0] is None
    assert conditional_lineup_change(before, after, scores, **(args | {"disposed":["other"]}))[0] is None


def test_pick_sensitivity_market_and_cutoff():
    text = ("player,pos,scrape_date,fp_id,value_1qb,value_2qb\n"
            "QB,QB,2024-08-01,1,20,120\n"
            "2024 Pick 2.01,PICK,2024-08-01,NA,40,100\n"
            "2024 Pick 2.02,PICK,2024-08-01,NA,10,50\n"
            "2025 2nd,PICK,2024-08-01,NA,20,70\n")
    def market(sf):
        return HistoricalMarketTerms(text, {"1":"sleeper:player:q"}, rules=world(sf, [[],[]]).league.rules,
                                     published_at=PUBLISHED, version="v1")
    pick = "sleeper:pick:2024:2:2"
    sf = market(True)
    assert sf.side(["sleeper:player:q"], [pick], cutoff=OFFER) == ((20,70), ())
    assert sf.price("sleeper:pick:2025:2:1", cutoff=OFFER).low == 70
    assert market(False).price(pick, cutoff=OFFER) is None
    assert sf.side([pick], ["cash"], cutoff=OFFER) == (None, ("cash",))
    with pytest.raises(ValueError):
        sf.price(pick, cutoff=PUBLISHED)
    assert not usable_preseason_release(PUBLISHED, KICK, KICK)


def test_raw_schema_missingness_and_ambiguous_identity():
    with pytest.raises(ValueError):
        projected(TE.replace("YDS", "AVG"), Position.TE, {})
    assert projected(TE, Position.TE, {}) == ()
    metrics = projected(TE.replace("20,100,1", "20,,1"), Position.TE, {("Receiver", Position.TE): "p"})
    assert ForecastMetric.REC_YARDS not in {m.metric for m in metrics}
