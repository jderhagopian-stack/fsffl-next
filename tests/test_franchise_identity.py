from fsffl.product.franchise_identity import franchise_identities
from fsffl.product.report_voice import LINES


def issue():
    roster = [dict(id="a", name="Ace", position="QB",slot="QB"),
              dict(id="b", name="Rook", position="QB",slot="BENCH")]
    return dict(season=2026, stateId="snapshot", teams=[dict(id="club",name="Club",feature={"headline":"QB room"},
                competitiveState="rebuilding",players=[dict(id="a",name="Ace",slot="QB",points=300),
                                                       dict(id="b",name="Rook",slot="SUPERFLEX",points=18)])],
                inventory=dict(teams=[dict(id="club",name="Club",players=roster,picksKnown=True,
                                           picks=[dict(year=2027,round=1,origin=str(i)) for i in range(4)])]),
                chapters=dict(format=dict(slots={"QB":1,"SUPERFLEX":1})))


def test_franchise_identity_uses_scoped_observations_and_skips_unknowns():
    publication = issue()
    line = franchise_identities(publication)["club"]
    assert "Ace" in line and "4 firsts" in line
    assert franchise_identities(publication)["club"]==line
    publication["inventory"]["teams"][0]["picksKnown"]=False
    assert franchise_identities(publication)=={}
    publication["inventory"]["teams"][0]["picksKnown"]=True
    publication["teams"][0]["players"][1]["points"]=None
    assert "Ace" not in franchise_identities(publication)["club"]


def test_shared_voice_has_distinct_identity_lines():
    cues=[v for k,v in LINES.items() if k.startswith("identity_")]
    assert len(cues)==37
    assert all(len(variants)==3 for variants in cues)
    assert len({line for variants in cues for line in variants})==111


def test_identity_follows_two_te_rules_even_with_unknown_draft_hand():
    publication=issue()
    club=publication["teams"][0]
    file=publication["inventory"]["teams"][0]
    file.update(players=[dict(id=name,name=name,slot="TE",position="TE") for name in ("Left","Right")],
                picksKnown=False)
    club["players"]=[dict(id=name,name=name,slot="TE",points=100) for name in ("Left","Right")]
    publication["chapters"]["format"]["slots"]={"TE":2,"QB":1}
    line=franchise_identities(publication)["club"]
    assert line in [s.format(count=2) for s in LINES["identity_mandatoryTwoTE"]]
    file["players"].reverse()
    assert franchise_identities(publication)["club"]==line
