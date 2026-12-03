
import pytest

from fsffl.product.periodical_stories import inventory_pitches, receipt_asset, receipt_story, scorecard_story
from fsffl.product.report_storylines import narrative_bank


def test_shared_periodical_catalog_has_100_situations_and_200_complete_pairs():
    catalog = {k:v for k,v in narrative_bank().items() if k.startswith(("opening_","desk_"))}
    assert len(catalog)==100
    assert all(len(pool)==2 for pool in catalog.values())
    lines = [pair for pool in catalog.values() for pair in pool]
    assert len(set(lines))==200
    assert all(len(line.splitlines())==2 and all(line.splitlines()) for line in lines)


@pytest.mark.parametrize(("wanted","received","sent"), [
    ("playerSwap","P","P"), ("oneForPair","PP","P"), ("pairForOne","P","PP"),
    ("allPlayerBundle","PP","PP"), ("firstForPlayer","P","1"), ("playerForFirst","1","P"),
    ("secondForPlayer","P","2"), ("playerForSecond","2","P"), ("lateForPlayer","P","3"),
    ("playerForLate","3","P"), ("onePlusSecond","P","P2"), ("onePlusFirst","P","P1"),
    ("onePlusLate","P","P3"), ("laterBundle","P","23"), ("playerLaterBundle","P","P23"),
    ("picksOnly","2","2"), ("moveUp","1","23"), ("moveDown","23","1"),
    ("yearRoll","N","1"), ("yearAdvance","1","N"), ("cashBuys","P","$"), ("cashSale","$","P"),
    ("cashRider","P","P$"), ("firstBundle","P","11"),
])
def test_same_receipt_story_for_archived_and_typed_terms(wanted,received,sent):
    labels = {"P":"Runner","$":"$3 FAAB","N":"West · 2029 Round 1"}
    labels.update({str(i):f"East · 2028 Round {i}" for i in range(1,4)})
    def assets(spec):
        return [receipt_asset(labels[c]) for c in spec]
    out=receipt_story("issue","West",assets(received),assets(sent))
    assert out["angle"] == "desk_"+wanted
    assert "{" not in out["body"]
    assert receipt_story("issue","West",assets(received),[]) is None


def test_roster_pitches_cover_21_distinct_situations_without_assuming_unknown_picks():
    keys=set()
    def record(_tier,_family,key,**facts):
        for line in narrative_bank()["desk_"+key]:
            line.format(**facts)
        keys.add(key)
    slots=dict(QB=1,RB=1,WR=1,TE=1)
    players=[dict(position=k,slot=k) for k in slots]
    players+= [dict(position="QB",slot="TAXI")]*2+[dict(position="WR",slot="IR")]*2
    players+= [dict(position="K",slot="BENCH")]*4
    base=dict(name="North",players=players)
    inventory_pitches(dict(base,picksKnown=False),slots,record,2027)
    assert keys=={"thinQB","thinRB","thinWR","thinTE","taxiQB","irCluster","taxiCluster","benchCrowd"}
    for rounds in [[],[3],[3]*3,[2]*3,[1]*3,[1]*2]:
        picks=[dict(year=2027,round=r,origin="West") for r in rounds]
        inventory_pitches(dict(base,picksKnown=True,picks=picks),slots,record,2027)
    picks=[dict(year=y,round=1,origin="North") for y in (2027,2028,2029)]
    picks.append(dict(year=2027,round=1,origin="West"))
    inventory_pitches(dict(base,picksKnown=True,picks=picks),slots,record,2027)
    assert len(keys)==21


def test_finalized_scorecards_reach_every_registered_game_angle():
    # Sweep actual score combinations against the same predicates all three publications use.
    from itertools import product
    bank=narrative_bank()
    game_keys=list(bank)[list(bank).index("desk_tie"):list(bank).index("desk_playerSwap")]
    marked={k:[k+"\n{team}"] for k in game_keys}
    seen=set()
    scores=[(100,100),(90,70),(95,96),(120,80),(86,100),(110,100),(77,76),(122,140),(70,110)]
    for series in product(scores,repeat=4):
        games=[dict(week=i+1,opponent=str(i),points=a,opposingPoints=b)
               for i,(a,b) in enumerate(series)]
        for size in (1,2,4):
            sample=games[:size]
            for opponent in (sample[-1]["opponent"],"0"):
                row=dict(sample[-1],opponent=opponent)
                selected=scorecard_story(marked,"seed","Home",[*sample[:-1],row])
                if selected:
                    seen.add(selected["headline"])
        if seen==set(marked):
            break
    assert seen==set(marked)
