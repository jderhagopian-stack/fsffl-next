"""Execute hosted lifecycle functions with bounded, synthetic dependencies."""
import ast
import logging
from contextlib import contextmanager, nullcontext
from pathlib import Path
from threading import Event, Thread, RLock
from types import SimpleNamespace as NS

import pytest


def function(path, name, namespace):
    # Extracted functions execute outside their module; supply the real new
    # presentation dependencies just as the production module imports them.
    from fsffl.product.intrinsic_presentation import (
        intrinsic_magnitude_coordinate, reproject_published_intrinsic,
    )
    from fsffl.product.reconciliation_intent import ReconciliationSyncIntent
    namespace.setdefault("sync_intent", ReconciliationSyncIntent())
    namespace.setdefault("reconciliation_lock", RLock())
    namespace.setdefault("reconciliation_sync_intents", {})
    from fsffl.product.current_season_reads import present_player_season
    namespace.setdefault("present_player_season", present_player_season)
    namespace.setdefault("season_comparison_service", None)
    namespace.setdefault("_season_comparison_service", NS(prepare=lambda *args, **kwargs: None))
    namespace.setdefault("logging", logging)
    namespace.setdefault("current_record_loader", None)
    namespace.setdefault("_strict_annual_unpublished", lambda ctx: False)
    namespace.setdefault("current_player_ids_loader", None)
    namespace.setdefault("_presentation_continuity", NS(annual_publication_hint=lambda ctx: None))
    namespace.setdefault("intrinsic_magnitude_coordinate", intrinsic_magnitude_coordinate)
    namespace.setdefault("reproject_published_intrinsic", reproject_published_intrinsic)
    tree = ast.parse(Path(path).read_text())
    node = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == name)
    node.returns = None
    exec(compile(ast.Module(body=[node], type_ignores=[]), path, 'exec'), namespace)
    return namespace[name]


@pytest.mark.parametrize('career_published', [True, False])
@pytest.mark.parametrize('snapshot_exists', [True, False])
@pytest.mark.parametrize('current_ready', [True, False])
@pytest.mark.parametrize('profile_mode', ['off', 'on', 'qualified', 'sidecar_failure'])
def test_startup_restores_without_scheduling_career(snapshot_exists, current_ready, career_published, profile_mode, monkeypatch):
    from fsffl.product.franchise_profile import FEATURE_ENV, enabled

    monkeypatch.setenv(FEATURE_ENV, '0' if profile_mode == 'off' else '1')
    monkeypatch.setenv('FSFFL_BETA_USERNAME', 'fixture-user')
    context = NS(league_state=NS(state_id='fixture-state', league=NS(league_id='fixture-league')),
                 selected_team_id='fixture-team', publication_generation_id='fixture-generation',
                 forecast_evidence=object(), value_evidence=object(), simulation_analytics=object())
    calls = []
    def forbidden(*args):
        raise AssertionError('startup must not acquire or fit Career')
    warnings, profile_calls = [], []
    logger = NS(info=lambda *args: None, warning=lambda *args: warnings.append(args))
    store, future = object(), object()
    def read_future(persistence, ctx, career_model, forecast_model):
        assert (persistence, ctx, career_model, forecast_model) == (store, context, 'career', 'forecast')
        profile_calls.append('read')
        if profile_mode == 'sidecar_failure':
            raise RuntimeError('optional restore failed')
        return future
    def read_exact_candidate(persistence, ctx):
        assert (persistence, ctx) == (store, context)
        if profile_mode == 'qualified':
            profile_calls.append('qualified')
            return future
        return None
    def write_profile(persistence, user, ctx, saved_future):
        assert (persistence, user, ctx, saved_future) == (store, 'fixture-user', context, future)
        profile_calls.append('save')
    ns = dict(_startup_restore_state={}, _beta_restore_user='fixture-user',
        _franchise_profile_enabled=enabled, _persistence_store=store,
        _heavy_work_coordinator=NS(claim=lambda **kwargs: nullcontext()),
        _player_future_forecast_cache=NS(_continuity_model_version=lambda: 'career'),
        VNEXT_FORECAST_VERSION='forecast', read_exact_saved_future=read_future, save_profile=write_profile,
        _journey_telemetry=NS(set_restore_id=lambda:(None,'fixture-restore'), reset_restore_id=lambda token:None),
        _runtime_store=NS(restore_user=lambda user:context, get=lambda user:context,
                         publication_sequence=lambda user: nullcontext(),
                         bind_publication_generation_id=lambda *args:calls.append('bind')),
        _shapley_intrinsic_coordinator=NS(restore_compatible_staged=lambda ctx:None,
            current=lambda ctx:NS(status='completed',contract=object()) if current_ready else None),
        IntrinsicBuildStatus=NS(COMPLETED='completed'),
        _career_intrinsic_coordinator=NS(restore_compatible_staged=lambda ctx:None,
            current=lambda ctx:NS(status="completed",contract=object()),request=forbidden),
        _presentation_continuity=NS(has_snapshot=lambda **kwargs:snapshot_exists,
            career_publication_matches=lambda *args:career_published),
        _prepare_presentation_for_user=forbidden,
        _promote_presentation_for_user=lambda *args:(calls.append('promote') or NS(publication_generation_id='new-generation')),
        _startup_restore_complete=Event(), _log_startup_runtime_readiness=lambda:None, _logger=logger)
    ns['_presentation_continuity'].load_annual_forecast_for_runtime = lambda ctx: None
    ns['_presentation_continuity'].annual_publication_hint = lambda ctx: None
    ns['_published_annual_display'] = lambda ctx: (False, None)
    ns['_restore_published_annual_values'] = function(
        'src/fsffl/product/persistent_webapp.py', '_restore_published_annual_values', ns,
    )
    ns['read_exact_owned_y23'] = read_exact_candidate
    ns['_saved_trade_annual_forecast'] = function(
        'src/fsffl/product/persistent_webapp.py', '_saved_trade_annual_forecast', ns,
    )
    run = function('src/fsffl/product/persistent_webapp.py','_run_lightweight_startup_restore',ns)
    run()
    assert ns['_startup_restore_state']['status'] == 'complete'
    # The live 3-Year lens now comes from Career Current Y1-Y3 components, so
    # presentation repair depends on the Career-backed publication, not on a
    # separately staged Shapley artifact.
    assert calls == (['promote'] if not (snapshot_exists and career_published) else [])
    assert profile_calls == {
        'off': [], 'on': ['read', 'save'], 'qualified': ['qualified', 'save'],
        'sidecar_failure': ['read'],
    }[profile_mode]
    assert any('Optional franchise profile restore failed' in args[0] for args in warnings) == (profile_mode == 'sidecar_failure')


