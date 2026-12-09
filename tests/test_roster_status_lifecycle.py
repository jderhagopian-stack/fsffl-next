"""Guard the live status disclosure, not just the backend job count."""
import ast
import subprocess
from pathlib import Path
from types import SimpleNamespace


def test_hosted_disclosure_reads_bounded_exact_state_career_lifecycle():
    path = Path("src/fsffl/product/persistent_webapp.py")
    function = next(x for x in ast.parse(path.read_text()).body
                    if isinstance(x, ast.FunctionDef) and x.name == "_hosted_capability_readiness")
    # Execute the actual prefix that projects metadata. The remaining
    # presentation-manifest handling is covered by hosted continuity tests.
    end = next(i for i, x in enumerate(function.body) if isinstance(x, ast.Assign)
               and x.targets and isinstance(x.targets[0], ast.Name) and x.targets[0].id == "required")
    function.body = function.body[:end] + [ast.Return(value=ast.Name(id="payload", ctx=ast.Load()))]
    module = ast.fix_missing_locations(ast.Module(body=[function], type_ignores=[]))
    statuses = {"local-a": "running", "local-b": "failed", "local-c": "completed"}

    def read(context):
        status = statuses.get(context.league_state.state_id)
        return SimpleNamespace(status=SimpleNamespace(value=status)) if status else None

    class Coordinator:
        def readiness_record_for_state(self, context):
            return read(context)

        def current(self, _context):
            raise AssertionError("readiness must not restore or start work")

    env = {
        "_webapp": SimpleNamespace(_runtime_capability_readiness=lambda c: {"forecast": {"status": "full"}}),
        "_shapley_intrinsic_coordinator": Coordinator(),
        "_career_intrinsic_coordinator": Coordinator(),
        "_intrinsic_readiness_from_record": lambda record: {"status": "full"},
    }
    exec(compile(module, str(path), "exec"), env)
    for ident, status in statuses.items():
        context = SimpleNamespace(league_state=SimpleNamespace(state_id=ident),
                                  publication_generation_id="visible-gen")
        assert env["_hosted_capability_readiness"](context)["roster_value_build"] == {
            "status": status, "league_state_id": ident, "publication_generation_id": "visible-gen",
        }
    context = SimpleNamespace(league_state=SimpleNamespace(state_id="unseen"),
                              publication_generation_id="visible-gen")
    assert "roster_value_build" not in env["_hosted_capability_readiness"](context)


def test_actual_status_disclosure_tracks_work_and_preserves_real_warnings():
    shell = Path("src/fsffl/product/static/product_shell.js").read_text()
    production = shell[shell.index("const FSFFL_SHARED_READINESS_STEPS"):
                       shell.index("function fsfflStopSharedReadinessPolling")]
    subprocess.run(["node", "-e", production + """
      const assert=require('node:assert/strict');
      const capabilities={overall_status:'full',forecast:{status:'partial_nonblocking',evidence_basis:'preseason_baseline'},
        simulation:{status:'full'},current_value:{status:'full'},intrinsic:{status:'full'},
        roster_value_build:{status:'running',league_state_id:'shown',publication_generation_id:'exact'}};
      const state={route:'my_team',context:{league_id:'test',state_id:'shown',publication_generation_id:'exact'},
        intelligence:{job:{status:'completed',phase:'completed'},capability_readiness:capabilities}};
      const fsfflMyTeamState={valueLenses:{league_state_id:'shown',publication_generation_id:'exact',
         fsffl_intrinsic:{status:'unavailable'}}};
      const fsfflProductSurfaceHealth={};
      const summary={addEventListener(){}};
      const container={querySelector:(q)=>q==='summary'?summary:null,contains:()=>false,classList:{add(){}},dataset:{}};
      const document={querySelector:(q)=>q==='#fsffl-sync-state'?container:null};
      const window={fsfflStudioEnabled:true};
      const fsfflSharedReadinessJobActive=()=>state.intelligence.job.status==='running';
      fsfflRenderSharedReadiness();
      let html=container.innerHTML;
      assert.match(html,/Calculating roster values/);
      assert.match(html,/Roster Intrinsic<\\/b> Calculating/);
      assert.match(html,/Full-season projections<\\/b> Preseason estimates/);
      assert.match(html,/Playoff and title odds<\\/b> Available/);
      assert.doesNotMatch(html,/7 \\/ 7|Roster Intrinsic<\\/b> Unavailable|Some projections unavailable/);
      capabilities.roster_value_build.status='failed';
      fsfflRenderSharedReadiness();
      assert.match(container.innerHTML,/Roster values couldn’t be calculated/);
      assert.match(container.innerHTML,/Roster Intrinsic<\\/b> Unavailable/);
      capabilities.roster_value_build.status='completed';
      fsfflMyTeamState.valueLenses.fsffl_intrinsic.status='ready';
      fsfflRenderSharedReadiness();
      assert.match(container.innerHTML,/Full-season projections use preseason estimates/);
      assert.match(container.innerHTML,/Roster Intrinsic<\\/b> Available/);
      assert.doesNotMatch(container.innerHTML,/Calculating roster values|Some estimates are missing/);
      capabilities.forecast.evidence_basis='live_full_season';
      capabilities.forecast.status='full';
      fsfflRenderSharedReadiness();
      assert.match(container.innerHTML,/Intelligence current/);
      capabilities.roster_value_build.status='running';
      capabilities.roster_value_build.publication_generation_id='other-published-generation';
      fsfflRenderSharedReadiness();
      assert.doesNotMatch(container.innerHTML,/Calculating roster values/);
      capabilities.roster_value_build.publication_generation_id='exact';
      capabilities.roster_value_build.league_state_id='other-league-state';
      fsfflRenderSharedReadiness();
      assert.doesNotMatch(container.innerHTML,/Calculating roster values/);
      state.intelligence.job={status:'running',phase:'running_simulation'};
      fsfflRenderSharedReadiness();
      assert.match(container.innerHTML,/Updating intelligence/);
      assert.match(container.innerHTML,/4 \\/ 7/);
    """], check=True)
