from pathlib import Path


SOURCE = Path("src/fsffl/product/static/my_team_dashboard.js").read_text(encoding="utf-8")
SHELL = Path("src/fsffl/product/static/product_shell.js").read_text(encoding="utf-8")
NORTH_STAR = SOURCE.split("/* Franchise North Star 2026-09-24.", 1)[1]



def test_franchise_north_star_consumes_only_existing_governed_read_paths() -> None:
    for endpoint in (
        "api('/api/my-team')",
        "api('/api/league/team-views')",
        "api('/api/league/value-lenses')",
    ):
        assert endpoint in NORTH_STAR
    assert "api('/api/home')" not in NORTH_STAR
    for evidence in (
        "calculated_competitive_state",
        "current_position_depth",
        "competitive_outcome",
        "roster_resilience",
        "projected_starter",
        "draft_picks",
        "Broad Market",
        "3-Year Intrinsic",
    ):
        assert evidence in NORTH_STAR
    assert "view?.position_strengths" not in NORTH_STAR
    for forbidden in (
        "/api/opportunities/workspace",
        "/api/opportunities/trade",
        "/api/trade-center",
        "/api/what-if",
        "/api/intelligence/refresh-forecasts",
        "acceptance_probability",
    ):
        assert forbidden not in NORTH_STAR

def test_franchise_has_exactly_three_primary_tabs_and_no_strategy_or_history() -> None:
    nav = NORTH_STAR.split('<nav class="franchise-ns-tabs"', 1)[1].split("</nav>", 1)[0]
    assert nav.count("myTeamTabButton(") == 3
    assert "myTeamTabButton('overview','Overview'" in nav
    assert "myTeamTabButton('roster','Roster'" in nav
    assert "myTeamTabButton('assets','Assets & Picks'" in nav
    assert "History" not in nav
    assert "Strategy" not in nav
    assert "Diagnosis" not in nav



def test_franchise_overview_matches_approved_scan_first_structure() -> None:
    overview = NORTH_STAR.split("function franchiseNSOverview(){", 1)[1].split(
        "function franchiseNSRoster(){", 1
    )[0]
    for label in (
        "Season Outlook · ",
        "Expected wins",
        "Playoffs",
        "Championship",
        "What Matters Right Now",
        "Current Position & Depth",
        "Rank",
        "Index",
        "Also worth knowing",
        "Largest single-player exposure",
        "Roster",
        "Assets & Picks",
    ):
        assert label in overview
    assert "current_position_depth" in NORTH_STAR
    assert "view?.position_strengths" not in NORTH_STAR
    assert "Key Takeaways" not in overview
    assert "championship window" not in overview.lower()
    assert "dynasty score" not in overview.lower()


def test_franchise_same_state_simulation_is_reused_not_recomputed() -> None:
    assert "view?.utility?.competitive_outcome" in NORTH_STAR
    assert "myTeamLeagueOutcomeRank('expected_wins')" in NORTH_STAR
    assert "outcome?.expected_wins" in NORTH_STAR
    assert "outcome?.playoff_probability" in NORTH_STAR
    assert "outcome?.championship_probability" in NORTH_STAR
    assert "api('/api/home')" not in NORTH_STAR
    assert "new Simulation" not in NORTH_STAR
    assert "simulation_loader" not in NORTH_STAR


def test_franchise_position_rings_drill_to_canonical_current_position_depth() -> None:
    assert "currentPositionDepth" in NORTH_STAR
    assert "current.slot_order" in NORTH_STAR
    assert "row.team_id===teamId&&row.slot===slot" in NORTH_STAR
    assert "data-franchise-current-slot" in NORTH_STAR
    assert "route:'league_comparison'" in NORTH_STAR
    assert "section:'positions'" in NORTH_STAR
    assert "source:'franchise-overview-current'" in NORTH_STAR
    assert "view?.position_strengths" not in NORTH_STAR

