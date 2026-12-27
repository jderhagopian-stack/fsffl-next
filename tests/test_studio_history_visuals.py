"""Keep old editions readable and prevent comparisons across incompatible rules."""
import json
from pathlib import Path
import shutil
import subprocess

import pytest


def render(edition, dimension, year):
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is required to exercise the browser reader")
    script = """
        global.window = {};
        require('./src/fsffl/product/static/studio_history.js');
        const [edition,dimension,championYear]=JSON.parse(process.argv[1]);
        let plotted;const charts=[];
        const html=window.fsfflStudioHistory.render('fingerprint',{edition},{
          esc:String,num:String,table:()=>'',bars:(rows,unit)=>{plotted=rows;charts.push({rows,unit});return '';},dimension,championYear
        });
        console.log(JSON.stringify({html,plotted,charts}));
    """
    result = subprocess.run([node, "-e", script, json.dumps([edition, dimension, year])],
                            check=True, capture_output=True, text=True)
    return json.loads(result.stdout)


def test_champion_cohort_respects_point_basis_and_missing_legacy_fields():
    edition = dict(season=2025, leagueName="League", winningPoints=110,
                   leagueChampions=[
                       dict(year=2021, name="Red", allPlay=0.8, finalScore=120),
                       dict(year=2022, name="Blue", allPlay=0.7, finalScore=115),
                       dict(year=2025, name="Green", allPlay=0.9),
                   ], scoringRanks=[dict(year=year, basis=basis) for year, basis in
                                    [(2021, "prior-rules"), (2022, "current"), (2025, "current")]])
    assert render(edition, "final", 2025)["plotted"] == [["2022 · Blue", 115], ["2025 · Green", 110]]
    assert len(render(edition, "allPlay", 2025)["plotted"]) == 3
    assert render(edition, "ppg", 2025)["plotted"] == []
    del edition["scoringRanks"]
    assert render(edition, "final", 2021)["plotted"] == [["2021 · Red", 120]]


def test_branching_graph_uses_only_the_canonical_rights_return_package():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is required to exercise the browser reader")
    script = """
      global.window = {};
      require('./src/fsffl/product/static/studio_history.js');
      const side = {franchise:'North', incoming:['2027 first'], outgoing:['A receiver'],
        rights:[{right:'r1',label:'Own first'}, {right:'r2',label:'Other first'}],
        firsts:[{right:'r1', package:{id:'linked', players:['Back A','End B']}}]};
      const payload={season:2025,trades:[{id:'start',completed:'2025-10-01',sides:[side]}]};
      const draw=asset=>window.fsfflStudioHistory.render('genealogy',payload,{
        esc:String,num:String,focus:{asset},assetType:'picks'});
      const assert=require('node:assert/strict');
      const unavailable=window.fsfflStudioHistory.render('genealogy',payload,{
        esc:String,num:String,assetType:'picks',focus:{requestedRight:{id:'missing',label:'Third-round right'}}
      });
      assert.match(unavailable,/No acquisition receipt for Third-round right/);
      assert.doesNotMatch(unavailable,/Package return/);
      global.document={querySelector:()=>({})};
      require('node:vm').runInThisContext(require('node:fs').readFileSync(
        './src/fsffl/product/static/my_team_dashboard.js','utf8'));
      const pick={pick_id:'sleeper:123:pick:2027:2:4',league_id:'sleeper:123',season:2027,
        round:2,original_team_id:'sleeper:123:team:4'};
      const right=myTeamArchiveRight(pick);
      assert.equal(right,'sleeper:pick:2027:2:4');
      assert.equal(myTeamArchiveRight({...pick,league_id:'sleeper:999'}),pick.pick_id);
      assert.equal(myTeamArchiveRight({...pick,original_team_id:'sleeper:123:team:2'}),pick.pick_id);
      assert.equal(myTeamArchiveRight({...pick,pick_id:'historical:right:5'}),'historical:right:5');
      side.rights.push({right,label:'Acquired second'});
      const linked=window.fsfflStudioHistory.render('genealogy',payload,{
        esc:String,num:String,assetType:'picks',focus:{asset:right,requestedRight:{id:right,label:'Acquired second'}}
      });
      assert.match(linked,/value="sleeper:pick:2027:2:4" selected/);
      assert.doesNotMatch(linked,/No acquisition receipt/);
      assert.match(draw('r1'),/flow-edges/);
      assert.match(draw('r1'),/Package return/);
      assert.match(draw('r1'),/Back A/);
      assert.doesNotMatch(draw('r2'),/Back A|Package return|Transaction linked/);
    """
    subprocess.run([node, "-e", script], check=True)


