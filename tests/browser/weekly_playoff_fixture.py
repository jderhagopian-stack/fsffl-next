from fsffl.product.weekly_report import build_weekly_report
from fsffl.state.models import DraftPick, PickOwnership
from tests.test_postseason_continuity import saved_state, rounds
import json
s=saved_state(14,rounds())
names={t.team_id:n for t,n in zip(s.teams,("Upper Deckers","Sunday Special","North Stars","Longshot Club","Twin Pines","Fifth Street","Glory Days","The Rainmakers","Red Foxes","Out of Office","Harbor Lights","No Huddle"))}
ids=list(names)
picks=tuple(DraftPick(pick_id=f'fixture-{i}-{r}',league_id=s.league.league_id,season=2026,round=r,
           original_team_id=origin,verified_slot=i+1 if i<6 else None) for i,origin in enumerate(ids) for r in (1,2,3))
owners=tuple(PickOwnership(pick_id=p.pick_id,owner_team_id=ids[((i//3)+((i%3)+1 if i//3 in (1,7) else 0))%12]) for i,p in enumerate(picks))
s=s.model_copy(update={'league':s.league.model_copy(update={'name':'Playoff Weekly | Sample league',
    'rules':s.league.rules.model_copy(update={'rookie_draft_rounds':3})}),'draft_picks':picks,'pick_ownership':owners})
print(json.dumps(build_weekly_report(s,None,franchise_names=names)))