def test_presentation_allocations_wait_for_existing_heavy_work():
    from fsffl.product.resource_coordinator import HeavyWorkCoordinator
    coordinator = HeavyWorkCoordinator()
    entered, requested, sequence_entered = Event(), Event(), Event()
    context = NS(league_state=NS(state_id='fixture-state'), selected_team_id='fixture-team',publication_generation_id='fixture-generation')
    result_object = NS(publication_generation_id='published')
    bound = []
    @contextmanager
    def sequence(user):
        sequence_entered.set()
        yield
    ns = dict(_presentation_continuity=NS(enabled=True),_heavy_work_coordinator=coordinator,
              _compose_presentation_for_user=lambda *args:(entered.set() or result_object),
              _runtime_store=NS(publication_sequence=sequence,get=lambda user:context,
                                bind_publication_generation_id=lambda *args:bound.append(args)))
    promote = function('src/fsffl/product/persistent_webapp.py','_promote_presentation_for_user',ns)
    result = []
    def worker():
        requested.set()
        result.append(promote('fixture-user',context))
    with coordinator.claim(kind='intrinsic',key='fixture-build'):
        thread = Thread(target=worker)
        thread.start()
        assert requested.wait(1)
        assert not entered.wait(.05)
        assert not sequence_entered.is_set()
    thread.join(2)
    assert not thread.is_alive()
    assert result == [result_object]
    assert bound == [('fixture-user','published')]


@pytest.mark.parametrize('changed', ['state', 'team', 'generation'])
def test_startup_promotion_revalidates_identity_after_waiting_for_memory(changed):
    from fsffl.product.resource_coordinator import HeavyWorkCoordinator
    coordinator = HeavyWorkCoordinator()
    original = NS(league_state=NS(state_id='fixture-state'), selected_team_id='fixture-team',
                  publication_generation_id='fixture-generation')
    active = [original]
    requested, sequence_entered = Event(), Event()
    @contextmanager
    def sequence(user):
        sequence_entered.set()
        yield
    def forbidden(*args):
        raise AssertionError('obsolete startup cannot compose or bind')
    ns = dict(_presentation_continuity=NS(enabled=True),_heavy_work_coordinator=coordinator,
              _compose_presentation_for_user=forbidden,
              _runtime_store=NS(publication_sequence=sequence,get=lambda user:active[0],
                                bind_publication_generation_id=forbidden))
    promote = function('src/fsffl/product/persistent_webapp.py','_promote_presentation_for_user',ns)
    result = []
    def worker():
        requested.set()
        result.append(promote('fixture-user',original))
    with coordinator.claim(kind='intrinsic',key='fixture-build'):
        thread = Thread(target=worker)
        thread.start()
        assert requested.wait(1)
        assert not sequence_entered.wait(.05)
        fields = dict(league_state=original.league_state,selected_team_id=original.selected_team_id,
                      publication_generation_id=original.publication_generation_id)
        fields[{'state':'league_state','team':'selected_team_id','generation':'publication_generation_id'}[changed]] = (
            NS(state_id='new-state') if changed == 'state' else 'new-identity')
        active[0] = NS(**fields)
    thread.join(2)
    assert not thread.is_alive()
    assert result == [None]


@pytest.mark.parametrize('preparation_fails', [False, True])
def test_optional_career_is_requested_only_after_durable_core_publication(preparation_fails):
    from fsffl.product.resource_coordinator import HeavyWorkCoordinator
    coordinator = HeavyWorkCoordinator()
    requested, sequence_entered = Event(), Event()
    calls = []
    locked = False
    context = NS(league_state=NS(state_id='fixture-state',league=NS(league_id='fixture-league')))
    @contextmanager
    def sequence(user):
        nonlocal locked
        locked = True
        sequence_entered.set()
        try:yield
        finally:locked = False
    @contextmanager
    def read(user,ctx):
        yield
    def publish(*args,**kwargs):
        calls.append('publish')
        return context
    def prepare(user,ctx):
        assert not locked
        assert calls == ['checkpoint','compose','publish','durable']
        calls.append('career')
        if preparation_fails:raise RuntimeError('optional failure')
    store = NS(publication_sequence=sequence,get=lambda user:context,working_context=lambda user:context,
        checkpoint_working_generation=lambda user:(calls.append('checkpoint') or True),
        read_context=read,publish_working_generation=publish,
        wait_for_checkpoint=lambda *args,**kwargs:(calls.append('durable') or True))
    promoter = lambda *args:(calls.append('compose') or NS(publication_generation_id='fixture-generation'))
    def claim(**kwargs):
        requested.set()
        return coordinator.claim(**kwargs)
    ns = dict(store=store,heavy_claim=claim,application=NS(state=NS(presentation_preparer=prepare,presentation_promoter=promoter)),
              _logger=NS(exception=lambda *args:calls.append('optional-error')))
    run = function('src/fsffl/product/webapp.py','publish_working_generation',ns)
    results = []
    with coordinator.claim(kind='intrinsic',key='fixture-build'):
        thread = Thread(target=lambda:results.append(run('fixture-user')))
        thread.start()
        assert requested.wait(1)
        assert not sequence_entered.wait(.05)
    thread.join(2)
    assert not thread.is_alive()
    assert results == [context]
    assert calls == ['checkpoint','compose','publish','durable','career'] + (['optional-error'] if preparation_fails else [])


def test_hosted_wrapper_forwards_approved_reference_coordinates():
    standard = (object(),)
    league = (object(),)
    seen = {}
    def builder(state, **kwargs):
        seen.update(kwargs)
        return 'candidate-result'
    reader = object()
    ns = dict(build_live_p0_rostered_candidate_forecasts=builder,_projection_history_store=reader)
    run = function('src/fsffl/product/persistent_webapp.py','_hosted_career_candidate_builder',ns)
    assert "candidate_builder=_hosted_career_candidate_builder" in Path('src/fsffl/product/persistent_webapp.py').read_text()
    assert run(object(),projection_history_as_of='cutoff',
               reference_standard_year_one=standard,reference_league_year_one=league) == 'candidate-result'
    assert seen == dict(projection_history_as_of='cutoff',projection_history_reader=reader,
                        reference_standard_year_one=standard,reference_league_year_one=league,
                        retain_ros_runtime_details=False)


def test_all_live_source_corrections_change_manifest_binding():
    from datetime import UTC, datetime
    from fsffl.product.p0_live_candidate_runtime import (
        LIVE_INPUT_SOURCE_NAMES, live_source_manifest, valid_live_source_manifest,
    )
    from fsffl.persistence.contracts import canonical_fingerprint
    fingerprints = {name:'a'*64 for name in LIVE_INPUT_SOURCE_NAMES}
    original = live_source_manifest(captured_at=datetime(2026,10,16,tzinfo=UTC),fingerprints=fingerprints)
    assert valid_live_source_manifest(original)
    bound = canonical_fingerprint('career-complete-live-inputs-v1','publication',original['digest'])
    for name in LIVE_INPUT_SOURCE_NAMES:
        revised = live_source_manifest(captured_at=datetime(2026,10,16,tzinfo=UTC),
            fingerprints={**fingerprints,name:'b'*64})
        assert valid_live_source_manifest(revised)
        assert canonical_fingerprint('career-complete-live-inputs-v1','publication',revised['digest']) != bound
    assert not valid_live_source_manifest({**original,'fingerprints':{}})