def test_within_season_ranks_follow_linked_slots_across_rule_changes_and_allow_owner_view():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is required to exercise the browser reader")
    script = """
      global.window = {};
      require('./src/fsffl/product/static/studio_history.js');
      const assert=require('node:assert/strict');
      const first={year:2023, league:'a', basis:'SF', teams:[
        {slot:1,owner:'mgr',name:'North',rank:1,points:150}]};
      function chart(change={},teamChange={},focus={}) {
        const next={...first,year:2024,league:'b',previous:'a',...change,
          teams:[{...first.teams[0],rank:2,...teamChange}]};
        return window.fsfflStudioHistory.render('rise',{edition:{scoringRanks:[first,next]}},
          {esc:String,num:String,table:()=>'',focus}).split('</figure>')[0];
      }
      assert.match(chart(),/<line /);
      assert.match(chart({basis:'PPR'}),/<line /);
      assert.match(chart({},{owner:'new'}),/<line /);
      assert.ok(chart().includes('Regular season (year)'));
      assert.match(chart(),/League rank/);
      for(const change of [{previous:'other'},{year:2025}]) {
        assert.doesNotMatch(chart(change),/<line /);
      }
      assert.doesNotMatch(chart({},{owner:'new'},{track:'owner'}),/<line /);
    """
    subprocess.run([node, "-e", script], check=True)


def test_title_game_comparison_requires_two_finalists_from_selected_season():
    edition = dict(season=2025, leagueName="League", leagueChampions=[
        dict(year=2024, name="Old champion"), dict(year=2025, name="Home")],
        finalists=[dict(name="Home", finalScore=120), dict(name="Away", finalScore=95)])
    assert "Home vs Away" in render(edition, "final", 2025)["html"]
    assert "Home vs Away" not in render(edition, "final", 2024)["html"]
    edition["finalists"].pop()
    assert 'class="final-match"' not in render(edition, "final", 2025)["html"]

def test_fingerprint_uses_games_for_finalist_wins_and_preserves_champion_rate():
    edition = dict(season=2025, leagueName="League",
                   leagueChampions=[dict(year=2025, name="Home", regularGames=14, allPlay=.75)],
                   finalists=[dict(name="Home", allPlay=10.5), dict(name="Away", allPlay=7)])
    def percentages():
        return [c["rows"] for c in render(edition, "allPlay", 2025)["charts"] if c["unit"] == "%"]
    assert percentages() == [[["Home", 75], ["Away", 50]], [["2025 · Home", 75]]]
    del edition["leagueChampions"][0]["regularGames"]
    assert percentages() == [[["2025 · Home", 75]]]
    edition["weekly"] = [dict(week=i + 1) for i in range(14)]
    assert percentages()[0] == [["Home", 75], ["Away", 50]]
    edition["finalists"][1]["allPlay"] = 15
    assert percentages() == [[["2025 · Home", 75]]]


def test_old_finalist_rounding_preserves_the_published_champion_rate():
    edition = dict(season=2025, leagueName="League",
                   leagueChampions=[dict(year=2025, name="Home", regularGames=14, allPlay=125/154)],
                   finalists=[dict(name="Home", allPlay=11.36),
                              dict(name="Away", allPlay=6.91, allPlayRate=76/154)])
    charts = render(edition, "allPlay", 2025)["charts"]
    rates = next(chart["rows"] for chart in charts if chart["rows"][0][0] == "Home")
    assert [value for _, value in rates] == pytest.approx([100*125/154, 100*76/154])

    # Archived finalist order is champion, then runner-up. Franchise names can repeat.
    edition["finalists"][1] = dict(name="Home", allPlay=7)
    charts = render(edition, "allPlay", 2025)["charts"]
    rates = next(chart["rows"] for chart in charts if chart["rows"][0][0] == "Home")
    assert [value for _, value in rates] == pytest.approx([100*125/154, 50])


