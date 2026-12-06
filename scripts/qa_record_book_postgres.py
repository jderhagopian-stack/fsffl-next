"""Integration proof using only a disposable GitHub Actions PostgreSQL database."""
import os
from types import SimpleNamespace

import psycopg
from fastapi import FastAPI
from fastapi.testclient import TestClient
from psycopg.types.json import Jsonb

from fsffl.persistence.postgres import PostgresPersistenceStore
from fsffl.product.championship_routes import ChampionshipArchive, install_championship_routes

DSN = f"postgresql://postgres:local_fixture_only@localhost:{os.environ['FIXTURE_DB_PORT']}/fixture"
with psycopg.connect(DSN) as db:
    db.execute("create schema fsffl")
    db.execute("""create table fsffl.derived_artifact (
       artifact_kind text not null, scope_kind text not null, scope_id text not null,
       input_fingerprint text not null, model_version text not null, payload jsonb not null,
       invalidated_at timestamptz, primary key (artifact_kind, scope_kind, scope_id, input_fingerprint, model_version))""")

def save(user, league, year, kind, data, invalidated=False):
    k = ChampionshipArchive._key(user, league, year, kind)
    with psycopg.connect(DSN) as db:
        db.execute("""insert into fsffl.derived_artifact
                      values (%s,%s,%s,%s,%s,%s,case when %s then now() else null end)""",
                   (k.artifact_kind,k.scope_kind,k.scope_id,k.input_fingerprint,k.model_version,Jsonb(data),invalidated))

def result(league, year, champion):
    return dict(leagueId=league,season=year,champion=champion,runnerUp="Runner-up",
                winningPoints=141.25,losingPoints=136.4,magazine={"story":"not part of the preview"})

class CountingStore(PostgresPersistenceStore):
    reads = 0
    def get_reusable_artifact_payloads(self, keys, *, fields):
        self.reads += 1
        return super().get_reusable_artifact_payloads(keys, fields=fields)
    def get_reusable_artifact(self, *args, **kwargs):
        raise AssertionError("Preview used a single-key read")
    def put_immutable_artifact(self, *args, **kwargs):
        raise AssertionError("Preview wrote an artifact")

def forbidden(*args, **kwargs):
    raise AssertionError("Preview reached a provider")

store=CountingStore(DSN)
state = SimpleNamespace(state_id="fixture-state", league=SimpleNamespace(season=2026,
      provider_refs=[SimpleNamespace(provider="sleeper", external_id="123")]))
app=FastAPI()
install_championship_routes(app,SimpleNamespace(get=lambda user: SimpleNamespace(league_state=state)),
                            store,lambda: "fixture-user",source_factory=forbidden)
client=TestClient(app)
def read():
    r=client.get("/api/reports/record-book/championship",params={"state_id":"fixture-state"})
    assert r.status_code==200,r.text
    return r.json()["championship"]

save("another-user","123",2026,"edition",result("123",2026,"Other owner"))
save("fixture-user","999",2026,"edition",result("999",2026,"Other league"))
save("fixture-user","123",2026,"edition",result("123",2026,"Invalidated"),invalidated=True)
assert read() is None and store.reads==1
store.reads=0
save("fixture-user","123",2025,"link",{"leagueId":"456"})
save("fixture-user","456",2025,"edition",result("456",2025,"Linked champ"))
assert read()==dict(season=2025,champion="Linked champ",runner_up="Runner-up",winning_points=141.25,losing_points=136.4)
assert store.reads==2
store.reads=0
save("fixture-user","123",2025,"edition",result("123",2025,"Direct champ"))
assert read()["champion"]=="Direct champ" and store.reads==1
k=ChampionshipArchive._key("fixture-user","123",2025,"edition")
payload=store.get_reusable_artifact_payloads([k,k],fields=["champion","season"])
assert payload=={k:{"champion":"Direct champ","season":2025}}
print("Actual PostgreSQL passed: empty 1 read, direct 1 read, linked 2 reads; scoped and projected; no writes or providers.")
store.close()