def test_typed_weekly_prior_and_catalog_corrections_change_source_digests():
    from dataclasses import replace
    from datetime import UTC, datetime
    from fsffl.providers.sleeper_weekly_stats import SleeperWeeklyStatLine, SleeperSeasonStatLine
    from fsffl.product.p0_live_candidate_runtime import _rows_digest, _input_digest
    captured = datetime(2026,10,16,tzinfo=UTC)
    weekly = SleeperWeeklyStatLine('fixture-player',2026,5,{'rush_yd':10.},captured)
    prior = SleeperSeasonStatLine('fixture-player',2025,{'rush_yd':100.},captured)
    assert _rows_digest((weekly,)) != _rows_digest((replace(weekly,stats={'rush_yd':11.}),))
    assert _rows_digest((prior,)) != _rows_digest((replace(prior,stats={'rush_yd':101.}),))
    assert _input_digest({'fixture-player':{'years_exp':1}}) != _input_digest({'fixture-player':{'years_exp':2}})


def test_completed_career_waits_for_visible_presentation_before_serializing(monkeypatch):
    from fastapi import FastAPI
    from fastapi.responses import JSONResponse
    import fsffl.product.foundation4_shadow_routes as routes
    from datetime import UTC, datetime
    state = NS(state_id='fixture-state')
    context = NS(league_state=state, publication_generation_id='old-generation')
    serialized = []
    contract = NS(model_dump=lambda **kwargs:(serialized.append(True) or {'estimates':[]}))
    record = NS(status=routes.IntrinsicBuildStatus.COMPLETED, contract=contract,
                league_state_id=state.state_id, intrinsic_input_fingerprint='career-dependency')
    visible = [False]
    monkeypatch.setattr(routes, '_career_position_depth_rows', lambda *args: [])
    monkeypatch.setattr(routes, 'career_lens_for_publication', lambda *args, **kwargs: ({}, {}))
    monkeypatch.setattr(routes, 'build_dynasty_position_rooms', lambda *args, **kwargs: [])
    app = FastAPI()
    routes.install_career_intrinsic_routes(app,
        runtime_store=NS(get=lambda user:context),
        loader=NS(pin_build_context=lambda ctx:NS(career_fingerprint_evaluation_as_of=datetime.now(UTC))),
        coordinator=NS(current=lambda ctx:record),
        career_publication_validator=lambda ctx, rec:visible[0])
    career = next(r.endpoint for r in app.routes if r.path == routes.CAREER_INTRINSIC_ENDPOINT)
    dynasty = next(r.endpoint for r in app.routes if r.path == '/api/league/dynasty-position-rooms')
    request = NS(url=NS(path=routes.CAREER_INTRINSIC_ENDPOINT))
    pending = career(request, state_id=state.state_id,
                     publication_generation_id='old-generation', user_id='fixture-user')
    assert isinstance(pending, JSONResponse) and pending.status_code == 202
    assert b'publication_pending' in pending.body
    assert serialized == []  # No large contract allocation while promotion is pending.
    assert dynasty(state.state_id, 'old-generation', 'fixture-user')['status'] == 'preparing'
    context.publication_generation_id = 'new-generation'
    visible[0] = True
    obsolete = career(request, state_id=state.state_id,
                      publication_generation_id='old-generation', user_id='fixture-user')
    assert obsolete.status_code == 409 and serialized == []
    ready = career(request, state_id=state.state_id,
                   publication_generation_id='new-generation', user_id='fixture-user')
    assert ready['status'] == 'ready'
    assert ready['publication_generation_id'] == 'new-generation'
    assert serialized == [True]
    assert dynasty(state.state_id, 'new-generation', 'fixture-user')['status'] == 'ready'


@pytest.mark.parametrize('published', [True, False])
def test_value_lens_overlay_waits_for_its_published_career_dependency(published):
    context = NS(league_state=NS(state_id='fixture-state'), publication_generation_id='generation',
                 forecast_evidence=object())
    record = object()
    consumed = []
    def attach(payload, **kwargs):
        consumed.append(kwargs['record'])
        return dict(payload)
    ns = dict(career_record_loader=lambda ctx:record,
              career_publication_validator=lambda ctx, rec:published,
              background_coordinator=None,attach_career_player_lenses=attach)
    overlay = function('src/fsffl/product/league_value_lens_routes.py','with_career',ns)
    overlay({'league_state_id':'fixture-state','publication_generation_id':'generation'},context,persisted=True)
    assert consumed == [record if published else None]


def test_player_intelligence_withholds_unpublished_career_without_changing_current():
    from fastapi import FastAPI
    from fsffl.product.intrinsic_background import IntrinsicBuildStatus
    from fsffl.product.career_presentation import career_lens_for_publication
    from fsffl.value.shapley_intrinsic_contract import ShapleyIntrinsicAvailability
    current = NS(status=NS(value='ready'), estimates=(object(),), status_reason=None)
    career = NS(status=IntrinsicBuildStatus.COMPLETED, league_state_id='fixture-state',
        intrinsic_input_fingerprint='career-fp',contract=NS(estimates=(
            NS(player_id='fixture-a',raw_career_forward_reference=10.),
            NS(player_id='fixture-b',raw_career_forward_reference=20.))))
    runtime = NS(league_state=NS(state_id='fixture-state'), publication_generation_id='old')
    checks = []
    def validate(context, record):
        checks.append((context.publication_generation_id, record))
        return context.publication_generation_id == 'new'
    ns = dict(app=FastAPI(), Depends=lambda fn:None, require_user=lambda:None,
        _validated_player_id=lambda pid:pid, runtime_store=NS(get=lambda user:runtime),
        intrinsic_coordinator=NS(current=lambda ctx:NS(status=IntrinsicBuildStatus.COMPLETED,contract=current)),
        build_player_intelligence_overview=lambda *args,**kwargs:{'value':{'raw_shapley_marginal_points':7.5}},
        future_forecasts=object(), career_record_loader=lambda ctx:career,
        career_publication_validator=validate, career_lens_for_publication=career_lens_for_publication,
        career_reference_ids_from_current=lambda rec:frozenset({'fixture-a','fixture-b'}),
        IntrinsicBuildStatus=IntrinsicBuildStatus,ShapleyIntrinsicAvailability=ShapleyIntrinsicAvailability,
        _logger=NS(info=lambda *args:None))
    endpoint = function('src/fsffl/product/player_intelligence_routes.py','player_intelligence',ns)
    pending = endpoint('fixture-a','fixture-user')
    assert pending['publication_generation_id'] == 'old'
    assert pending['value']['career_status'] == 'unavailable'
    assert pending['value']['raw_career_forward_reference'] is None
    assert pending['value']['raw_shapley_marginal_points'] == 7.5
    runtime.publication_generation_id = 'new'
    ready = endpoint('fixture-a','fixture-user')
    assert ready['publication_generation_id'] == 'new'
    assert ready['value']['raw_career_forward_reference'] == 10.
    assert ready['value']['career_intrinsic_index'] == 0.
    assert ready['value']['raw_shapley_marginal_points'] == 7.5
    assert checks == [('old',career),('new',career)]
    source = Path('src/fsffl/product/persistent_webapp.py').read_text().split('install_player_intelligence_routes(',1)[1].split('install_provisional_k_dst_routes(',1)[0]
    assert 'career_publication_validator=_presentation_continuity.career_publication_matches' in source