def test_trade_map_counts_distinct_receipts_and_anchors_filtered_views():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is required to exercise the browser reader")
    script = r"""
      global.window = {};
      require('./src/fsffl/product/static/studio_history.js');
      const assert=require('node:assert/strict');
      const participants=Array.from({length:12},(_,i)=>({
        franchise:'Team '+i,owner:'owner'+i,roster:i+1,players:[],rights:[],
        outgoing:['Player'],incoming:['Pick']
      }));
      const receipt=(id,...ids)=>({id,completed:id===1?'2026-08-03':'2026-09-14',
        sides:ids.map(i=>({...participants[i],rights:id===1?[{}]:[],players:id===1?[]:[{}]}))});
      const multi=receipt(1,0,1,2);
      const trades=[multi,multi,receipt(2,1,0),receipt(3,0,3),receipt(4,0,4)];
      function draw(focus={},networkMode='owner',rows=trades){
        const html=window.fsfflStudioHistory.render('trading',{season:2026,participants,trades:rows},
          {esc:String,focus,networkMode});
        const svg=html.match(/<svg[\s\S]+?<\/svg>/)[0];
        const nodes=[...svg.matchAll(/<a [^>]*data-partner-node="([^"]+)"[\s\S]*?<\/a>/g)].map(([markup,key])=>({
          key,point:markup.match(/translate\(([^)]+)\)/)[1],
          count:Number(markup.match(/class="trade-volume"[^>]*>(\d+)/)[1]),
          radius:Number(markup.match(/circle r="([^"]+)/)[1])
        }));
        const weights=[...svg.matchAll(/class="trade-connection"[^>]*stroke-width="([^"]+)/g)].map(m=>Number(m[1]));
        return {html,nodes,points:nodes.map(n=>n.point),weights};
      }
      const all=draw();
      assert.match(all.html,/4 deals · 12 owners/);
      assert.deepEqual(all.nodes.map(n=>n.count),[4,2,1,1,1,0,0,0,0,0,0,0]);
      assert.equal(new Set(all.points).size,12);
      const xs=all.points.map(p=>Number(p.split(' ')[0])),ys=all.points.map(p=>Number(p.split(' ')[1]));
      assert.ok(Math.max(...xs)-Math.min(...xs)>220&&Math.max(...ys)-Math.min(...ys)>290);
      assert.equal(all.nodes[0].radius,2*all.nodes[2].radius); // area scales with deals
      assert.equal(all.weights.length,5); // one three-way deal, two additional partners
      assert.ok(Math.max(...all.weights)>Math.min(...all.weights));
      const picked=draw({partner:'owner0'});
      assert.deepEqual(picked.nodes,all.nodes);
      assert.match(picked.html,/2 of 4 deals \(50%\)/);
      assert.match(picked.html,/Show all/);
      assert.match(picked.html,/<dt>Sent<\/dt><dd><ul><li>Player<\/li>/);
      const month=draw({month:'2026-08'});
      assert.deepEqual(month.points,all.points);
      assert.deepEqual(month.nodes.slice(0,4).map(n=>n.count),[1,1,1,0]);
      assert.deepEqual(draw({assetClass:'rights'}).nodes,month.nodes);
      assert.equal(month.nodes[0].radius,all.nodes[2].radius);
      assert.equal(month.weights.length,3);
      assert.equal(Math.max(...month.weights),Math.min(...all.weights));
      const slots=draw({partner:'1'},'franchise');
      assert.equal(slots.nodes[0].key,'1');
      assert.match(slots.html,/2 of 4 deals \(50%\)/);
      const duplicateOwner=receipt(5,0,1,2);
      duplicateOwner.sides[1].owner='owner0';
      assert.equal(draw({},'owner',[duplicateOwner]).weights.length,1);
      assert.equal(draw({},'franchise',[duplicateOwner]).weights.length,3);
      const idle=draw({},'owner',[]);
      assert.equal(idle.weights.length,0);
      assert.ok(idle.nodes.every(n=>n.count===0));
      assert.doesNotMatch(idle.html,/NaN|Infinity/);
    """
    subprocess.run([node, "-e", script], check=True)


