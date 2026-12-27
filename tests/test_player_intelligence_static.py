from pathlib import Path
import re
import shutil
import subprocess

import pytest


STATIC = Path(__file__).resolve().parents[1] / "src" / "fsffl" / "product" / "static"


def _text(name: str) -> str:
    return (STATIC / name).read_text(encoding="utf-8")


def test_player_intelligence_exposes_required_information_architecture() -> None:
    source = _text("player_intelligence.js")
    for label in (
        "Overview",
        "Career & Forecast",
        "Stats",
        "Methods / Evidence",
        "Broad Market",
        "3-Year Intrinsic",
        "Career Intrinsic",
        "Projected current season + historical actuals",
        "Forecast details",
    ):
        assert label in source
    assert "/api/player-intelligence/" in source
    assert "/history" in source


def test_player_trajectory_matches_expected_median_iqr_mockup_semantics() -> None:
    source = _text("player_intelligence.js")
    css = _text("player_intelligence.css")
    assert "Actual → Forecast" in source
    assert "pi-boundary" in source
    assert "FORECAST" in source
    assert "Expected" in source
    assert "Median (P50)" in source
    assert "IQR (P25–P75)" in source
    assert "P10–P90" in source
    assert "pi-expected-line" in source
    assert "pi-median-line" in source
    assert "pi-iqr-band" in source
    assert ".pi-actual-line" in css
    assert ".pi-expected-line" in css
    assert ".pi-median-line" in css
    assert ".pi-iqr-band" in css
    assert ".pi-outer-band" in css
    assert "pi-bar-wrap" not in source


def test_forecast_ppg_fails_closed_without_expected_games() -> None:
    source = _text("player_intelligence.js")
    assert "PPG unavailable" in source
    assert "ppg_basis" in source
    assert "17-game display rate" not in source


def test_player_intelligence_preserves_value_and_forecast_authority_boundaries() -> None:
    source = _text("player_intelligence.js")
    assert "Raw Market and raw Shapley quantities are never subtracted" in source
    assert "Future Y2/Y3 points come directly from Forecast authority" in source
    assert "they are not inferred from Intrinsic" in source
    assert "Comparison uses percentile ranks" in source
    assert "League Market Value remains unavailable by design" in source


def test_player_intelligence_mobile_sheet_is_scrollable_and_tabs_accessible() -> None:
    css = _text("player_intelligence.css")
    source = _text("player_intelligence.js")
    assert "@media(max-width:620px)" in css
    assert "height:100dvh" in css
    assert "env(safe-area-inset-top)" in css
    assert "env(safe-area-inset-bottom)" in css
    assert ".pi-sheet" in css and "overflow-x:hidden" in css
    assert ".pi-tabs" in css and "overflow-x:auto" in css
    assert "position:sticky" in css
    assert "MAX_POLLS=80" in source
    assert "Escape" in source