def test_heavy_admission_refuses_over_hard_cap_and_releases_ownership(monkeypatch):
    import fsffl.product.resource_coordinator as resource
    resident = 513 * 1024 * 1024
    monkeypatch.setattr(resource, 'current_rss_bytes', lambda: resident)
    monkeypatch.setattr(resource, 'process_peak_rss_bytes', lambda: resident)
    monkeypatch.setattr(resource, 'release_unused_process_memory', lambda **kwargs: {})
    coordinator = resource.HeavyWorkCoordinator(memory_limit_bytes=512 * 1024 * 1024)
    with pytest.raises(MemoryError, match='before heavy-work admission'):
        with coordinator.claim(kind='intrinsic',key='fixture'):
            raise AssertionError('over-limit model work must not start')
    assert coordinator.snapshot().active_kind is None
    assert coordinator.snapshot().waiting_count == 0


def test_heavy_admission_reclaims_before_work_and_preserves_career_target_exception(monkeypatch):
    import fsffl.product.resource_coordinator as resource
    resident = [513 * 1024 * 1024]
    monkeypatch.setattr(resource, 'current_rss_bytes', lambda: resident[0])
    monkeypatch.setattr(resource, 'process_peak_rss_bytes', lambda: resident[0])
    def reclaim(**kwargs):
        resident[0] = 455 * 1024 * 1024
        return {}
    monkeypatch.setattr(resource, 'release_unused_process_memory', reclaim)
    coordinator = resource.HeavyWorkCoordinator(memory_limit_bytes=512 * 1024 * 1024)
    with coordinator.claim(kind='intrinsic',key='fixture'):
        assert resident[0] > coordinator.memory_budget_bytes
        assert resident[0] < 512 * 1024 * 1024
    assert coordinator.snapshot().active_kind is None