def test_partner_drilldown_opens_the_dated_exchange_from_either_side():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is required to exercise the browser reader")
    script = r"""
      global.window = {};
      require('./src/fsffl/product/static/studio_history.js');
      const assert=require('node:assert/strict');
      const participants=['North','South','West'].map((franchise,i)=>({franchise,owner:'o'+i,roster:i+1}));
      const side=(i,outgoing,incoming)=>({...participants[i],outgoing,incoming});
      const pick='West · 2028 Round 2';
      const deal={id:'a',completed:'2026-11-01T00:20:00Z',sides:[
        side(1,['Receiver'],[pick,'$8 FAAB']),side(0,['$8 FAAB',pick],['Receiver'])
      ]};
      const multi={id:'b',completed:'2026-10-01',sides:[
        side(0,['End'],['Back']),side(1,['Back'],['Pick']),side(2,['Pick'],['End'])
      ]};
      function pair(owner,trades,networkMode='owner'){
        const html=window.fsfflStudioHistory.render('trading',{season:2026,participants,trades},{
          esc:String,networkMode,focus:{partner:owner}
        });
        const target=html.match(/class="partner-routes"[\s\S]*?data-studio-evidence="([^"]+)"/)[1];
        assert.ok(html.includes('href="#'+target+'"'));
        const result=html.split('id="'+target+'">')[1].split('</details>')[0];
        assert.doesNotMatch(result,/<details/);
        assert.equal(result.match(/<summary>/g).length,1);
        return result;
      }
      const north=pair('o0',[deal,deal]);
      assert.match(north,/With South/);
      assert.doesNotMatch(north,/North/);
      assert.equal(north.match(/South/g).length,1);
      assert.equal(north.match(/<time /g).length,1);
      assert.match(north,/<time datetime="2026-11-01">Nov 1, 2026<\/time>/);
      assert.match(north,/<dt>Sent<\/dt>.*\$8 FAAB.*2028 R2<\/b> West/);
      assert.match(north,/<dt>Received<\/dt>.*Receiver/);
      const south=pair('2',[deal],'franchise');
      assert.match(south,/With North/);
      assert.match(south,/<dt>Sent<\/dt>.*Receiver/);
      assert.match(south,/<dt>Received<\/dt>.*2028 R2.*\$8 FAAB/);
      const three=pair('o0',[deal,multi]);
      assert.equal(three.match(/<time /g).length,2);
      assert.match(three,/3-team trade/);
      assert.match(three,/<strong>West<\/strong>.*Sent.*Pick[\s\S]*Received.*End/);
      const partial=pair('o0',[{...deal,sides:[side(1,['Other'],[]),side(0,[],['Unknown'])]}]);
      assert.match(partial,/Other/);
      assert.match(partial,/None recorded/);
      assert.match(partial,/Unknown/);
      assert.doesNotMatch(partial,/data-player-intelligence-id/);

      // Same display name in opposite directions. Sender evidence belongs
      // to the recipient's record, not the order of the franchises.
      const player=(name,id,sender)=>({name,asset:'sleeper:player:'+id,sender});
      const swap={...deal,sides:[
        {...side(0,['Taylor',pick],['Taylor','$8 FAAB']),players:[player('Taylor','101','South')]},
        {...side(1,['Taylor','$8 FAAB'],['Taylor',pick]),players:[player('Taylor','202','North')]}
      ]};
      const links=receipt=>[...receipt.matchAll(/data-player-intelligence-id="sleeper:player:([^"]+)"/g)].map(m=>m[1]);
      assert.deepEqual(links(pair('o0',[swap])),['202','101']);
      assert.deepEqual(links(pair('2',[swap],'franchise')),['101','202']);
      assert.doesNotMatch(pair('o0',[swap]),/data-pi-owner|data-pi-managed/);
      multi.sides[0].players=[player('Back','1','South')];
      multi.sides[1].players=[];
      multi.sides[2].players=[player('End','2','North')];
      assert.deepEqual(links(pair('o0',[multi])),['2','1','1','2']);
      delete multi.sides[2].players[0].sender;
      assert.deepEqual(links(pair('o0',[multi])),['1','1','2']);
      multi.sides[2].players[0].sender='North';
      multi.sides[1].franchise='North';
      assert.deepEqual(links(pair('o0',[multi])),['1','2']);
      swap.sides[1].players.push(player('Taylor','303','North'));
      assert.deepEqual(links(pair('o0',[swap])),['101']);
      swap.sides[0].players[0].asset='sleeper:pick:2027:1:1';
      assert.deepEqual(links(pair('o0',[swap])),[]);
    """
    subprocess.run([node, "-e", script], check=True)