def test_franchise_roster_is_compact_filtered_and_uses_one_forecast_basis() -> None:
    roster = NORTH_STAR.split("function franchiseNSRoster(){", 1)[1].split(
        "function franchiseNSAssets(){", 1
    )[0]
    assert "franchiseRosterFilter:'starters'" in NORTH_STAR
    assert "Starters" in roster
    assert "Bench" in roster
    assert "All Players" in roster
    assert "franchise-ns-player-list" in roster
    assert "franchise-table-wrap" not in roster
    assert "FSFFL_FRANCHISE_GAME_BASIS=17" in NORTH_STAR
    assert "return season==null?null:season/FSFFL_FRANCHISE_GAME_BASIS" in NORTH_STAR
    assert "Proj · 17g" in NORTH_STAR
    assert "Broad Market" in NORTH_STAR
    assert "3-Year Intrinsic" in NORTH_STAR
    assert "data-player-intelligence-id" in NORTH_STAR
    assert "roster.filter(franchiseNSProjectedStarter)" in roster
    assert "!franchiseNSProjectedStarter(player)" in roster


def test_franchise_assets_keep_market_intrinsic_and_pick_authority_separate() -> None:
    assets = NORTH_STAR.split("function franchiseNSAssets(){", 1)[1].split(
        "function renderFranchiseNorthStar(){", 1
    )[0]
    assert "Broad Market" in assets
    assert "3-Year Intrinsic" in assets
    assert "Flexible assets" in assets
    assert "describes optionality; it is not a trade recommendation" in assets
    assert "Player lens selection never changes universal pick evidence." in assets
    assert "Picks" in assets
    assert "Value" in assets
    assert "blended" not in assets.lower()
    assert "Sell Candidates" not in assets
    assert "Movable Assets" not in assets


def test_franchise_degraded_forecast_is_compact_and_default_methods_clutter_is_removed() -> None:
    renderer = NORTH_STAR.split("function renderFranchiseNorthStar(){", 1)[1].split(
        "async function loadFranchiseNorthStarValueLenses", 1
    )[0]
    assert "franchise-ns-forecast-strip" in renderer
    assert "Prior-based remaining estimate" in renderer
    assert "Completed actuals are combined with the approved remaining prior." in renderer
    assert "fallback?" in renderer
    assert "Current governed Forecast" not in renderer
    assert "Methods & evidence" not in NORTH_STAR
    assert '<details class="franchise-ns-evidence">' not in NORTH_STAR



def test_franchise_missing_evidence_fails_visibly_without_substitute_metrics() -> None:
    for text in (
        "Current Position & Depth evidence is unavailable.",
        "Current position pressure is unavailable",
        "No substitute position ranking is invented.",
        "Roster-resilience evidence unavailable",
        "No pick Value evidence",
        "Selected-lens player Value evidence is unavailable.",
    ):
        assert text in NORTH_STAR
    intrinsic_display = NORTH_STAR.split("function franchiseNSIntrinsicDisplay(player){", 1)[1].split("\nfunction ", 1)[0]
    assert "<strong>Unavailable</strong>" in intrinsic_display
    assert "th pct · index unavailable" in intrinsic_display


def test_franchise_north_star_is_the_only_primary_franchise_renderer() -> None:
    assert "window.renderFsfflMyTeam=loadFranchiseNorthStar;" in NORTH_STAR
    assert NORTH_STAR.rfind("window.renderFsfflMyTeam=") == NORTH_STAR.rfind(
        "window.renderFsfflMyTeam=loadFranchiseNorthStar;"
    )
    assert "lazyProductScript('renderFsfflMyTeam','/static/my_team_dashboard.js'" in SHELL
    assert "franchiseNorthStarStaticVersion)" in SHELL

def test_franchise_mobile_layout_avoids_table_first_and_page_horizontal_scroll() -> None:
    assert "@media(max-width:760px)" in NORTH_STAR
    assert "@media(max-width:420px)" in NORTH_STAR
    assert "min-height:44px" in NORTH_STAR
    assert "touch-action:manipulation" in NORTH_STAR
    assert "overflow-x:auto" not in NORTH_STAR
    assert "grid-template-areas" in NORTH_STAR