def test_shapley_integer_memoization_is_bounded_and_eviction_preserves_exact_results():
    import fsffl.value.shapley_intrinsic as shapley
    caps = (((0,),12),((1,),24),((2,),36),((3,),12),((0,1,2,3),96))
    valid, options = shapley._valid_counts_cached, shapley._replacement_options_cached
    valid.cache_clear(); options.cache_clear()
    try:
        for n in range(shapley.SHAPLEY_FEASIBILITY_CACHE_MAXSIZE + 257):
            counts = (n%48,(n//48)%48,(n//2304)%24,0)
            incoming = n%4
            assert options(caps,counts,incoming) == options.__wrapped__(caps,counts,incoming)
        for cache in (valid,options):
            info = cache.cache_info()
            assert info.maxsize == shapley.SHAPLEY_FEASIBILITY_CACHE_MAXSIZE == 32768
            assert info.currsize <= info.maxsize
        # Earlier keys may have been evicted; recomputation is still identical.
        for incoming in range(4):
            assert options(caps,(0,0,0,0),incoming) == options.__wrapped__(caps,(0,0,0,0),incoming)
    finally:
        valid.cache_clear(); options.cache_clear()


def test_shapley_stage_cleanup_preserves_integer_results():
    import fsffl.value.shapley_intrinsic as shapley
    caps = (((0,), 12), ((0, 1, 2, 3), 96))
    counts = (12, 24, 36, 12)
    shapley.clear_shapley_execution_caches()
    expected = tuple(shapley._replacement_options_cached(caps, counts, i) for i in range(4))
    assert shapley.clear_shapley_execution_caches() > 0
    assert shapley._valid_counts_cached.cache_info().currsize == 0
    assert shapley._replacement_options_cached.cache_info().currsize == 0
    assert tuple(shapley._replacement_options_cached(caps, counts, i) for i in range(4)) == expected
    shapley.clear_shapley_execution_caches()


@pytest.mark.parametrize('after_reclaim,blocked', [(455, False), (513, True)])
def test_career_stage_reclaims_before_checking_unchanged_hard_limit(monkeypatch, after_reclaim, blocked):
    from fsffl.product import dynamic_career_composition as bridge
    from fsffl.product import resource_coordinator as resource
    calls = []
    monkeypatch.delenv('FSFFL_MEMORY_LIMIT_BYTES', raising=False)
    monkeypatch.setattr(bridge, 'clear_shapley_execution_caches', lambda: calls.append('clear'))
    monkeypatch.setattr(resource, 'release_unused_process_memory', lambda **kw: calls.append(kw['label']))
    def rss():
        calls.append('rss')
        return after_reclaim * 1024 * 1024
    monkeypatch.setattr(resource, 'current_rss_bytes', rss)
    if blocked:
        with pytest.raises(MemoryError, match='hard memory limit reached before fixture-stage'):
            bridge._reclaim_career_stage('fixture-stage')
    else:
        bridge._reclaim_career_stage('fixture-stage')
    assert calls == ['clear', 'fixture-stage', 'rss']


@pytest.mark.parametrize('retry_after_reuse', [False, True])
@pytest.mark.parametrize('preparation_fails', [False, True])
def test_explicit_core_reuse_retries_optional_career_without_rebuilding(retry_after_reuse, preparation_fails):
    calls = []
    context = NS(league_state=NS(state_id='fixture-state'))
    def prepare(user, runtime):
        assert user == 'fixture-user' and runtime is context
        calls.append('prepare')
        if preparation_fails:
            raise RuntimeError('optional failure')
    ns = dict(reconcile=lambda progress:'core reused',
        retry_optional_after_reuse=retry_after_reuse,
        require_active_league_identity=lambda:calls.append('identity'),
        store=NS(get=lambda user:context,working_generation_active=lambda user:False),
        application=NS(state=NS(presentation_preparer=prepare)),
        user_id='fixture-user',_logger=NS(exception=lambda *args:calls.append('optional-error')))
    run = function('src/fsffl/product/webapp.py','work',ns)
    assert run(lambda *args:None) == 'core reused'
    assert calls == (['identity','prepare'] + (['optional-error'] if preparation_fails else [])
                     if retry_after_reuse else [])


@pytest.mark.parametrize('retry', [False, True])
@pytest.mark.parametrize('status,incomplete', [('failed',False),('completed',True),('completed',False),('running',True)])
def test_explicit_retry_discards_only_failed_or_base_only_terminal_career(retry,status,incomplete):
    from threading import RLock
    calls = []
    context = NS(league_state=NS(state_id='fixture-state'))
    old_key = ('fixture-user','fixture-state','fixture-fp')
    previous = NS(status=status,contract=NS(incomplete=incomplete),intrinsic_input_fingerprint='fixture-fp')
    ns = dict(_shapley_intrinsic_coordinator=NS(current=lambda ctx:NS(status='completed',contract=object())),
        _career_intrinsic_coordinator=NS(current=lambda ctx:previous,
            discard_terminal=lambda ctx:(calls.append('clear-record') or True),
            request=lambda ctx:(calls.append('request') or NS(status='completed'))),
        _career_intrinsic_loader=NS(retryable_incomplete_contract=lambda c:c.incomplete,
            clear_user_cache=lambda user:calls.append('clear-loader')),
        IntrinsicBuildStatus=NS(COMPLETED='completed',FAILED='failed',QUEUED='queued',RUNNING='running'),
        _dynasty_followup_lock=RLock(),_dynasty_followups={old_key})
    run = function('src/fsffl/product/persistent_webapp.py','_prepare_presentation_for_user',ns)
    run('fixture-user',context,retry_incomplete=retry)
    cleared = retry and (status == 'failed' or status == 'completed' and incomplete)
    assert calls == (['clear-record','clear-loader'] if cleared else []) + ['request']
    assert (old_key in ns['_dynasty_followups']) is not cleared


def test_explicit_retry_reexecutes_failed_real_coordinator_with_same_identity():
    from threading import RLock
    from fsffl.product.intrinsic_background import ShapleyIntrinsicBackgroundCoordinator, IntrinsicBuildStatus
    calls = []
    context = NS(user_id='fixture-user',league_state=NS(state_id='fixture-state',league=NS(league_id='fixture-league')))
    def loader(ctx):
        assert ctx is context
        calls.append('load')
        if len(calls) == 1:
            raise RuntimeError('fixture transient failure')
        return NS(estimates=())
    coordinator = ShapleyIntrinsicBackgroundCoordinator(loader,
        forecast_coordinate_resolver=lambda ctx:'fixture-coordinate',
        intrinsic_input_fingerprint_resolver=lambda ctx:'unchanged-fingerprint')
    try:
        first = coordinator.wait_for_terminal(context,timeout_seconds=2)
        assert first.status == IntrinsicBuildStatus.FAILED
        ns = dict(_shapley_intrinsic_coordinator=NS(current=lambda ctx:NS(
                status=IntrinsicBuildStatus.COMPLETED,contract=object())),
            _career_intrinsic_coordinator=coordinator,
            _career_intrinsic_loader=NS(clear_user_cache=lambda user:None,
                retryable_incomplete_contract=lambda contract:False),
            IntrinsicBuildStatus=IntrinsicBuildStatus,
            _dynasty_followup_lock=RLock(),_dynasty_followups=set(),
            Thread=lambda **kwargs:NS(start=lambda:None),
            _publish_dynasty_presentation_followup=lambda *args:None,
            _logger=NS(exception=lambda *args:None))
        prepare = function('src/fsffl/product/persistent_webapp.py','_prepare_presentation_for_user',ns)
        prepare('fixture-user',context,retry_incomplete=True)
        final = coordinator.wait_for_terminal(context,timeout_seconds=2)
        assert final.status == IntrinsicBuildStatus.COMPLETED
        assert final.intrinsic_input_fingerprint == first.intrinsic_input_fingerprint
        assert calls == ['load','load']
        prepare('fixture-user',context,retry_incomplete=True)
        assert calls == ['load','load']
    finally:
        coordinator._executor.shutdown(wait=True)


def test_explicit_core_reuse_selects_retry_hook_without_generic_preparation():
    calls = []
    context = object()
    def forbidden(*args):
        raise AssertionError('use the explicit retry hook')
    ns = dict(reconcile=lambda progress:'core reused',retry_optional_after_reuse=True,
        require_active_league_identity=lambda:None,
        store=NS(get=lambda user:context,working_generation_active=lambda user:False),
        application=NS(state=NS(presentation_preparer=forbidden,
            presentation_retry_preparer=lambda user,ctx:calls.append((user,ctx)))),
        user_id='fixture-user',_logger=NS(exception=forbidden))
    run = function('src/fsffl/product/webapp.py','work',ns)
    assert run(lambda *args:None) == 'core reused'
    assert calls == [('fixture-user',context)]
    assert 'retry_incomplete=True' in Path('src/fsffl/product/persistent_webapp.py').read_text()


@pytest.mark.parametrize('watchdog_failed', [False, True])
def test_explicit_terminal_discard_preserves_active_coalesced_work(watchdog_failed):
    from fsffl.product.intrinsic_background import ShapleyIntrinsicBackgroundCoordinator, IntrinsicBuildStatus
    from threading import Event
    entered, release = Event(), Event()
    context = NS(user_id='fixture-user',league_state=NS(state_id='fixture-state',league=NS(league_id='fixture-league')))
    def loader(ctx):
        entered.set()
        assert release.wait(2)
        return NS(estimates=())
    coordinator = ShapleyIntrinsicBackgroundCoordinator(loader,
        forecast_coordinate_resolver=lambda ctx:'fixture-coordinate',
        intrinsic_input_fingerprint_resolver=lambda ctx:'fixture-fingerprint')
    try:
        coordinator.request(context)
        assert entered.wait(1)
        if watchdog_failed:
            coordinator._set(coordinator._key(context),status=IntrinsicBuildStatus.FAILED,
                             error='HardWatchdogError: fixture')
        from time import monotonic
        started = monotonic()
        assert not coordinator.discard_terminal(context)
        assert monotonic() - started < .25
        assert coordinator.current(context).status == (
            IntrinsicBuildStatus.FAILED if watchdog_failed else IntrinsicBuildStatus.RUNNING)
        release.set()
        coordinator._executor.shutdown(wait=True)
        completed = coordinator.current(context)
        assert completed.status == IntrinsicBuildStatus.COMPLETED
        assert coordinator.discard_terminal(context)
        assert coordinator.current(context) is None
    finally:
        release.set()
        coordinator._executor.shutdown(wait=True)


@pytest.mark.parametrize('reason,retryable', [
    ('dynamic P0 acquisition failed: fixture provider error',True),
    ('accepted Foundation 4 dynamic materializer failed: fixture fit error',True),
    ('accepted Foundation 4 dynamic materializer input bundle is not configured for the hosted process',True),
    ('active backup lacks a complete single-source Year-1 projection',False),
    ('Year-1 raw evidence failed strict scoring coverage',False),
    ('canonical identity/feature evidence missing for player',False),
    ('verified missing player-specific evidence',False),
])
def test_retry_classification_uses_batch_error_boundary_not_numeric_membership(reason,retryable):
    from fsffl.product.foundation4_career_forward_runtime import CareerIntrinsicLoader
    loader = CareerIntrinsicLoader(current_intrinsic_loader=lambda ctx:None,
        current_intrinsic_fingerprint_resolver=lambda ctx:'fixture-current',
        expanded_career_contract_loader=lambda *args:None,
        expanded_career_contract_fingerprint_resolver=lambda ctx:'fixture-expansion')
    assert loader.retryable_incomplete_contract(NS(player_coverage_failures={'fixture':reason})) is retryable


@pytest.mark.parametrize('comparison_fails', [False, True])
def test_refresh_prepares_comparison_before_optional_career_readiness(comparison_fails, caplog):
    context = NS(league_state=NS(state_id='fixture-state'))
    calls = []
    def prepare(ctx, *, force=False):
        # The owned forecast phase already selected the common cohort. A late
        # presentation retry may reuse it but must not independently recapture.
        assert ctx is context and force is False
        calls.append('comparison')
        if comparison_fails:
            raise ValueError('synthetic unavailable comparison')
    namespace = dict(
        _season_comparison_service=NS(prepare=prepare),
        _shapley_intrinsic_coordinator=NS(current=lambda ctx: calls.append('current') or None),
    )
    run = function('src/fsffl/product/persistent_webapp.py', '_prepare_presentation_for_user', namespace)
    run('fixture-user', context, retry_incomplete=True)
    assert calls == ['comparison', 'current']
    assert ('Optional season comparison preparation failed' in caplog.text) is comparison_fails


def test_warm_annual_current_read_restores_pinned_contract_but_atlas_only_reads_ids():
    """Represents the completed record after Career drops its last strong owner."""
    from datetime import UTC, datetime
    from weakref import ref
    from fsffl.product.intrinsic_background import (
        IntrinsicBuildRecord, IntrinsicBuildStatus, ShapleyIntrinsicBackgroundCoordinator,
    )
    class Contract:
        pass
    def forbidden(*args, **kwargs):
        raise AssertionError("Must never run a build or pick a new fingerprint")
    now = datetime.now(UTC)
    ctx = NS(user_id="owner", selected_team_id="a", publication_generation_id="published",
             league_state=NS(state_id="state", league=NS(league_id="league")),
             working_annual_dependencies=None)
    coord = ShapleyIntrinsicBackgroundCoordinator(
        forbidden, intrinsic_input_fingerprint_resolver=forbidden,
        forecast_coordinate_resolver=lambda _: "qualified",
    )
    original = Contract()
    released = IntrinsicBuildRecord(
        "owner", "state", "qualified", "current", IntrinsicBuildStatus.COMPLETED,
        now, now, contract_ref=ref(original), active_player_ids=frozenset({"p1"}),
    )
    del original
    assert released.contract_ref() is None
    coord._records[("owner", "league", "current")] = released
    bound = ("forecast", "current", "career")
    selected = {"bound": bound}
    contract = NS(estimates=(NS(player_id="p1"),))
    calls = []
    def restore(context, **kwargs):
        assert context is ctx
        calls.append(kwargs)
        if selected.get("supersede"):
            selected["bound"] = ("new-forecast", "new-current", "new-career")
        return contract
    ns = dict(_presentation_continuity=NS(
                  annual_publication_hint=lambda _: selected["bound"],
                  load_annual_forecast_for_runtime=lambda _: NS(
                      forecast_fingerprint="forecast", current_input_fingerprint="current",
                      career_input_fingerprint="career", contract=NS(forecast_model_version="hybrid"))),
              _runtime_store=NS(get=lambda _: ctx), _shapley_intrinsic_coordinator=coord,
              _shapley_intrinsic_loader=NS(_restore_persisted=restore),
              _heavy_work_coordinator=NS(claim=lambda **kw: nullcontext()))
    try:
        cohort = function("src/fsffl/product/persistent_webapp.py", "_published_current_player_ids", ns)
        read = function("src/fsffl/product/persistent_webapp.py", "_published_current_record", ns)
        assert cohort(ctx) == frozenset({"p1"})
        selected["bound"] = None
        assert cohort(ctx) == frozenset({"p1"})
        assert calls == []
        selected["bound"] = bound
        assert read(ctx).contract is contract
        assert read(ctx).contract is contract
        assert calls == [{"input_fingerprint": "current", "forecast_model_version": "hybrid"}]
        assert cohort(ctx) == frozenset({"p1"})
        coord._records[("owner", "league", "current")] = released
        selected["supersede"] = True
        assert read(ctx) is None
        assert coord._records[("owner", "league", "current")] is released
    finally:
        coord._executor.shutdown(wait=False)


def test_shared_launch_admission_requires_exact_existing_receipts_and_no_live_manifest(monkeypatch):
    import os
    monkeypatch.setenv("FSFFL_SHARED_Y23_CUTOVER", "1")
    context = NS(user_id="owner", publication_generation_id="preview", selected_team_id="a",
                 league_state=object(), forecast_evidence=object(), value_evidence=object(),
                 simulation_analytics=object())
    exact = {"receipt": True, "input": True, "published": None,
             "archive": False, "career_reason": None}
    reads = []
    def receipt(store, runtime):
        assert runtime is context
        reads.append("receipt")
        return object() if exact["receipt"] else None
    def intake(store, runtime):
        assert runtime is context
        reads.append("input")
        return object() if exact["input"] else None
    ns = dict(os=os, _qualified_y23_enabled=lambda user: user == "owner",
              _presentation_continuity=NS(
                  annual_publication_hint=lambda _: exact["published"],
                  load_for_runtime=lambda **kw: {"career_intrinsic": {"reason": exact["career_reason"]}},
              ),
              MARKET_VALUE_LENSES_ROSTERED_SURFACE="rostered",
              read_coverage_capsule=lambda *_: None,
              published_coverage_has_exact_archive=lambda *_: exact["archive"],
              _persistence_store=object(), read_exact_owned_y23=receipt,
              load_prequalified_y23_input=intake)
    pending = function("src/fsffl/product/persistent_webapp.py", "_shared_annual_cutover_pending", ns)
    assert pending(context)
    assert reads == ["receipt", "input"]
    exact["input"] = False
    assert not pending(context)
    exact["receipt"] = False
    assert not pending(context)
    assert reads[-1] == "receipt"
    reads.clear()
    exact["published"] = ("forecast", "current", "career")
    assert not pending(context)
    exact["career_reason"] = "Career display reference is incomplete"
    assert not pending(context)
    exact["archive"] = True
    assert pending(context)
    exact["career_reason"] = "another kind of outage"
    assert not pending(context)
    exact["career_reason"] = None
    assert not pending(context)
    exact["published"] = None
    context.user_id = "other"
    assert not pending(context)
    context.user_id = "owner"
    monkeypatch.setenv("FSFFL_SHARED_Y23_CUTOVER", "0")
    assert not pending(context)
    assert not reads


def test_shared_cutover_releases_waiters_current_record_before_career_wait():
    from weakref import ref
    from fsffl.product.intrinsic_background import IntrinsicBuildStatus
    class Current:
        pass
    record = Current()
    record.status = IntrinsicBuildStatus.COMPLETED
    record.contract = object()
    record.intrinsic_input_fingerprint = 'current'
    held = [record]
    weak = ref(record)
    del record
    from dataclasses import replace
    from fsffl.product.runtime import UserRuntimeContext
    context = UserRuntimeContext(user_id='owner', league_state=NS(state_id='s'), working_annual_forecast=object())
    completed = []
    def career(ctx):
        assert ctx == replace(context, working_current_input="current")
        assert context.working_current_input is None
        assert weak() is None
        return NS(status=IntrinsicBuildStatus.COMPLETED, contract=object(),
                  intrinsic_input_fingerprint='career')
    ns = dict(
        IntrinsicBuildStatus=IntrinsicBuildStatus,
        IntrinsicBuildSuperseded=RuntimeError,
        _prepare_working_annual_forecast=lambda ctx:ctx,
        _runtime_store=NS(working_generation_active=lambda _:True,
                          complete_working_annual_values=lambda *args:completed.append(args)),
        replace=replace,
        _shapley_intrinsic_coordinator=NS(restore_compatible_staged=lambda _:held.pop()),
        _intrinsic_readiness_from_record=lambda row:{'status':'full'},
        _career_intrinsic_coordinator=NS(wait_for_terminal=career),
        _career_intrinsic_loader=NS(retryable_incomplete_contract=lambda _:False,
                                    intrinsic_artifact_key_fingerprint=lambda _:'storage'),
        _logger=NS(info=lambda *args:None),
    )
    reconcile = function('src/fsffl/product/persistent_webapp.py', '_reconcile_hosted_intrinsic', ns)
    assert reconcile(context) == {'status':'full'}
    assert completed == [(context, 'current', 'career', 'storage')]


def test_strict_charts_cannot_fall_back_before_the_new_state_has_a_publication(monkeypatch):
    import os
    monkeypatch.setenv('FSFFL_SHARED_Y23_CUTOVER','1')
    runtime = NS(user_id='owner', publication_generation_id=None, working_annual_forecast=None)
    calls=[]
    def legacy(ctx):
        calls.append(ctx)
        return False,None
    ns=dict(os=os, _qualified_y23_enabled=lambda user:user=='owner',
            _presentation_continuity=NS(resolve_annual_display=legacy,
                                        same_league_annual_source_context=lambda ctx:ctx))
    path='src/fsffl/product/persistent_webapp.py'
    function(path,'_strict_annual_unpublished',ns)
    read=function(path,'_published_annual_display',ns)
    assert read(runtime)==(True,None)
    assert calls==[runtime]
    calls.clear()
    contract=object()
    runtime.working_annual_forecast=NS(contract=contract)
    assert read(runtime)==(True,contract)
    assert calls==[]
    runtime.working_annual_forecast=None
    runtime.publication_generation_id='existing-preview'
    assert read(runtime)==(False,None)
    assert calls==[runtime]


@pytest.mark.parametrize("cutover,preview", [("0", False), ("0", True), ("1", False)])
def test_flags_only_admit_cutover_and_cannot_reset_published_annual_authority(
    monkeypatch, cutover, preview,
):
    import os
    from dataclasses import dataclass, replace
    from fsffl.product.runtime import PrivateBetaRuntimeStore, UserRuntimeContext

    @dataclass
    class Selection:
        contract: object
        approved_expanded_year_one: tuple = ()

    monkeypatch.setenv("FSFFL_SHARED_Y23_CUTOVER", cutover)
    league = NS(league_id="same")
    served = UserRuntimeContext(user_id="owner", league_state=NS(league=league, state_id="older"),
                                publication_generation_id="public")
    working = UserRuntimeContext(user_id="owner", league_state=NS(league=league, state_id="newer"))
    other = UserRuntimeContext(user_id="owner", league_state=NS(league=NS(league_id="other"), state_id="newer"))
    store = PrivateBetaRuntimeStore()
    store._contexts["owner"] = served
    store._working_contexts["owner"] = working
    canonical = object()
    selection = Selection(canonical)
    known = {}
    missing = [False]

    def load(ctx):
        if ctx is served:
            known["public"] = ("exact", "current", "career")
            return None if missing[0] else canonical

    def read(ctx):
        contract = load(ctx)
        return ctx.publication_generation_id in known, contract

    def prepare(_, ctx, incumbent, *, owns_state, prior_published_fingerprint):
        assert ctx is working and ctx.league_state.state_id != served.league_state.state_id
        assert owns_state(ctx) and incumbent is None
        assert prior_published_fingerprint == "exact"
        return selection

    def forbidden(*args, **kwargs):
        raise AssertionError("An active canonical forecast cannot invoke a legacy provider")

    ns = dict(os=os, replace=replace, _runtime_store=store, _qualified_y23_enabled=lambda _: preview,
              _persistence_store=None, _approved_expanded_year_one=lambda *_: (),
              prepare_admitted_annual_forecast=prepare, read_exact_owned_y23=forbidden,
              read_exact_saved_future=forbidden,
              _heavy_work_coordinator=NS(claim=lambda **_: nullcontext()),
              _presentation_continuity=NS(
                  enabled=True, same_league_annual_source_context=lambda ctx:ctx,
                  annual_publication_hint=lambda ctx:known.get(ctx.publication_generation_id),
                  load_annual_forecast_for_runtime=load, resolve_annual_display=read,
              ))
    path = "src/fsffl/product/persistent_webapp.py"
    authority = function(path, "_served_annual_authority", ns)
    function(path, "_strict_annual_unpublished", ns)
    display = function(path, "_published_annual_display", ns)
    trade = function(path, "_saved_trade_annual_forecast", ns)
    fence = function(path, "_compose_presentation_for_user", ns)
    stage = function(path, "_prepare_working_annual_forecast", ns)

    assert not known
    assert display(served) == (True, canonical)
    assert trade(served) is canonical
    missing[0] = True
    assert display(served) == (True, None)
    assert trade(served) is None
    known.clear()
    with store.read_context("owner", working):
        assert store.get("owner") is working
        assert store.published_context("owner") is served
        assert authority(other) is None
        assert display(working) == (True, None)
        # The final writer must reject unstaged new-State promotion even though
        # its thread's normal get() is intentionally pointed at the candidate.
        assert fence("owner", working) is None
    staged = stage(working)
    assert staged.working_annual_forecast.contract is canonical
    assert display(staged) == (True, canonical)
    assert trade(staged) is canonical
    assert store.get("owner") is served


def test_cutover_retry_uses_served_legacy_career_not_newer_unpublished_artifact(monkeypatch):
    from datetime import UTC, datetime
    from weakref import ref
    from fsffl.product import qualified_y23_coverage_later
    from fsffl.product import p0_live_candidate_runtime

    state = NS(state_id="same", league=NS(league_id="league", season=2026, rules=object()),
               as_of=datetime(2026, 12, 9, tzinfo=UTC))
    served = NS(user_id="owner", league_state=state, publication_generation_id="legacy",
                selected_team_id="team", working_annual_forecast=None)
    candidate = NS(user_id="owner", league_state=state, publication_generation_id=None,
                   selected_team_id="team", working_annual_forecast=object())
    accepted = NS(input_fingerprint="legacy-contract")
    manifest = {"qualified": "source"}
    monkeypatch.setattr(p0_live_candidate_runtime, "valid_live_source_manifest", lambda x: x is manifest)
    lookups = []
    mode = ["correct"]
    canonical_hint = [None]
    raw_owner = []

    class Transport(dict):
        pass

    def attach(**kwargs):
        assert kwargs["current_later"] is accepted
        assert raw_owner[-1]() is None, "decoded prior Career transport survives the next archive read"
        return accepted

    monkeypatch.setattr(qualified_y23_coverage_later, "attach_archived_later_components", attach)

    def exact(key):
        lookups.append(key.input_fingerprint)
        if mode[0] == "missing":
            return None
        payload = Transport({
            "_foundation4_dependency_fingerprint": ("legacy-dependency" if mode[0] == "correct"
                                                    else "new-unpublished-dependency"),
            "input_fingerprint": "legacy-contract",
            "_career_source_manifest": manifest,
        })
        raw_owner.append(ref(payload))
        return NS(key=key, reusable=True, payload=payload)

    def storage(ctx):
        return "legacy-slot" if ctx is served else "new-unpublished-slot"

    def latest(**kwargs):
        raise AssertionError("Retry must not use the newer unpublished Career artifact")

    def restored(ctx, *, require_complete, canonical_record, verified_dependency_fingerprint):
        assert ctx is served and require_complete
        assert canonical_record.key.input_fingerprint == "legacy-slot"
        assert verified_dependency_fingerprint == "legacy-dependency"
        return (accepted if canonical_record.payload["_foundation4_dependency_fingerprint"]
                == verified_dependency_fingerprint else None)

    ns = dict(__package__="fsffl.product",
              _runtime_store=NS(get=lambda _: candidate, published_context=lambda _: served),
              _presentation_continuity=NS(same_league_annual_source_context=lambda x:x,
                  load_annual_forecast_for_runtime=lambda _:None,
                  annual_publication_hint=lambda _:canonical_hint[0],
                  published_career_input_hint=lambda ctx:"legacy-dependency" if ctx is served else None),
              _career_intrinsic_loader=NS(intrinsic_artifact_key_fingerprint=storage,
                                          _restore_frozen_compatible=restored),
              release_unused_process_memory=lambda **_: None,
              career_reference_player_ids=lambda: frozenset(),
              _persistence_store=NS(get_reusable_artifact=exact, get_latest_reusable_artifact=latest))
    restore = function("src/fsffl/product/persistent_webapp.py", "_published_later_components_for_cutover", ns)
    assert restore(candidate) == (accepted, manifest)
    assert lookups == ["legacy-slot"]
    candidate.working_annual_forecast = NS(coverage_later_archive=object())
    assert restore(candidate) == (accepted, manifest)
    mode[0] = "mismatch"
    with pytest.raises(ValueError, match="do not match the published source"):
        restore(candidate)
    mode[0] = "missing"
    with pytest.raises(ValueError, match="do not match the published source"):
        restore(candidate)
    canonical_hint[0] = ("forecast", "current", "canonical-career")
    before = list(lookups)
    with pytest.raises(ValueError, match="No canonical earlier publication"):
        restore(candidate)
    assert lookups == before


@pytest.mark.parametrize("coverage", [True, False])
def test_exact_coverage_career_handoff_uses_fingerprint_not_object_identity(monkeypatch, coverage):
    from fsffl.product import career_presentation
    from fsffl.product import foundation4_career_forward_runtime as career

    monkeypatch.setattr(career_presentation, "career_reference_player_ids", lambda: frozenset({"anchor"}))
    current = NS(estimates=(NS(player_id="anchor"),))
    prior = object()
    rebased = NS(estimates=current.estimates)
    released = []
    persisted = []

    def rebase(**kwargs):
        assert kwargs["current"] is current and kwargs["later_authority"] is prior
        assert kwargs["required_player_ids"] == ({"anchor"} if coverage else set())
        return rebased

    def release(ctx, contract):
        # Restore can leave a different (or only weakly owned) Current object
        # in the coordinator. None explicitly selects its checked fingerprint.
        released.append((ctx, contract))
        return contract is None

    monkeypatch.setattr(career, "rebase_career_on_canonical_current", rebase)
    context = NS(user_id="owner", league_state=NS(league=NS(season=2026), players=[], team_states=[]),
                 working_annual_forecast=NS(coverage_later_archive=object() if coverage else None,
                                            contract=NS(forecast_model_version="canonical")))
    loader = NS(pin_build_context=lambda ctx: ctx, intrinsic_input_fingerprint=lambda ctx: "career",
                _lock=RLock(), _cached_user_id=None, _persistence_store=None,
                _restore_frozen_compatible=lambda *a, **k: None,
                _current_intrinsic_loader=lambda ctx: current,
                _published_later_components_loader=lambda ctx: (prior, "same-publication"),
                _current_intrinsic_release_callback=release,
                _persist=lambda ctx, **kw: persisted.append((ctx, kw)))
    if not coverage:
        with pytest.raises(RuntimeError, match="could not release"):
            career.CareerIntrinsicLoader.__call__(loader, context)
        assert released == [(context, current)]
        assert not persisted
    else:
        assert career.CareerIntrinsicLoader.__call__(loader, context) is rebased
        assert released == [(context, None)]
        assert persisted[0][1]["contract"] is rebased


def test_career_consumes_only_the_admitted_current_completion():
    from dataclasses import replace
    from fsffl.product.intrinsic_background import (
        IntrinsicBuildSuperseded, ShapleyIntrinsicBackgroundCoordinator,
    )
    from fsffl.product.runtime import PrivateBetaRuntimeStore, UserRuntimeContext

    class Contract:
        pass

    def forbidden(*args):
        pytest.fail("The admitted handoff must not reacquire Year 1 or resolve a different input")

    state = NS(league=NS(league_id="league"), state_id="state")
    ctx = UserRuntimeContext(
        user_id="user", league_state=state, selected_team_id="team",
        working_annual_forecast=object(), forecast_evidence=object(),
    )
    store = PrivateBetaRuntimeStore()
    store._working_contexts["user"] = ctx
    current = ShapleyIntrinsicBackgroundCoordinator(
        forbidden, intrinsic_input_fingerprint_resolver=forbidden, forecast_coordinate_resolver=lambda _: "forecast",
    )
    contract = Contract()
    assert current.register_restored_publication(replace(ctx, publication_generation_id="g"), "input", contract)
    consume = function("src/fsffl/product/persistent_webapp.py", "_current_for_career", dict(
        _runtime_store=store, _shapley_intrinsic_coordinator=current,
        _shapley_intrinsic_loader=forbidden, IntrinsicBuildSuperseded=IntrinsicBuildSuperseded,
    ))
    admitted = replace(ctx, working_current_input="input")
    assert consume(admitted) is contract
    for other in (
        replace(admitted, working_current_input="another"),
        replace(admitted, selected_team_id="other"),
        replace(admitted, user_id="other"),
        replace(admitted, forecast_evidence=object()),
        replace(admitted, working_annual_forecast=object()),
        replace(admitted, league_state=NS(league=state.league, state_id="replacement")),
    ):
        with pytest.raises(IntrinsicBuildSuperseded):
            consume(other)
    assert not current.release_admitted_current(admitted, Contract())
    assert not current.release_admitted_current(admitted, None)
    assert not current.release_admitted_current(replace(admitted, working_current_input="other"), contract)
    assert current.release_admitted_current(admitted, contract)
    assert current.published_record_for_input(admitted, "input").contract is contract
    del contract
    with pytest.raises(IntrinsicBuildSuperseded):
        consume(admitted)