def test_player_sheet_returns_to_the_open_trade_and_filters():
    chromium = shutil.which("chromium")
    if not chromium:
        pytest.skip("Local Chromium unavailable")
    playwright = pytest.importorskip("playwright.sync_api")
    static = Path(__file__).resolve().parents[1] / "src/fsffl/product/static"
    with playwright.sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chromium, args=["--no-sandbox"])
        page = browser.new_page(viewport={"width": 390, "height": 820}, is_mobile=True, has_touch=True)
        page.set_default_timeout(4000)
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.route("**/*", lambda r: r.fulfill(content_type="text/html", body=(
            '<meta name="viewport" content="width=device-width"><main style="margin:1000px 0"></main>'
        )))
        page.goto("http://localhost/?experience=2")
        for name in ("analytics_studio", "player_intelligence"):
            page.add_style_tag(path=static / f"{name}.css")
        for name in ("mobile_first", "consumer_edition", "studio_history", "studio_library",
                     "analytics_studio", "player_intelligence"):
            page.add_script_tag(path=static / f"{name}.js")
        page.evaluate("""() => {
          window.state={route:'league',context:{season:2026}};
          window.requests=[];
          window.api=async path=>{
            requests.push(decodeURIComponent(path));
            return path.endsWith('/history')?{status:'ready',seasons:[]}:
              {player:{player_id:'sleeper:player:101',full_name:'Test Receiver',position:'WR'}};
          };
          const sides=[
            {franchise:'North',owner:'a',roster:1,outgoing:['Test Receiver'],incoming:['$4 FAAB'],players:[],rights:[]},
            {franchise:'South',owner:'b',roster:2,outgoing:['$4 FAAB'],incoming:['Test Receiver'],rights:[],
              players:[{name:'Test Receiver',asset:'sleeper:player:101',sender:'North'}]}
          ];
          fsfflAttachArchiveExhibits(document.querySelector('main'),
            {season:2026,trades:[{id:'1',completed:'2026-10-01',sides}]},['trading']);
          document.querySelector('details').open=true;
        }""")
        page.locator('[data-history-focus="month"]').select_option("2026-10")
        page.locator('[data-history-focus="partner"]').select_option("a")
        page.locator(".partner-routes button").first.tap()
        link = page.locator(".trade-owner[open] .trade-pair[open] .pair-player")
        assert link.count() == 1
        assert page.evaluate("requests") == []
        y = link.evaluate("el=>{el.scrollIntoView({block:'center'});window.original=el;return scrollY}")
        assert y > 0
        for method in ("tap", "unfocused"):
            if method == "tap":
                link.tap()
            else:
                # A click need not move browser focus to the button.
                link.evaluate("el=>{el.blur();el.click()}")
            page.locator(".pi-player-identity h2").wait_for()
            assert page.locator(".pi-player-identity h2").inner_text() == "Test Receiver"
            assert page.evaluate("requests.slice(-2)") == [
                "/api/player-intelligence/sleeper:player:101",
                "/api/player-intelligence/sleeper:player:101/history",
            ]
            if method == "tap":
                page.locator(".pi-close").tap()
            else:
                page.keyboard.press("Escape")
            assert page.locator("#player-intelligence-root").is_hidden()
            assert link.evaluate("el=>el===original && document.activeElement===el")
            assert page.evaluate("scrollY") == y
            assert page.locator('[data-history-focus="month"]').input_value() == "2026-10"
            assert page.locator('[data-history-focus="partner"]').input_value() == "a"
        assert not errors
        browser.close()