def test_franchise_intrinsic_unavailable_is_explicit_not_a_dash() -> None:
    assert "franchiseNSIntrinsicReason" in NORTH_STAR
    assert "Governed 3-Year Intrinsic is unavailable for the current league state." in NORTH_STAR
    assert "fsffl_intrinsic?.reason" in NORTH_STAR


def test_franchise_roster_and_flexible_assets_share_canonical_starter_classification() -> None:
    helper = NORTH_STAR.split("function franchiseNSProjectedStarter(player){", 1)[1].split(
        "function franchiseNSPlayerRole(player){", 1
    )[0]
    assert "player?.projected_starter===true" in helper

    role = NORTH_STAR.split("function franchiseNSPlayerRole(player){", 1)[1].split(
        "function franchiseNSPlayerRow(player){", 1
    )[0]
    assert "franchiseNSProjectedStarter(player)" in role
    assert "return'Bench'" in role
    assert "roster_slot==='TAXI'" in role
    assert "roster_slot==='IR'" in role

    ranked = NORTH_STAR.split("function franchiseNSRankedAssets", 1)[1].split(
        "function franchiseNSAssetValue", 1
    )[0]
    assert "!franchiseNSProjectedStarter(player)" in ranked


def test_franchise_mobile_player_names_wrap_without_ellipsis_and_cards_are_only_modestly_tighter() -> None:
    assert ".franchise-ns-player-id strong{white-space:normal" in NORTH_STAR
    assert "text-overflow:clip" in NORTH_STAR
    assert "overflow-wrap:anywhere" in NORTH_STAR
    assert ".franchise-ns-player-row{width:100%;min-height:58px" in NORTH_STAR
    assert "padding:7px 9px" in NORTH_STAR
    player_style = NORTH_STAR.split(".franchise-ns-player-id strong{", 1)[1].split("}", 1)[0]
    assert "text-overflow:ellipsis" not in player_style
    assert "white-space:nowrap" not in player_style


def test_franchise_pick_labels_preserve_original_team_attribution_and_fail_closed_value() -> None:
    assert "pick.original_team_id" in SOURCE
    assert "myTeamTeamName(pick.original_team_id)" in SOURCE
    assert "Value unavailable" in NORTH_STAR
    assert "No pick Value evidence" in NORTH_STAR


def test_franchise_parallel_reads_require_matching_target_served_state_and_generation() -> None:
    helper = NORTH_STAR.split("function franchiseNSResponseStateId(view,league){", 1)[1].split(
        "function franchiseNSOutcome(){", 1
    )[0]
    loader = NORTH_STAR.split("async function franchiseNSLoadAlignedPair(expectedStateId){", 1)[1].split(
        "function franchiseNSOutcome(){", 1
    )[0]

    assert "view?.context?.league_state_id" in helper
    assert "league?.league_state_id" in helper
    assert "target_league_state_id" in helper
    assert "served_league_state_id" in helper
    assert "view?.publication_generation_id" in helper
    assert "league?.publication_generation_id" in helper
    assert "identity.viewTargetStateId===expectedStateId" in helper
    assert "identity.leagueTargetStateId===expectedStateId" in helper
    assert "identity.viewServedStateId===identity.leagueServedStateId" in helper
    assert "Boolean(identity.viewGenerationId)" in helper
    assert "identity.viewGenerationId===identity.leagueGenerationId" in helper
    assert "identity.viewStateId===expectedStateId" not in helper
    assert "identity.leagueStateId===expectedStateId" not in helper
    assert "for(let attempt=0;attempt<4;attempt+=1)" in loader
    assert "Promise.allSettled" in loader
    assert "api('/api/my-team')" in loader
    assert "api('/api/league/team-views')" in loader
    assert "Franchise publication changed while loading; keeping last-good view." in loader
    assert "franchisePublicationGenerationId" in NORTH_STAR


