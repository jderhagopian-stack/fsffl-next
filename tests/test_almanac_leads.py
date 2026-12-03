import pytest

from fsffl.product.almanac_leads import opening_stories


@pytest.mark.parametrize(("slots","pos","angle"), [
    ({"QB":1},"QB","oneQB"), ({"QB":2},"QB","twoQB"), ({"QB":1,"SUPERFLEX":1},"QB","superflex"),
    ({"RB":1},"RB","oneRB"), ({"RB":2},"RB","multiRB"), ({"WR":1},"WR","oneWR"),
    ({"WR":2},"WR","twoWR"), ({"WR":3},"WR","deepWR"), ({"TE":1},"TE","oneTE"),
    ({"TE":2},"TE","twoTE"), ({"K":1},"K","specialist"), ({"DST":1},"DST","specialist"),
    ({"DL":1},"DL","front"), ({"LB":1},"LB","linebacker"), ({"DB":1},"DB","secondary"),
])
def test_opening_room_requires_measured_players_and_required_slots(slots,pos,angle):
    teams = [dict(id=name, name=name) for name in ("East","West")]
    scouts = [dict(id=f"{name}{i}", team=name, pos=pos, name=f"{name} {i}", slot="BENCH",
                   points=100+10*i if name=="East" else 10*i) for name in ("East","West")
              for i in range(sum(slots.values()))]
    issue = dict(teams=teams, chapters=dict(format=dict(slots=slots), scouts=scouts))
    story, = opening_stories(issue)
    assert story["angle"] == "opening_"+angle
    scouts.reverse()
    assert opening_stories(issue) == [story]
    scouts[0]["points"] = None
    assert opening_stories(issue) == []


def test_favorite_without_a_first_changes_the_cover_only_with_known_holdings():
    issue = dict(teams=[dict(id="a",name="Alpha",wins=9), dict(id="b",name="Beta",wins=4)],
                 chapters=dict(format=dict(playoffs=1)), inventory=dict(teams=[
                     dict(id="a", picks=[], picksKnown=False)]))
    assert opening_stories(issue) == []
    issue["inventory"]["teams"][0]["picksKnown"] = True
    assert opening_stories(issue)[0]["angle"] == "opening_favoriteBare"