def test_player_intelligence_browser_script_parses() -> None:
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    result = subprocess.run(
        [node, "--check", str(STATIC / "player_intelligence.js")],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr


def test_player_intelligence_is_reachable_from_core_player_surfaces() -> None:
    surfaces = {
        "my_team_dashboard.js": "data-player-intelligence-id",
        "explorer.js": "data-player-intelligence-id",
        "trade_center.js": "data-player-intelligence-id",
        "intrinsic_market_discovery.js": "data-player-intelligence-id",
        "intrinsic_value_experience.js": "data-player-intelligence-id",
        "player_stat_lines.js": "data-player-intelligence-id",
    }
    for filename, marker in surfaces.items():
        assert marker in _text(filename), filename


def test_live_corrective_preserves_selected_tab_during_intrinsic_polling() -> None:
    source = _text("player_intelligence.js")
    assert "let activeId=null,activeTab='overview'" in source
    assert "activeTab=button.dataset.piTab||'overview'" in source
    assert "tabClass('career')" in source
    assert "tabClass('stats')" in source
    assert "tabClass('methods')" in source


def test_live_corrective_starts_history_independently_of_intrinsic() -> None:
    source = _text("player_intelligence.js")
    assert "void loadOverview(g,id);void loadHistory(g,id)" in source
    overview_loader = source.split("async function loadOverview(g,id){", 1)[1].split(
        "async function loadHistory(g,id){", 1
    )[0]
    assert "loadHistory(g,id)" not in overview_loader


def test_live_corrective_rejects_invalid_player_ids_before_fetch() -> None:
    source = _text("player_intelligence.js")
    assert "normalizedPlayerId" in source
    assert "['null','undefined','none']" in source
    assert "const id=normalizedPlayerId(trigger.dataset.playerIntelligenceId);if(!id)return" in source
    assert "encodeURIComponent(id)" in source
    assert "encodeURIComponent(activeId)" not in source


def test_live_corrective_cleans_ppg_unavailable_reason_without_inventing_games() -> None:
    source = _text("player_intelligence.js")
    assert "replace(/^unavailable:\\s*/i,'')" in source
    assert "PPG unavailable unavailable" not in source
    assert "17-game display rate" not in source


def test_live_corrective_busts_mobile_player_intelligence_cache() -> None:
    index = _text("index.html")
    assert "player_intelligence.js?pi=20260927-atlas-overlay1&v=20261004-safari-restore380" in index
    assert "player_intelligence.css?pi=20260927-atlas-overlay1&v=20261004-safari-restore380" in index
    assert "product_shell.js?v=20261004-safari-restore380" in index


def test_full_career_mobile_history_is_compact_and_stateful() -> None:
    source = _text("player_intelligence.js")
    css = _text("player_intelligence.css")
    assert "sheetScrollTop" in source
    assert "restoreViewState" in source
    assert "historyView" in source
    assert "pi-history-segments" in source
    assert "pi-history-table" in source
    assert "fantasy_points" in source
    assert "fantasy_ppg" in source
    assert "Historical fantasy scoring uses current league rules" in source
    assert ".pi-history-table-wrap" in css
    assert "summary span:nth-child(n+3){display:none}" not in css


def test_full_career_mobile_trajectory_scrolls_with_stable_season_spacing() -> None:
    source = _text("player_intelligence.js")
    css = _text("player_intelligence.css")
    assert 'data-pi-trajectory="full"' in source
    assert 'style="min-width:' in source
    assert "positionCareerTrajectory" in source
    assert "careerScrollLeft" in source
    assert "scroller.scrollLeft=max" in source
    assert ".pi-career-hero .pi-trajectory-scroll" in css
    assert "overflow-x:auto" in css
    assert "overscroll-behavior-x:contain" in css


def test_historical_standard_stat_labels_cover_qb_rb_wr_te_box_score_fields() -> None:
    source = _text("player_intelligence.js")
    for token in (
        "pass_att:'Pass att'",
        "pass_cmp:'Completions'",
        "pass_yd:'Pass yds'",
        "pass_td:'Pass TD'",
        "pass_int:'INT'",
        "rush_att:'Rush att'",
        "rush_yd:'Rush yds'",
        "rush_td:'Rush TD'",
        "rec_tgt:'Targets'",
        "rec:'Receptions'",
        "rec_yd:'Rec yds'",
        "rec_td:'Rec TD'",
        "fum:'Fumbles'",
        "fum_lost:'Fumbles lost'",
    ):
        assert token in source



def test_intrinsic_never_falls_through_to_a_silent_dash() -> None:
    source = _text("player_intelligence.js")
    franchise = _text("my_team_dashboard.js")
    assert "function intrinsicReason(v)" in source
    assert "return'Unavailable'" in source
    assert "intrinsic_error" in source
    assert "intrinsic_status_reason" in source
    assert "franchise-intrinsic-unavailable" in franchise
    assert "Governed 3-Year Intrinsic is unavailable for the current league state." in franchise


def test_forecast_detail_keeps_expected_as_centerline_and_does_not_relabel_it_p50() -> None:
    source = _text("player_intelligence.js")
    assert "Expected · governed economic centerline" in source
    assert "<small>Median (P50)</small>" in source
    assert "<small>IQR (P25–P75)</small>" in source
    assert "<small>P10–P90</small>" in source



def test_north_star_visual_rebuild_matches_approved_information_hierarchy() -> None:
    source = _text("player_intelligence.js")
    css = _text("player_intelligence.css")
    for token in (
        "pi-summary-grid",
        "pi-value-gauge",
        "pi-compare-card",
        "pi-trajectory-frame",
        "pi-drill-button",
        "Current season + Y2 / Y3",
        "Projected current season + historical actuals",
    ):
        assert token in source or token in css
    assert "Actual → Forecast" in source
    assert "Expected" in source
    assert "Median (P50)" in source
    assert "IQR (P25–P75)" in source
    assert "P10–P90" in source
    assert "background:radial-gradient" in css
    assert ".pi-tabs button.active:after" in css


def test_north_star_history_is_compact_segmented_table_not_tall_default_cards() -> None:
    source = _text("player_intelligence.js")
    css = _text("player_intelligence.css")
    for label in ("Passing", "Rushing", "Receiving", "Fantasy"):
        assert label in source
    assert "pi-history-segments" in source
    assert "pi-history-table" in source
    assert "Historical fantasy scoring uses current league rules" in source
    assert ".pi-history-table-wrap" in css
    assert ".pi-history-segments button.active" in css


def test_north_star_overview_keeps_decision_relevant_content_in_first_screenful() -> None:
    source = _text("player_intelligence.js")
    assert "Season Projection" in source
    assert "Broad Market" in source
    assert "3-Year Intrinsic" in source
    assert "Career Intrinsic" in source
    assert "valueComparison()" in source
    assert "Open detail" in source
    assert "Career trajectory" in source


def test_north_star_value_comparison_only_presents_descriptive_governed_lenses() -> None:
    source = _text("player_intelligence.js")
    assert "Comparison uses percentile ranks" in source
    assert "separate governed lenses" in source
    assert "their difference is not trade value" in source
    assert "Value comparison unavailable" in source


def test_experience_uses_three_tabs_and_legacy_keeps_methods() -> None:
    source = _text("player_intelligence.js")
    nav = source.split('<nav class="pi-tabs"', 1)[1].split("</nav>", 1)[0]
    assert 'data-pi-tab="overview"' in nav
    assert 'data-pi-tab="career"' in nav
    assert 'data-pi-tab="stats"' in nav
    assert 'data-pi-tab="methods"' in nav
    assert 'data-pi-tab="value"' not in nav
    assert ">Overview<" in nav
    assert "'Forecast':'Career & Forecast'" in nav
    assert ">Stats<" in nav
    assert 'studio?closeControl:' in nav
    assert ">Methods / Evidence<" in nav
    assert "Forecast sources and scoring" in source
    assert "How is this calculated?" in source


def test_overview_keeps_season_progress_and_links_to_full_forecast() -> None:
    source = _text("player_intelligence.js")
    overview = source.split('data-pi-panel="overview"', 1)[1].split(
        'data-pi-panel="career"', 1
    )[0]
    assert "overviewCards()" in overview
    assert "valueComparison()" in overview
    assert "Why this value?" in overview
    preview = source.split("const preview=studio?", 1)[1].split("</section>`", 1)[0]
    assert "Explore the career forecast" in preview
    assert "seasonProgressChart(c,true)" in source
    assert "chart(true)" in preview
    assert "Open detail" in preview
    assert "valuationBoard(v)" in overview
    assert overview.index("seasonLead()") < overview.index("valuationBoard(v)") < overview.index("preview")
    assert "studio?preview:" in overview
    assert "data-pi-compare" in overview
    assert "pi-plays" in overview


def test_career_forecast_is_trajectory_only_and_connects_actual_to_y1() -> None:
    source = _text("player_intelligence.js")
    assert "const bridge=forecast.length&&actual.length?[actual[actual.length-1],...forecast]:forecast" in source
    assert "trace(bridge,'expected','pi-expected-line')" in source
    career = source.split('data-pi-panel="career"', 1)[1].split(
        'data-pi-panel="stats"', 1
    )[0]
    assert "chart(false)" in career
    assert "forecastTable()" in career
    assert "statsTable()" not in career
    assert "Historical stats" not in career


def test_weekly_actuals_are_separate_from_the_published_projection() -> None:
    source = _text("player_intelligence.js")
    stats = source.split('data-pi-panel="stats"', 1)[1].split(
        'data-pi-panel="methods"', 1
    )[0]
    assert stats.index("weeklyScoring()") < stats.index("statsTable()")
    assert "previous=totals.get(i)" in source
    assert "finite(total)&&finite(previous)" in source
    assert "esc(row.label||'Season outlook')" in source
    assert "current_projected_stats" in source
    assert "Unsupported projected fields remain unavailable" in source
    assert "no football stats are inferred from fantasy points" in source
    assert "Historical rows are actuals" in source
    assert "pi-projected-badge" in source


def test_stats_tab_position_sections_keep_supported_real_fields_only() -> None:
    source = _text("player_intelligence.js")
    for token in (
        "pass_att','Pass att",
        "pass_cmp','Comp",
        "pass_yd','Pass yds",
        "rush_att','Rush att",
        "rush_yd','Rush yds",
        "rec_tgt','Targets",
        "rec','Rec",
        "rec_yd','Rec yds",
        "fantasy_points','FPTS",
        "fantasy_ppg','PPG",
    ):
        assert token in source
    assert "positionViews()" in source


def test_methods_evidence_owns_deep_projected_stat_provenance() -> None:
    source = _text("player_intelligence.js")
    methods = source.split("const evidence=`", 1)[1].split("`;", 1)[0]
    assert 'class="pi-forecast-sources"' in source
    assert 'Forecast sources and scoring</summary>${evidence}' in source
    assert "Projected stat evidence" in methods
    assert "model_versions" in methods
    assert "source_ids" in methods
    assert "evidence_basis" in methods
    assert "Raw Shapley audit" in methods



def test_atlas_player_intelligence_overlay_is_above_position_drawer() -> None:
    app_css = _text("app.css")
    atlas_css = _text("league_atlas.css")
    pi_css = _text("player_intelligence.css")
    atlas_js = _text("league_comparison.js")
    pi_js = _text("player_intelligence.js")

    atlas_match = re.search(r"--fsffl-overlay-atlas-drawer:(\d+)", app_css)
    pi_match = re.search(r"--fsffl-overlay-player-intelligence:(\d+)", app_css)
    assert atlas_match is not None
    assert pi_match is not None
    assert int(pi_match.group(1)) > int(atlas_match.group(1))

    assert "z-index:var(--fsffl-overlay-atlas-drawer,1003)" in atlas_css
    assert "z-index:var(--fsffl-overlay-player-intelligence,1010)" in pi_css
    assert "class=\"atlas-drawer\"" in atlas_js
    assert 'data-player-intelligence-id="' in atlas_js
    assert "document.addEventListener('click'" in pi_js
    assert "event.stopPropagation();open(id,ctx,trigger)" in pi_js
    assert "if(root.hidden)opener=returnTo" in pi_js
    assert "opener.focus({preventScroll:true})" in pi_js


def test_player_history_background_work_cooperatively_yields_and_polls_less_often() -> None:
    service = (STATIC.parent / "player_intelligence.py").read_text(encoding="utf-8")
    routes = (STATIC.parent / "player_intelligence_routes.py").read_text(encoding="utf-8")

    assert "sleep(0.002)" in service
    assert "sleep(0.01)" in service
    assert '"retry_after_ms": 2500' in routes


def test_annual_coverage_only_explains_matched_current_forecasts():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node unavailable")
    script = r"""
    const assert=require('node:assert/strict'),fs=require('node:fs');
    const window={fsfflStudioEnabled:true,addEventListener(){}},document={addEventListener(){}};
    eval(fs.readFileSync('player_intelligence.js','utf8').replace(
      'window.fsfflPlayerIntelligence={',
      'window.check=(data,panel)=>{overview=data;return annualCoverage(panel)};window.fsfflPlayerIntelligence={'));
    const data={forecast:{future_freshness:{status:'current'},rows:[],future_source:{
      status:'unavailable',missing_seasons:[2027,2028],completed_week:12}},value:{}};
    assert.match(window.check(data,true),/No projection for 2027 or 2028.*NFL Week 12/);
    data.forecast.future_freshness.status='stale_last_good';
    assert.equal(window.check(data,true),'');
    data.forecast.future_freshness.status='current';
    data.forecast.future_source={status:'unavailable'};
    assert.equal(window.check(data,true),'');
    data.forecast.future_source={status:'qualified'};
    data.forecast.rows=[{year_index:2,fantasy_points:0},{year_index:3,fantasy_points:10}];
    assert.match(window.check(data,true),/Both future seasons have projections/);
    assert.equal(window.check(data,false),'');
    data.value.intrinsic_status='running';
    assert.equal(window.check(data,true),'');
    data.value={intrinsic_value_index:0};
    assert.equal(window.check(data,true),'');
    data.value={};window.fsfflStudioEnabled=false;
    assert.equal(window.check(data,true),'');
    """
    subprocess.run([node, "-e", script], cwd=STATIC, check=True)