def test_franchise_league_read_failure_preserves_managed_team_tabs() -> None:
    helper = NORTH_STAR.split("function franchiseNSManagedViewTargetsState(view,expectedStateId){", 1)[1].split(
        "function franchiseNSResponsesAligned", 1
    )[0]
    loader = NORTH_STAR.split("async function franchiseNSLoadAlignedPair(expectedStateId){", 1)[1].split(
        "function franchiseNSOutcome(){", 1
    )[0]
    consumer = NORTH_STAR.split("async function loadFranchiseNorthStar(){", 1)[1].split(
        "window.renderFsfflMyTeam=loadFranchiseNorthStar", 1
    )[0]

    assert "identity.viewTargetStateId===expectedStateId" in helper
    assert "Boolean(identity.viewServedStateId)" in helper
    assert "Boolean(identity.viewGenerationId)" in helper
    assert "settled[0].status!=='fulfilled'" in loader
    assert "settled[1].status!=='fulfilled'" in loader
    assert "return[view,null]" in loader
    assert "results[1]?.team_views||[]" in consumer
    assert "results[1]?.current_position_depth||null" in consumer
    assert "results[1]?.source_level||'unavailable'" in consumer


def test_franchise_overview_inspect_next_controls_are_bound() -> None:
    renderer = NORTH_STAR.split("function renderFranchiseNorthStar(){", 1)[1].split(
        "async function loadFranchiseNorthStarValueLenses", 1
    )[0]

    assert 'data-franchise-route="what_if"' in NORTH_STAR
    assert 'data-franchise-tab-open="roster"' in NORTH_STAR
    assert 'data-franchise-tab-open="assets"' in NORTH_STAR
    assert "panel.querySelectorAll('[data-franchise-tab-open]')" in renderer
    assert "fsfflMyTeamState.franchiseTab=tab" in renderer
    assert "panel.querySelectorAll('[data-franchise-route]')" in renderer
    assert "source:'franchise-overview'" in renderer
    assert "window.fsfflNavigateTo(intent)" in renderer
    assert "setRoute(route)" in renderer


def test_franchise_state_only_mode_shows_complete_roster_instead_of_empty_starters() -> None:
    renderer = NORTH_STAR.split("function renderFranchiseNorthStar(){", 1)[1].split(
        "async function loadFranchiseNorthStarValueLenses", 1
    )[0]
    loader = NORTH_STAR.split("async function loadFranchiseNorthStar()", 1)[1].split(
        "window.renderFsfflMyTeam=loadFranchiseNorthStar", 1
    )[0]

    assert "const stateOnly=!franchiseNSCurrentContract()?.players?.length" in renderer
    assert "Roster State current · " in renderer
    assert "canonical roster remains usable" in renderer
    assert "if(!results[1]?.current_position_depth?.players?.length)" in loader
    assert "fsfflMyTeamState.franchiseTab='roster'" in loader
    assert "fsfflMyTeamState.franchiseRosterFilter='all'" in loader
    assert "no governed starter classification" in loader



def test_franchise_starters_never_hide_nonempty_canonical_roster_during_rebuild() -> None:
    roster = NORTH_STAR.split("function franchiseNSRoster(){", 1)[1].split(
        "function franchiseNSAssets(){", 1
    )[0]
    assert "hasStarterAssignments=roster.some(franchiseNSProjectedStarter)" in roster
    assert "lineupRebuilding=filter==='starters'&&!hasStarterAssignments&&roster.length>0" in roster
    assert "hasStarterAssignments?roster.filter(franchiseNSProjectedStarter):roster" in roster
    assert "Starter assignments are rebuilding. Showing canonical roster membership" in roster


def test_franchise_labels_last_good_derived_intelligence_as_stale() -> None:
    renderer = NORTH_STAR.split("function renderFranchiseNorthStar(){", 1)[1].split(
        "async function loadFranchiseNorthStarValueLenses", 1
    )[0]
    assert "view.intelligence_freshness?.stale" in renderer
    assert "State current · last-good intelligence shown" in renderer
    assert "Derived fields as of " in renderer
    assert "while replacement intelligence rebuilds" not in renderer
    assert "Restoring your franchise…" not in NORTH_STAR
