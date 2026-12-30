const weeklyReportStyle = `
.wf,.wf-edition .weekly-cover{overflow-wrap:anywhere}
.wf-edition .weekly-cover{text-align:center;padding:30px 5%}
.wf-edition .weekly-cover h2{margin:26px auto}
.wf-edition .weekly-cover h3{margin:24px auto 14px;max-width:100%;color:#ffcf7a;text-wrap:balance}
.wf-deck{font:1.22em/1.38 Georgia,serif}
.wf-edition .weekly-cover .weekly-date{text-align:center;margin-top:24px}
.wf-duel,.wf-stats,.wf-road,.wf-pair,.wf-line,.wf-bar{display:grid;gap:12px;align-items:start}
.wf-duel{grid-template-columns:1fr 18% 1fr;align-items:center;gap:4px;font-size:.92em}
.wf-duel img,.wf-profile img{width:100%;height:auto}
.wf-duel strong{display:block;text-wrap:balance;font:700 1.5em/1.1 Georgia,serif;margin:10px auto 5px}
.wf-badge{display:inline-flex;width:3em;height:3em;border-radius:50%;align-items:center;justify-content:center;color:#fff;border:3px solid #f4ce83;font:700 1.7em Georgia,serif}
.wf-pair{grid-template-columns:repeat(2,minmax(0,1fr));align-items:stretch}
.wf h4{font:700 1.45em/1.14 Georgia,serif;margin-bottom:6px}
.wf>.weekly-kicker:not(:first-child){margin:20px 0 10px}
.wf .weekly-kicker,.wf-index .weekly-kicker{color:#8d4219}
.wf-index .wf-pair{margin-top:10px;line-height:1.9;font-weight:650}
.wf-box,.wf-banner,.wf-odds>div{padding:14px;background:#fffdf6}
.wf-odds>div,.wf-banner{border-top:5px solid}
.wf-odds strong{display:block;font:700 2.6em Georgia,serif}
.wf-names,.wf-total{margin:12px 0}
.wf-names b:last-child,.wf-bar>b:last-child{text-align:right}
.wf-bar{grid-template-columns:3em 1fr 3.6em 1fr 3em;gap:5px;align-items:center;min-height:35px;font-variant-numeric:tabular-nums}
.wf-bar strong{text-align:center}
.wf-bar span{background:#e0e5db}
.wf-bar i{display:block;height:12px;background:#146351;margin-left:auto}
.wf-bar span:last-of-type i{background:#934119;margin-left:0}
.wf-total{display:flex;align-items:center;justify-content:space-between;background:var(--green);color:white;padding:10px}
.wf-total b{font:700 1.55em Georgia,serif;color:#ffcf7a}
.wf-box{border-left:4px solid #cf9031;margin-top:16px;font-size:1.08em}
.wf-box .weekly-kicker{margin-bottom:5px}
.wf-banner .wf-badge{float:right;margin:0 0 5px 8px}
.wf-banner{display:flow-root}
.wf-stats,.wf-road{grid-template-columns:repeat(auto-fit,minmax(min(100%,115px),1fr));margin:15px 0;gap:5px}
.wf-stats>div{font:700 1.78em Georgia,serif}
.wf-road>div{background:#e1eadf;padding:10px;align-self:stretch}
.wf-road b{display:block;margin:5px 0}
.wf-line{grid-template-columns:27% 1fr;padding:12px 0;border-top:1px solid var(--rule)}
.wf.weekly-game-recap h3:not(:first-of-type){margin-top:20px;font-size:2em}
@media(max-width:540px){
  .wf .wf-pair,.wf-line{grid-template-columns:1fr}
  .wf-duel strong{font-size:1.1em}
  .wf .wf-names{grid-template-columns:1fr 1fr}
  .wf-bar{font-size:.87em;gap:2px}
  .wf-odds strong{display:inline;margin-right:5px;font-size:1.7em}
}


.weekly-posture{display:inline-block;border:1px solid #a7baaa;border-radius:3px;padding:1px 5px;color:#2b594b;font-weight:700;white-space:nowrap}
.weekly-posture[data-out="true"]{border-color:#d7bcab;color:#7e3b26}
.weekly-edition .weekly-cover .weekly-cover-deck{margin:7px 0 10px;max-width:42ch;font-size:.91em;line-height:1.35;color:#e4eee6}
.weekly-bracket-path article .weekly-bracket-label{color:#873820;text-transform:uppercase;font-size:.69em;letter-spacing:.06em}
.weekly-bracket-path .weekly-bracket-pair{display:block;border-top:1px solid #b9c9ba;margin-top:5px;padding-top:4px}
.weekly-bracket-path .weekly-bracket-pair small{margin:2px 0}
.weekly-bracket-path .weekly-bracket-winner{color:#28624e;font-weight:700}
.weekly-draft-hand{margin-top:14px;padding:8px 10px;background:#e5ebe2;border-top:2px solid #67917e}
.weekly-draft-hand div{display:flex;justify-content:space-between;gap:6px;font-size:.92em;line-height:1.6}
.weekly-draft-hand span{text-align:right;font-variant-numeric:tabular-nums}
.weekly-draft-hand b{flex:none}
.weekly-edition :is(.weekly-exits,.weekly-briefs) .weekly-card{border-top:3px solid #28624e;overflow-wrap:anywhere;padding:14px}
.weekly-edition :is(.weekly-exits,.weekly-briefs) h4{font:700 1.45em/1.12 Georgia,serif}
.weekly-edition :is(.weekly-exits,.weekly-briefs) .weekly-card .weekly-kicker{margin:5px 0 10px;color:var(--dim)}
.weekly-edition .weekly-splits{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:1px;margin:10px 0 12px}
.weekly-splits div{padding:7px 3px;text-align:center;background:#e7ede4}
.weekly-splits div:nth-child(2){background:#183e34;color:#f9f6ec}
.weekly-splits b,.weekly-splits span{display:block}
.weekly-splits b{font:700 1.45em/1.12 Georgia,serif;font-variant-numeric:tabular-nums}
.weekly-splits span{font-size:.79em;margin-top:3px}
.weekly-exit-plan{margin-top:11px}
.weekly-exit-plan>p{font-weight:600;color:#1c5143}
.weekly-briefs .weekly-card{display:flex;flex-direction:column}
.weekly-briefs .weekly-card>p:last-of-type{margin-bottom:10px}
.weekly-briefs .weekly-draft-hand{margin-top:auto}
.weekly-edition :is(.weekly-exits,.weekly-briefs) .weekly-draft-hand .weekly-kicker{margin:0 0 4px}
@media(min-width:680px){
  .weekly-exit-plan{display:grid;grid-template-columns:minmax(0,1.6fr) minmax(0,1fr);gap:15px;align-items:center}
  .weekly-exit-plan .weekly-draft-hand{margin-top:0}
  .weekly-briefs .weekly-recap-list{grid-template-columns:repeat(2,minmax(0,1fr))}
}
.weekly-comparison>div{display:flex;align-items:center;justify-content:space-between;text-align:center;font-size:.86em;font-weight:700}
.weekly-comparison b{font-size:1.4em;color:#166c5b}
.weekly-comparison b:last-child{color:#9d3719}
.weekly-week-strip{gap:2px;padding-top:4px;flex-wrap:wrap}
.weekly-week-strip span{flex:1;min-width:1.25em;background:#5a6660;color:white;padding:4px 0;font-size:.86em}
.weekly-week-strip .left{background:#166c5b}
.weekly-week-strip .right{background:#9d3719}
.weekly-title-race{margin-top:14px;padding:14px 16px;background:#e5ebe2;border-top:2px solid #28624e}
.weekly-title-race .weekly-kicker{color:#214638}
.weekly-title-band{display:flex;height:21px;margin:10px 0}
.weekly-title-band i,.weekly-title-key div{--swatch:#146750}
.weekly-title-band i:nth-child(2),.weekly-title-key div:nth-child(2){--swatch:#d3952d}
.weekly-title-band i:nth-child(3),.weekly-title-key div:nth-child(3){--swatch:#426689}
.weekly-title-band i:nth-child(4),.weekly-title-key div:nth-child(4){--swatch:#a44227}
.weekly-title-band i{background:var(--swatch)}
.weekly-title-key{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,230px),1fr));gap:5px 20px}
.weekly-title-key div{display:flex;align-items:baseline;justify-content:space-between;gap:6px;padding-left:7px;border-left:5px solid var(--swatch);font-size:.91em;font-weight:680;overflow-wrap:anywhere}
.weekly-title-key b{flex:none;font-variant-numeric:tabular-nums}
.weekly-run{margin:16px 0 2px}
.weekly-run figcaption{font-size:.9em;font-weight:bold;overflow-wrap:anywhere}
.weekly-run .weekly-bars{position:relative;display:flex;gap:3px;margin:15px 0 24px 3ch;height:100px;border-block:1px solid #b2bfb4;font:600 .75em/1 system-ui,sans-serif;color:#52645e}
.weekly-bars b{position:absolute;right:100%;padding-right:4px;top:-.5em}
.weekly-bars b+b{top:auto;bottom:-.5em}
.weekly-bars div{position:relative;flex:1;text-align:center}
.weekly-bars i{position:absolute;left:0;width:100%;background:#28624e}
.weekly-bars .post i{background:#ce8820}
.weekly-bars small{position:absolute;top:calc(100% + 4px);left:0;width:100%;font-size:1em}
.weekly-edition .weekly-last-meeting{font-size:.82em;margin-top:6px;color:var(--dim);font-weight:640}
.weekly-edition .weekly-stakes{margin:0 0 10px;color:var(--dim);font-weight:620;font-size:.92em}
.weekly-path-scores{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,153px),1fr));gap:7px;overflow-wrap:anywhere}
.weekly-path-scores article{padding:8px;background:#e5ebe2;border-top:3px solid #28624e;min-width:0;font-size:.86em}
.weekly-path-scores .upcoming{background:#143430;color:#fffefa;border-color:#d3952d}
.weekly-path-scores .weekly-bracket-pair{display:block;margin-top:6px;border-top:1px solid #91a596;padding-top:4px}
.weekly-path-scores small{font-size:.84em;letter-spacing:.05em;text-transform:uppercase}
.weekly-path-scores .weekly-entrant{display:flex;justify-content:space-between;gap:5px;margin:2px 0;font-variant-numeric:tabular-nums}
.weekly-path-scores .weekly-bracket-winner{font-weight:800;color:#115845}
.weekly-path-scores b{flex:none}
.weekly-edition .weekly-form-card .weekly-matchup-detail{padding-top:8px;margin-top:9px;border-top:1px solid var(--rule)}
.weekly-edition .weekly-form-card .weekly-game{align-items:start;margin:10px 0}
.weekly-edition .weekly-form-card h4{font:700 1.3em/1.12 Georgia,serif}
.weekly-edition .weekly-form-card .weekly-score{margin-top:6px}
.weekly-draft .weekly-desk-note{margin:12px 0 2px;padding:10px 11px;background:#eee2d3;border-left:3px solid #9d3719;line-height:1.35}
.weekly-draft .weekly-desk-note strong{color:#8b361e}
.weekly-bracket-path{display:grid;grid-template-columns:repeat(auto-fit,minmax(100px,1fr));gap:7px;margin:0 0 10px;color:var(--ink)}
.weekly-bracket-path article{min-width:0;background:#e5ebe2;padding:6px;overflow-wrap:anywhere}
.weekly-bracket-path strong,.weekly-bracket-path small{display:block}
.weekly-bracket-path strong{font-size:.81em}.weekly-bracket-path small{font-size:.75em;margin-top:3px}
.weekly-bracket-cover{display:flex;flex-wrap:wrap;gap:6px;margin:10px 0}
.weekly-bracket-cover span{border:1px solid #96a799;padding:4px 8px;border-radius:3px;font-size:.76em}
.weekly-draft .weekly-note{margin:5px 0 9px}
.weekly-draft-grid{width:100%;border-collapse:separate;border-spacing:4px;table-layout:fixed;text-align:left;color:var(--ink);margin:4px -4px 8px}
.weekly-draft-grid :is(th,td){overflow-wrap:anywhere;vertical-align:middle}
.weekly-draft-grid th{font-size:.72em;color:var(--dim);line-height:1.2}
.weekly-draft-grid th[scope="col"]{padding:3px;text-align:center}
.weekly-draft-grid th:first-child{width:39px}
.weekly-draft-grid td{padding:6px;line-height:1.2;border:1px solid #cfddd1;border-radius:5px;background:#fff}
.weekly-draft-grid td[data-traded="true"]{background:#def0e4;border-color:#c5dece}
.weekly-draft-grid td small{display:block;color:#245b49;font-weight:800;margin-bottom:3px}
.weekly-draft-grid td strong{display:block;font-size:.83em}
.weekly-draft-grid small.weekly-draft-disputed{display:block;color:#843c25}
.weekly-draft-band{display:flex;justify-content:space-between;gap:8px;align-items:baseline;margin-top:8px}
.weekly-draft-band span{font-size:.73em;font-weight:750;color:var(--green)}
.weekly-draft .weekly-draft-legend{margin-top:8px;font-size:.75em;color:var(--dim)}
.weekly-draft-legend i{display:inline-block;width:.8em;height:.8em;background:#def0e4;border:1px solid #97b9a4;border-radius:2px;margin-right:4px}
.weekly-draft-mobile{display:none}
@media (max-width:540px){
  .weekly-draft-wide{display:none}
  .weekly-draft-mobile{display:block}
  .weekly-draft-mobile .weekly-draft-grid th:first-child{width:33px}
}

.weekly-edition{--paper:#f6f2e8;--green:#143430;--ink:#122b29;--dim:#52645e;--rule:#c9cfc3;--copper:#9d3719;background:var(--paper);color:var(--ink);font:15px/1.45 system-ui,sans-serif;border-radius:12px;overflow:hidden;text-align:left}
.weekly-edition *{box-sizing:border-box}
.weekly-edition :is(h2,h3,h4,p){color:inherit;margin:0}
.weekly-edition h3{font:700 clamp(27px,5vw,42px)/1.05 Georgia,serif;margin:5px 0 9px}
.weekly-edition h4{font-size:1rem}
.weekly-cover{background:var(--green);color:#fff;padding:clamp(20px,6vw,48px)}
.weekly-cover .weekly-kicker{color:#ffd17a}
.weekly-cover h2{font:900 clamp(38px,10vw,82px)/.87 system-ui,sans-serif;letter-spacing:-.05em;margin:15px 0}
.weekly-cover h3{border-top:2px solid #eabb60;padding-top:12px;margin-bottom:5px}
.weekly-kicker{color:var(--copper);font:750 .72rem/1.35 system-ui,sans-serif;letter-spacing:.09em;text-transform:uppercase}
.weekly-date{font-size:.85rem;color:#ffd17a!important}
.weekly-print{display:inline-flex;align-items:center;text-decoration:none;background:#143430;color:#fff;border:1px solid #b2bdb1;padding:7px 12px;margin-top:12px;border-radius:4px;min-height:42px;cursor:pointer}
.weekly-section{padding:18px clamp(14px,4vw,34px);border-bottom:1px solid var(--rule)}
.weekly-edition .weekly-note{color:var(--dim);font-size:.8em;margin:5px 0 9px}
.weekly-stories{display:grid;margin:12px 0 0}
.weekly-story{display:grid;grid-template-columns:minmax(72px,.28fr) minmax(0,1fr);gap:10px;border-top:1px solid var(--rule);padding:8px 0;break-inside:avoid}
.weekly-story p{font-size:.92em}
.weekly-order,.weekly-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:7px 15px;margin-top:12px}
.weekly-order{grid-auto-flow:column;grid-template-rows:repeat(var(--weekly-order-rows),auto)}
.weekly-order-row{display:grid;grid-template-columns:2ch minmax(0,1fr) auto auto;align-items:baseline;gap:8px;padding:5px 0;border-bottom:1px solid var(--rule);font-size:.87em}
.weekly-rank{color:var(--copper);font-weight:750}
.weekly-name{overflow-wrap:anywhere}
.weekly-card{padding:10px 11px;border:1px solid var(--rule);border-radius:5px;min-width:0;break-inside:avoid}
.weekly-card-head{display:flex;justify-content:space-between;align-items:start;gap:9px}
.weekly-stats{display:flex;flex-wrap:wrap;gap:4px 9px;color:var(--dim);font-size:.82em;margin-top:5px}
.weekly-profile-list,.weekly-game-list{display:grid;gap:10px;margin-top:12px}
.weekly-profile{display:grid;grid-template-columns:minmax(0,2fr) minmax(85px,1fr);align-items:center;gap:10px;padding:9px 0;border-top:1px solid var(--rule);break-inside:avoid}
.weekly-profile-detail{margin-top:4px!important;font-size:.84em}
.weekly-monogram{display:inline-grid;place-items:center;vertical-align:middle;min-width:1.7em;min-height:1.7em;padding:1px 4px;background:#2f6558;color:#fff;border-radius:3px;font:750 .75em system-ui}
.weekly-trend-side{text-align:right;min-width:0}.weekly-trend-side>strong{font-size:1.2em}.weekly-trend-side>small{display:block;color:var(--dim);font-size:.63em;text-transform:uppercase;letter-spacing:.08em}
.weekly-trend{margin:0;min-width:0}
.weekly-trend img,.weekly-distribution img{width:100%;height:auto;display:block}
.weekly-axis{display:flex;justify-content:space-between;gap:2px;font-size:.69em;color:var(--dim);font-variant-numeric:tabular-nums}
.weekly-pulse{margin-top:10px;width:100%;min-width:0;table-layout:fixed;border-collapse:collapse;text-align:left;font-size:.85em}
#generic-screen .weekly-pulse{min-width:0}
.weekly-pulse :is(th,td){padding:4px;border:0;border-bottom:1px solid var(--rule);vertical-align:middle;color:inherit;font-size:inherit;text-transform:none;letter-spacing:normal}
.weekly-pulse thead{color:var(--dim)}
.weekly-pulse :is(th,td):first-child{text-align:left}
.weekly-pulse tbody tr:nth-child(even){background:#e9eee5}
.weekly-pulse-number{width:7.5ch;text-align:right;font-variant-numeric:tabular-nums}
.weekly-pulse-playoff{width:25%}
.weekly-pulse thead .weekly-pulse-playoff{text-align:left}
.weekly-pulse-odds{display:grid;grid-template-columns:5.5ch minmax(0,1fr);align-items:center;gap:6px}
.weekly-pulse-compact-record{display:none}
.weekly-schedule-row{display:grid;grid-template-columns:minmax(0,1.2fr) minmax(38px,1fr) 6.5ch;align-items:center;gap:6px;border-bottom:1px solid var(--rule);padding:4px 0;font-size:.85em}
.weekly-schedule-row>span:last-child{text-align:right;font-variant-numeric:tabular-nums}
.weekly-subhead{margin-top:15px!important;padding-top:8px;border-top:1px solid var(--rule)}
.weekly-chart-bar{display:block;position:relative;height:6px;background:#e1e6d9;border-radius:4px;overflow:hidden}
.weekly-chart-bar i{display:block;height:100%;background:#a45231}
.weekly-chart-bar .strong-odds,.weekly-chart-bar .positive-effect{background:#166c5b}
.weekly-chart-bar.centered{background:none;border-radius:0;overflow:visible}
.weekly-chart-bar.centered::before{content:"";position:absolute;left:50%;top:-2px;bottom:-2px;border-left:1px solid #7b8b85}
.weekly-movement{font-size:.78em;font-weight:750;white-space:nowrap;color:var(--dim)}
.weekly-movement.up{color:#166c5b}.weekly-movement.down{color:#9d3719}
.weekly-trend-side .weekly-movement{margin-right:.65em}
.weekly-profile-rank{display:inline-flex;align-items:baseline;gap:.32em;margin-right:.2em;white-space:nowrap}
.weekly-hardware .weekly-card,.weekly-route{background:#fffefa}
.weekly-award-signal{flex:none;min-width:4.6em;text-align:right;color:#166c5b}
.weekly-award-signal strong{display:block;font:700 1.65em/1 Georgia,serif;font-variant-numeric:tabular-nums}
.weekly-award-signal span{display:block;font-size:.69em;letter-spacing:.045em;text-transform:uppercase;margin-top:3px}
.weekly-hardware .weekly-card-head{align-items:center}.weekly-hardware .weekly-card-head+ p{margin-top:5px}
.weekly-landscape{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px 18px;margin:10px 0 12px}
.weekly-landscape > div{min-width:0}.weekly-landscape ol{list-style:none;padding:0;margin:6px 0 0}
.weekly-landscape li{display:grid;grid-template-columns:2ch minmax(0,1fr) auto;gap:4px;padding:3px 0;border-bottom:1px solid var(--rule);font-size:.8em}
.weekly-route{border-left:3px solid #b0774a}.weekly-route p,.weekly-long-shot p{margin-top:5px}
.weekly-long-shot{background:var(--green);color:#fffefa;margin-top:13px;padding:14px 16px}
.weekly-shot-accent{display:grid;grid-template-columns:auto minmax(0,1fr);gap:12px;align-items:center;margin:8px 0;padding:6px 0;border-block:1px solid #67917e}
.weekly-shot-accent strong{color:#f1c798;font:700 29px/1 Georgia,serif;font-variant-numeric:tabular-nums}.weekly-shot-accent p{margin:0}
.weekly-long-shot .weekly-kicker{color:#f1c798}.weekly-long-shot ol{padding-left:18px;margin:7px 0}.weekly-long-shot li{margin:4px 0}
.weekly-edition .weekly-matchup-detail{color:#166c5b;font-weight:680}

`;
const weeklyScreenOnlyStyle = `
@media screen{.weekly-print-sheet{display:none}}
@media screen and (max-width:540px){
  .weekly-path-scores article:last-child:nth-child(odd){grid-column:1/-1}
  .weekly-path-scores article:last-child .weekly-bracket-pair{display:flex;gap:8px;flex-wrap:wrap;justify-content:space-between;align-items:center}
}
.weekly-chart-bar.centered i{position:absolute}
.weekly-game{display:grid;grid-template-columns:minmax(0,1fr) auto minmax(0,1fr);gap:6px;align-items:center;margin:5px 0}
.weekly-game>div:last-child{text-align:right}
.weekly-game h4{overflow-wrap:anywhere}
.weekly-score{font-size:1.32em;font-weight:800;display:block;font-variant-numeric:tabular-nums}
.weekly-edition .weekly-game p{font-size:.78em;color:var(--dim)}
.weekly-distribution{margin:9px 0 4px}
.weekly-curve-key{display:flex;flex-wrap:wrap;gap:3px 12px;margin:5px 0;font-size:.68em;color:var(--dim)}
.weekly-curve-key span::before{content:"";display:inline-block;width:8px;height:8px;background:#8a9693;margin-right:5px;border-radius:2px}
.weekly-curve-key span:last-child::before{height:0;border-bottom:1px dashed var(--ink);background:none;vertical-align:middle}
.weekly-win-bar{display:flex;height:5px;overflow:hidden;border-radius:4px;background:#8a9693}
.weekly-win-bar i:first-child{background:#166c5b}.weekly-win-bar i:last-child{margin-left:auto;background:#a45231}
.weekly-win-labels{display:flex;justify-content:space-between;gap:5px;font-size:.74em;font-weight:750;color:var(--dim);margin-top:3px}
.weekly-game-list .weekly-game>div:first-child .weekly-score,.weekly-win-labels span:first-child{color:#166c5b}
.weekly-game-list .weekly-game>div:last-child .weekly-score,.weekly-win-labels span:last-child{color:#9d3719}
.weekly-game-list .weekly-card{padding:12px 14px}
.weekly-recap-list{display:grid;gap:7px;margin-top:11px}
.weekly-race-field{margin:12px 0 0}
.weekly-race-list{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 12px;margin:2px 0}
.weekly-race-row{padding:6px 2px;border-top:1px solid var(--rule);break-inside:avoid}
.weekly-race-status{margin-top:5px;break-inside:avoid}
.weekly-race-status h4{font-size:.85em;margin:0 0 2px}
.weekly-race-row h5{font-size:.83em;margin:0 0 2px}
.weekly-race-row p,.weekly-race-note{font-size:.78em}
.weekly-race-meta{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin-top:7px}
.weekly-race-meta p{font-size:.74em}
@media screen and (max-width:460px){.weekly-race-list,.weekly-race-meta{grid-template-columns:1fr}}
.weekly-clinch-proof{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:7px;margin:12px 0 3px}
.weekly-clinch-proof div{min-width:0;padding:7px 9px;border-top:2px solid var(--copper);background:#f6f2e8}
.weekly-clinch-proof strong,.weekly-clinch-proof span{display:block}
.weekly-clinch-proof strong{font:700 1.3em/1.2 Georgia,serif;color:var(--green);font-variant-numeric:tabular-nums}
.weekly-clinch-proof span{font-size:.72em;margin-top:3px}
.weekly-recap-list .weekly-card,.weekly-game-list .weekly-card{background:#fffefa}
.weekly-final{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:1px 8px;align-items:baseline;margin:5px 0}
.weekly-final strong{overflow-wrap:anywhere}.weekly-final b{text-align:right;font-variant-numeric:tabular-nums}
.weekly-final-tag{font-size:.69em;font-weight:700;color:var(--dim)}
.weekly-recap-take,.weekly-matchup-note,.weekly-matchup-detail{font-size:.84em}
.weekly-edition .weekly-matchup-note{font-weight:720;margin-top:6px}
.weekly-edition .weekly-matchup-detail{margin-top:4px}
.weekly-edition .weekly-chart-source{margin-top:9px;color:var(--dim);font-size:.74em}
.wf-edition .weekly-cover,.wf-edition .wf-index,.wf-edition .wf-front{background:#0b322d;color:#fff9eb}
.wf-field{display:none}
.wf-edition .weekly-cover h2{font-family:Georgia,serif;letter-spacing:-.045em;color:#fffaec}
.wf-edition .weekly-cover h3{font-family:Georgia,serif;font-weight:bold;text-transform:uppercase;letter-spacing:-.025em;color:#f6c679}
.wf-edition .weekly-cover h3 em{font-style:normal;color:#fffaec}
.wf-edition .wf-index{text-align:center;border:0}
.wf-edition .wf-index .weekly-kicker,.wf-edition .wf-banner .weekly-kicker,.wf-odds div .weekly-kicker{color:#ffd58a}
.wf-edition .wf-badge{outline:1px solid #c99550;outline-offset:4px;border-width:2px}
.wf-duel strong{margin-top:17px}
.wf-odds>div,.wf-banner{color:#fffaf0;border:0}
.wf-odds>div:first-child,.wf-report:first-child{--accent:#105648}
.wf-odds>div:last-child,.wf-report:last-child{--accent:#903e20}
.wf-odds>div{background:var(--accent)}
.wf-odds strong{color:#ffda90;font-family:Georgia,serif}
.wf-banner h4{font:italic bold 1.65em/1.1 Georgia,serif;color:#ffda90;margin:4px 0 9px}
.wf-banner p:last-child{font:1.12em/1.25 Georgia,serif}
.wf-banner .wf-badge{margin:10px 8px 10px 17px}
.wf-bar{margin-top:4px;min-height:24px}
.wf-players{display:grid;grid-template-columns:1fr 1fr;gap:10px;padding-bottom:5px;border-bottom:1px solid var(--rule);color:#35544c;font-size:.9em}
.wf-players span{display:inline-block;max-width:100%}
.wf-players div:last-child{text-align:right}
.wf-report,.wf-award{padding:16px;background:#fffdf7;border-top:4px solid var(--accent)}
.wf-report h4{display:flex;justify-content:space-between;gap:7px;margin:7px 0;font-weight:500}
.wf-report h4:first-of-type{font-weight:800;color:var(--accent)}
.wf-report h4 b{font-variant-numeric:tabular-nums}
.wf-report>p:last-child{margin-top:14px;border-top:1px solid var(--rule);padding-top:10px}
.wf-award{background:#143430;color:#fffaf0;border-color:#e3b35d}
.wf-award .weekly-kicker{color:#ffce76}
.wf-award h4{margin:8px 0;font-family:Georgia,serif}
.wf-edition .weekly-briefs .weekly-draft-hand span{display:inline-block;margin:1px 3px 1px 0;padding:1px 4px;background:#fffdf7;color:#174e44;font-weight:700}
.wf-legend{display:none}

.weekly-running-head,.weekly-running-foot{display:none}
@media screen and (max-width:680px){
  .weekly-grid,.weekly-order{grid-template-columns:1fr}.weekly-order{grid-auto-flow:row;grid-template-rows:none}.weekly-profile{grid-template-columns:minmax(0,1fr)}.weekly-trend{max-width:300px}
  .weekly-pulse{font-size:.76em}
  .weekly-pulse :is(th,td){padding-inline:2px}
  .weekly-pulse-number,.weekly-pulse-playoff{width:6.5ch}
  .weekly-pulse thead .weekly-pulse-playoff{text-align:right}
  .weekly-pulse-odds{grid-template-columns:minmax(0,1fr)}
  .weekly-pulse-odds .weekly-chart-bar{display:none}
}
@media screen and (max-width:360px){
  .weekly-pulse-compact-record{display:block;color:var(--dim);font-weight:400}
  .weekly-pulse-record{display:none}
}
@media screen and (max-width:680px){.weekly-trend-side{display:grid;grid-template-columns:minmax(0,1fr) auto;align-items:baseline;column-gap:7px}.weekly-trend-side>strong{grid-column:2}.weekly-trend-side>small{grid-column:2}.weekly-trend-side>.weekly-trend{grid-column:1;grid-row:1/span 2}}
`;
const weeklyPrintLayoutStyle = `
  .wf-edition .weekly-cover{padding:44px 34px 32px}
  .wf-edition .weekly-cover h2{font-size:80px;margin:34px auto}
  .wf-edition .weekly-cover h3{font-size:45px;padding-top:25px}
  .wf-duel{font-size:14px}
  .wf-duel .wf-badge{font-size:27px}
  .wf-edition .wf-deck{font-size:20px}
  .wf-index,.wf-match,.wf-profile{font-size:14px;line-height:1.34}
  .wf-profile .wf-line{padding:10px 0}
  .wf-profile .wf-stats,.wf-profile .wf-road{margin:12px 0}
  .wf-match .wf-bar{min-height:32px}
  .wf-index{padding-top:24px}
  .weekly-print-sheet .wf-edition .weekly-briefs .weekly-card{padding:10px 12px;font-size:12.8px;line-height:1.3}
  .weekly-print-sheet .wf-edition .weekly-briefs .weekly-card h4{font-size:17px}
  .weekly-print-sheet .wf-edition .weekly-briefs .weekly-card .weekly-kicker{font-size:10px;margin:3px 0 5px}
  .weekly-print-sheet .wf-edition .weekly-briefs .weekly-draft-hand{padding:4px 7px}
  .weekly-print-sheet .wf-edition .weekly-briefs .weekly-draft-hand div{line-height:1.22}
  .weekly-print-sheet .wf-edition .weekly-briefs .weekly-card>p:last-of-type{margin-bottom:6px}
  .wf .weekly-hardware .weekly-card{padding:10px;min-height:0}
  .wf .weekly-hardware .weekly-card h4{font-size:17px}
  .wf .weekly-hardware .weekly-card>.weekly-chart-source{display:none}
  .wf .weekly-hardware .weekly-run .weekly-chart-source{font-size:10px;padding-top:4px;margin-top:4px}
  .wf .weekly-bars b,.wf .weekly-bars small{white-space:nowrap}
  .wf .weekly-run .weekly-bars{margin-left:4ch;height:78px}
  .weekly-print-sheet .wf-edition .weekly-draft{font-size:9.2pt}
  .weekly-print-sheet .wf-edition .weekly-draft-grid th{font-size:.82em}
  .weekly-print-sheet .wf-edition .weekly-draft.expanded-board .weekly-draft-grid :is(th,td){padding:3px 4px}
  .weekly-print-sheet .wf-edition .weekly-draft-grid td strong{font-size:.88em}
  .weekly-print-sheet .wf-edition .weekly-briefs .weekly-card{display:flex;justify-content:space-between}
  .wf-edition .weekly-briefs .weekly-draft-hand{margin-top:auto}
  .wf .weekly-hardware .weekly-card-head{gap:4px}
  .wf .weekly-final{font-size:14px}
  .wf-compact .weekly-section{padding-block:7px 10px}
  .wf-compact .weekly-cover{padding-block:22px}
  .wf-compact .weekly-cover :is(h2,h3){margin-block:14px}
  .wf-compact .wf>.weekly-kicker:not(:first-child){margin:10px 0 5px}
  .wf-compact .wf-line,.wf-compact .wf-box,.wf-compact .wf-banner{padding-block:7px}
  .wf-compact .wf-road,.wf-compact .wf-stats,.wf-compact .wf-box{margin-block:8px}
  .wf-compact .wf-bar{min-height:26px}
  .wf-compact .wf .weekly-run .weekly-bars{height:58px;margin-block:10px 18px}
  .wf-compact .wf .weekly-recap-list{margin-top:7px}
  .wf-compact .wf .weekly-recap-list .weekly-card{padding:7px 9px}
  .wf-compact .weekly-path-scores article{padding:5px}
  .weekly-print-sheet .wf-edition .weekly-draft.expanded-board .weekly-draft-grid :is(th,td){padding:6px}
  .weekly-print-sheet .wf-edition .wf-compact .weekly-draft.expanded-board .weekly-draft-grid :is(th,td){padding:1px 3px}
  .weekly-print-sheet .wf-compact .weekly-draft .weekly-draft-grid td small{display:inline;margin:0 4px 0 0}
  .weekly-print-sheet .wf-compact .weekly-draft .weekly-draft-grid td strong{display:inline}
  .wf-edition .wf-compact .wf-legend{margin-top:6px;row-gap:2px}
  .weekly-print-sheet .wf-compact .weekly-draft .weekly-draft-grid{margin:0;border-spacing:2px}
  .weekly-print-sheet .wf-compact .weekly-draft .weekly-draft-band{margin-top:3px}
  .weekly-print-sheet .wf-compact .weekly-draft .weekly-note{margin:3px 0}
  .weekly-print-sheet .wf-compact .weekly-draft .weekly-desk-note{margin-top:3px;padding-block:4px}
  .weekly-print-sheet .wf-compact .weekly-draft .weekly-draft-grid td{line-height:1.08}
  .weekly-print-sheet .wf-compact .weekly-offseason .weekly-card{padding:7px 10px}
  .weekly-print-sheet .wf-compact .weekly-offseason .weekly-recap-list{gap:6px;margin-top:6px}


  @page weekly-edition{size:480pt 720pt;margin:0}
  html:has(body.weekly-print-active),body.weekly-print-active{background:#f6f2e8!important;margin:0!important;padding:0!important;height:auto!important;overflow:visible!important}
  body.weekly-print-active > :not(.weekly-print-sheet){display:none!important}
  .weekly-print-sheet{display:block!important;width:100%;max-width:480pt;margin:0!important;padding:0!important;page:weekly-edition;color-scheme:light}
  .weekly-print-sheet .weekly-edition{width:100%;font:9.7pt/1.32 system-ui,sans-serif;overflow:visible;border-radius:0;print-color-adjust:exact;-webkit-print-color-adjust:exact}
  .weekly-print-sheet .weekly-pulse{min-width:0!important}
  /* Safari can reserve room for its print headers/footers even on a named sheet.
     Let each section use its content height: a full-sheet flex minimum can
     fragment just the running footer onto a second page. */
  .weekly-print-sheet .weekly-page{display:flow-root;background:var(--paper);min-width:0}
  .weekly-print-sheet .weekly-page:not(:last-child){page-break-after:always;break-after:page}
  .weekly-running-head,.weekly-running-foot{display:flex;justify-content:space-between;gap:8pt;margin:0 26pt;padding:7pt 0;font:750 7pt system-ui,sans-serif;letter-spacing:.055em;text-transform:uppercase;color:var(--dim)}
  .weekly-running-head{margin-top:11pt;color:var(--green);border-bottom:1px solid #67917e}
  .weekly-running-foot{break-inside:avoid;margin-top:7pt;border-top:1px solid var(--rule);margin-bottom:11pt;padding:6pt 0}
  .weekly-section{padding:12pt 26pt 16pt;border-bottom:0}
  .weekly-section h3{font-size:29pt;line-height:1.03;break-after:avoid;margin:4pt 0 7pt}
  .weekly-section h4{font-size:11.5pt;line-height:1.15}
  .weekly-print-sheet .weekly-draft{font-size:8.6pt;line-height:1.23}
  .weekly-print-sheet .weekly-draft-wide{display:block}
  .weekly-print-sheet .weekly-draft-mobile{display:none}
  .weekly-print-sheet .weekly-draft-grid{border-spacing:3px;margin-bottom:6px}
  .weekly-print-sheet .weekly-draft-grid :is(th,td){padding:4px 5px}
  .weekly-print-sheet .weekly-draft.expanded-board .weekly-draft-grid :is(th,td){padding:2px 5px}
  .weekly-print-sheet .weekly-draft.expanded-board .weekly-draft-grid{border-spacing:3px 2px;margin-block:2px}
  .weekly-print-sheet .weekly-draft.expanded-board .weekly-desk-note{margin-top:5pt;padding-block:5pt}
  .weekly-print-sheet .weekly-draft .weekly-desk-note{margin-top:8pt;padding:6pt 8pt}
  .weekly-print-sheet .weekly-offseason .weekly-card{min-height:0;padding:7pt 9pt}
  .weekly-print-sheet .weekly-offseason .weekly-recap-list{gap:6pt}
  /* The opener carries more live copy than the regular template. Keep its print
     type and rails fixed; make room with columns and spacing instead of zoom. */
  .weekly-print-sheet [data-weekly-ranking-phase="final"] .weekly-cover{padding-block:15pt 9pt}
  .weekly-print-sheet [data-weekly-ranking-phase="final"] .weekly-cover h2{font-size:42pt;margin-block:7pt 9pt}
  .weekly-print-sheet [data-weekly-ranking-phase="final"] .weekly-cover h3{font-size:26pt;padding-top:7pt}
  .weekly-print-sheet [data-weekly-ranking-phase="final"] .weekly-bracket-cover{margin-block:6pt;gap:4px}
  .weekly-print-sheet [data-weekly-ranking-phase="final"] .weekly-bracket-cover span{padding:2px 6px}
  .weekly-print-sheet [data-weekly-ranking-phase="final"] .weekly-lead{padding-top:10pt}
  .weekly-print-sheet [data-weekly-ranking-phase="final"] .weekly-stories{margin-block:4pt 7pt}
  .weekly-print-sheet [data-weekly-ranking-phase="final"] .weekly-story{padding-block:4pt}
  .weekly-print-sheet [data-weekly-ranking-phase="final"] .weekly-order-row{padding-block:3pt}
  .weekly-print-sheet [data-weekly-ranking-phase="final"] .weekly-game-recap > .weekly-recap-list,
  .weekly-print-sheet .weekly-offseason > .weekly-recap-list{
    grid-template-columns:repeat(2,minmax(0,1fr));gap:8pt;align-items:stretch
  }
  .weekly-print-sheet [data-weekly-ranking-phase="final"] .weekly-game-recap .weekly-card{
    min-height:119pt;padding:9pt 10pt;overflow-wrap:anywhere
  }
  .weekly-print-sheet .weekly-offseason .weekly-card{
    min-height:102pt;padding:10pt 11pt;border-top:2px solid #67917e;overflow-wrap:anywhere
  }
  .weekly-print-sheet [data-weekly-ranking-phase="final"] .weekly-offseason .weekly-card{
    min-height:146pt;padding:13pt 12pt;font-size:10.5pt;line-height:1.4
  }
  .weekly-print-sheet .weekly-offseason .weekly-card h4{font:700 15pt/1.15 Georgia,serif}
  .weekly-print-sheet .weekly-offseason .weekly-card .weekly-kicker{font-size:7.4pt;margin:5pt 0 6pt;color:var(--dim)}

  .weekly-print-sheet .weekly-exits > .weekly-recap-list{grid-template-columns:minmax(0,1fr);gap:12pt}
  .weekly-print-sheet .weekly-exits .weekly-card{padding:12pt 14pt;font-size:10.5pt;line-height:1.38}
  .weekly-print-sheet .weekly-exits .weekly-card h4{font-size:19pt}
  .weekly-print-sheet .weekly-exit-plan{display:grid;grid-template-columns:minmax(0,1.5fr) minmax(0,1fr);align-items:center;gap:12pt}
  .weekly-print-sheet .weekly-exit-plan .weekly-draft-hand{margin-top:0}
  .weekly-print-sheet .weekly-briefs .weekly-card{font-size:9.6pt;line-height:1.32;padding:9pt 10pt}
  .weekly-print-sheet .weekly-briefs .weekly-draft-hand{padding:5pt 7pt}
  .weekly-print-sheet .weekly-briefs .weekly-draft-hand div{line-height:1.4}
  .weekly-print-sheet .weekly-briefs .weekly-card h4{font-size:14pt}
  .weekly-kicker{font-size:8.2pt;letter-spacing:.09em}
  .weekly-print{display:none}.weekly-card,.weekly-story,.weekly-pulse-row,.weekly-schedule-row{break-inside:avoid}
  .weekly-cover{padding:19pt 26pt 14pt;break-inside:avoid}
  .weekly-cover h2{font-size:48pt;line-height:.87;margin:11pt 0 12pt}
  .weekly-cover h3{font-size:31pt;line-height:1.02;text-wrap:balance;max-width:340pt}
  .weekly-cover .weekly-date{text-align:right;font-size:8pt}
  .weekly-lead>h3{display:none}.weekly-lead{padding-top:16pt}.weekly-lead>.weekly-intro{font-size:11pt}
  .weekly-stories{margin:11pt 0 12pt}.weekly-story{padding:6pt 0;grid-template-columns:88pt minmax(0,1fr)}.weekly-story p{font-size:9.7pt}
  .weekly-order{gap:0 16pt;margin-top:6pt}.weekly-order-row{padding:4pt 0;font-size:8.5pt}
  .weekly-profile-list{gap:0;margin-top:10pt}
  .weekly-profile{padding:6pt 0;min-height:78pt;grid-template-columns:minmax(0,2.25fr) minmax(85pt,1fr);gap:10pt}
  .weekly-profile .weekly-card-head>strong{flex:none;font-size:8.1pt}
  .weekly-profile-detail{font-size:9pt;line-height:1.31}.weekly-stats{font-size:7.55pt;margin-top:4pt;gap:2pt 6pt}
  .weekly-trend-side>strong{font-size:13pt}.weekly-trend-side>small{font-size:6.8pt}
  .weekly-landscape{gap:9pt 16pt;margin:12pt 0 10pt}
  .weekly-landscape li{grid-template-columns:2ch minmax(0,1fr) auto;min-height:15.4pt;padding:2pt 0;font-size:8.4pt}
  .weekly-landscape h4{padding-bottom:4pt;border-bottom:1pt solid #67917e}
  .weekly-schedule-row{padding:2.6pt 0;font-size:8.6pt}
  .weekly-pulse{font-size:8.8pt;margin-top:14pt}
  .weekly-pulse :is(th,td){padding:6pt 4pt}
  .weekly-pulse thead{color:var(--green)}
  .weekly-pulse thead th{border-bottom-color:#67917e}
  .weekly-pulse thead th:first-child{width:30%}
  .weekly-pulse-number{width:12%}
  .weekly-pulse .weekly-pulse-playoff{width:auto;padding-inline-start:7pt;border-inline-start:1px solid var(--rule)}
  .weekly-recap-list,.weekly-game-list{margin-top:11pt;gap:8pt}
  .weekly-recap-list .weekly-card{padding:8pt 10pt}
  .weekly-final{margin:4pt 0;gap:1pt 8pt}
  .weekly-recap-list:not(.weekly-hardware) .weekly-card:not(.weekly-route){min-height:73pt}
  .weekly-recap-take{font-size:8.7pt;line-height:1.3}
  .weekly-hardware{gap:11pt}
  .weekly-hardware .weekly-card{padding:13pt 16pt;min-height:133pt;border-left:3pt solid #b0774a}
  .weekly-hardware .weekly-card h4{font:700 18pt/1.16 Georgia,serif;margin:4pt 0 6pt}
  .weekly-hardware .weekly-card .weekly-chart-source{margin-top:10pt;padding-top:7pt;border-top:1px solid var(--rule)}
  .weekly-award-signal strong{font-size:24pt}
  .weekly-game-list .weekly-card{padding:9pt 11pt;min-height:205pt}
  .weekly-game-list .weekly-card.weekly-no-odds{min-height:0}
  .weekly-postseason-matchups .weekly-game-list{gap:6pt;margin-top:7pt}
  .weekly-postseason-matchups .weekly-game-list .weekly-card{min-height:0;padding:7pt 9pt}
  .weekly-postseason-matchups .weekly-distribution img{height:60pt}
  .weekly-postseason-matchups .weekly-bracket-path article{font-size:8.7pt;line-height:1.15}
  .weekly-postseason-matchups .weekly-bracket-path .weekly-bracket-pair{padding-top:3px;margin-top:4px}
  .weekly-print-sheet .weekly-postseason-matchups{padding-block:8pt 10pt}
  .weekly-print-sheet .weekly-postseason-matchups .weekly-bracket-path{margin-bottom:6pt}
  .weekly-print-sheet .weekly-postseason-matchups .weekly-game-list{gap:5pt;margin-top:5pt}
  .weekly-print-sheet .weekly-postseason-matchups .weekly-game-list .weekly-card{padding:5pt 8pt}
  .weekly-print-sheet .weekly-postseason-matchups .weekly-distribution{margin:4pt 0 1pt}
  .weekly-print-sheet .weekly-postseason-matchups .weekly-distribution img{height:48pt}
  .weekly-print-sheet .weekly-postseason-matchups .weekly-curve-key{margin:2pt 0}
  .weekly-print-sheet .weekly-postseason-matchups .weekly-game{margin:2pt 0}
  .weekly-print-sheet .weekly-postseason-matchups :is(.weekly-matchup-note,.weekly-matchup-detail){margin-top:2pt}

  .weekly-game{margin:4pt 0}.weekly-game .weekly-score{font-size:14pt}
  .weekly-distribution{margin-top:6pt}.weekly-distribution img{height:82pt;max-height:none;object-fit:fill}
  .weekly-curve-key{margin:3pt 0}.weekly-edition .weekly-matchup-note,.weekly-edition .weekly-matchup-detail{margin-top:4pt;font-size:8.5pt}
  .weekly-recap-list .weekly-route{min-height:76pt;padding:9pt 12pt;border-left-width:3pt}
  .weekly-route h4{margin:1pt 0 3pt}.weekly-route .weekly-card-head>strong{font:700 17pt/1 Georgia,serif;color:#166c5b}
  .weekly-route p{font-size:9.4pt}
  .weekly-long-shot{break-inside:avoid;padding:15pt 15pt;margin-top:13pt;min-height:212pt}
  .weekly-long-shot h4{font:700 20pt/1.15 Georgia,serif;margin:4pt 0 5pt}
  .weekly-long-shot p{font-size:9.5pt;line-height:1.34}
  .weekly-long-shot .weekly-kicker{font-size:8.3pt}
  .weekly-long-shot .weekly-shot-accent strong{font-size:27pt}
  .weekly-print-sheet .wf-edition .wf-front{position:relative;isolation:isolate;background:#0b322d;color:#fff9e9}
  .wf-front .wf-field{display:block;position:absolute;inset:0;width:100%;height:100%;opacity:.62}
  .wf-front .weekly-cover,.wf-front .wf-index,.wf-front .weekly-running-foot{position:relative;background:transparent}
  .wf-front .weekly-running-foot{margin:0 62px 30px;color:#edce98;border-color:#907645}
  .wf-front .weekly-cover{padding:51px 47px 10px}
  .wf-front .wf-duel{align-items:start}
  .wf-front .wf-duel strong{min-height:2.2em;display:flex;justify-content:center;align-items:center}
  .wf-front .weekly-cover h2{font-size:84px;line-height:.87;margin:23px auto 31px}
  .wf-front .weekly-cover h3{font-size:49px;line-height:.99;margin:26px auto 14px;padding-top:22px}
  .wf-front .wf-index{margin:12px 48px 0;padding:14px 0;border-top:1px solid #a98d59}
  .wf-front .wf-deck{font-size:19px;line-height:1.26}
  .wf-front .weekly-cover .weekly-date{margin-top:16px}
  .wf-front .wf-index .wf-pair{font-size:13px;margin-top:6px}
  .wf-edition .wf-feature{padding-top:0}
  .wf-feature .wf-profile{padding-top:0}
  .wf-feature .wf-banner{margin:0 -26pt 13px;padding:28px 26pt 22px}
  .wf-feature .wf-banner h3{margin:6px 0 3px;font-size:33px}
  .wf-compact.wf-feature .wf-line{padding-block:10px}
  .wf-feature .wf-banner h4{font:italic bold 25px/1.1 Georgia,serif}
  .wf-feature .wf-banner .wf-badge{font-size:25px}
  .wf-edition .wf-match .wf-bar{min-height:20px}
  .wf-match .wf-bar i{height:9px}
  .wf-match .wf-odds strong{display:inline;margin-right:6px;font-size:37px}
  .wf-match .wf-odds>div{padding:12px 15px 9px}
  .wf-match .wf-names{margin:5px 0}
  .wf-match .wf-box,.wf-profile .wf-box{padding:11px 13px;margin-top:9px}
  .wf-match .wf-total{margin:7px 0;padding:6px 12px}
  .wf-match .wf-players{font-size:12px;line-height:1.24}
  .wf-match>.weekly-kicker:not(:first-child){margin:12px 0 5px}
  .wf-edition .weekly-entrant>span,.wf-edition .wf-road b{text-wrap:balance}
  .wf-edition .wf.weekly-game-recap{font-size:14.5px;line-height:1.36}
  .wf.weekly-game-recap .weekly-path-scores article{font-size:12px}
  .wf-edition .wf-award h4{font-size:19px}
  .wf-edition .wf-legend{display:grid;grid-template-columns:repeat(3,1fr);gap:5px 10px;font-size:11px;margin-top:12px}
  .wf-legend b{color:#17594d}
  .weekly-print-sheet .wf-edition .weekly-draft-grid td strong{font-size:13px}
  .weekly-print-sheet .wf-edition .weekly-draft-grid th{font-size:12px}
  .wf-edition .weekly-draft .weekly-desk-note{font-size:14px}
  .wf-compact.wf-front .weekly-cover h2{font-size:68px;margin:16px auto}
  .wf-compact.wf-front .weekly-cover h3{font-size:39px;margin:15px auto;padding-top:12px}
  .wf-compact.wf-front .wf-deck{font-size:17px}
  .wf-compact.wf-feature .wf-banner{padding-block:14px}
  .wf-compact.wf-feature .wf-banner h3{font-size:29px}
  .wf-compact .wf-report,.wf-compact .wf-award{padding:9px;font-size:14px}
  .wf-compact .wf-match .wf-players{padding-bottom:2px}
  .wf-compact .wf-match .wf-bar{margin-top:0}
`;
const weeklyDisplayStyle = weeklyReportStyle + weeklyScreenOnlyStyle + "\n@media print{"+weeklyPrintLayoutStyle+"}";

function weeklyChartImage(width, height, label, draw) {
  const canvas = document.createElement('canvas');
  const resolution = 3;
  canvas.width = width * resolution;
  canvas.height = height * resolution;
  const context = canvas.getContext('2d');
  if (!context) return '';
  context.scale(resolution, resolution);
  draw(context);
  return `<img src="${canvas.toDataURL()}" width="${width}" height="${height}" alt="${reportEsc(label)}">`;
}

function weeklyScoreTrend(history, through, floor, ceiling) {
  if (!history.length) return '';
  const width = 232, height = 44;
  const x = week => 4 + (week - 1) / Math.max(1, through - 1) * (width - 8);
  const y = points => height - 4 - (points - floor) / (ceiling - floor) * (height - 8);
  const alt = history.map(game => `Week ${game.week}, ${game.points.toFixed(2)} points`).join('. ');
  const image = weeklyChartImage(width, height, alt, context => {
    context.strokeStyle = '#c9cfc3';
    context.beginPath();
    context.moveTo(4, height - 4);
    context.lineTo(width - 4, height - 4);
    context.stroke();
    context.strokeStyle = '#166c5b';
    context.lineWidth = 1.7;
    context.beginPath();
    let previous = 0;
    for (const game of history) {
      if (previous && game.week === previous + 1) context.lineTo(x(game.week), y(game.points));
      else context.moveTo(x(game.week), y(game.points));
      previous = game.week;
    }
    context.stroke();
    context.fillStyle = '#166c5b';
    for (const game of history) {
      context.beginPath();
      context.arc(x(game.week), y(game.points), 1.9, 0, Math.PI * 2);
      context.fill();
    }
  });
  return `<figure class="weekly-trend">${image}<figcaption class="weekly-axis"><span>W1</span><span>W${through}</span></figcaption></figure>`;
}

function weeklyScoringCurves(a, b, limit, nameA, nameB) {
  if (!a?.stddev || !b?.stddev) return '';
  const width = 460, height = 112, baseline = height - 2;
  const x = points => width * points / limit;
  const density = (side, points) => Math.exp(-.5 * ((points - side.mean) / side.stddev) ** 2) / side.stddev;
  const y = value => baseline - value * Math.min(a.stddev,b.stddev) * (baseline - 8);
  const samples = Array.from({length: 181}, (_,i) => i * limit / 180);
  const ticks = Array.from({length: 6}, (_,i) => i * limit / 5);
  const alt = `Projected scoring distributions. ${nameA} averages ${a.mean.toFixed(1)} points, with 80% from ${a.low.toFixed(0)} to ${a.high.toFixed(0)}. ${nameB} averages ${b.mean.toFixed(1)}, with 80% from ${b.low.toFixed(0)} to ${b.high.toFixed(0)}.`;
  const image = weeklyChartImage(width, height, alt, context => {
    context.strokeStyle = '#dce0d7';
    context.lineWidth = 1;
    for (const tick of ticks) {
      context.beginPath();
      context.moveTo(x(tick), 0);
      context.lineTo(x(tick), baseline);
      context.stroke();
    }
    for (const fraction of [0, .25, .5, .75, 1]) {
      context.beginPath();
      context.moveTo(0, baseline * fraction);
      context.lineTo(width, baseline * fraction);
      context.stroke();
    }
    context.beginPath();
    context.moveTo(0, baseline);
    for (const points of samples) context.lineTo(x(points),y(Math.min(density(a,points),density(b,points))));
    context.lineTo(width, baseline);
    context.closePath();
    context.fillStyle = '#abb4ae';
    context.fill();
    for (const [side,color] of [[a,'#166c5b'],[b,'#a45231']]) {
      context.strokeStyle = color;
      context.lineWidth = 2.3;
      context.beginPath();
      context.moveTo(0,y(density(side,0)));
      for (const points of samples.slice(1)) context.lineTo(x(points),y(density(side,points)));
      context.stroke();
      context.lineWidth = 1.2;
      context.setLineDash([4,4]);
      context.beginPath();
      context.moveTo(x(side.mean),0);
      context.lineTo(x(side.mean),baseline);
      context.stroke();
      context.setLineDash([]);
    }
  });
  return `<figure class="weekly-distribution">${image}<figcaption class="weekly-axis">${ticks.map(tick=>`<span>${tick}</span>`).join('')}</figcaption>
    <div class="weekly-curve-key"><span>Scoring overlap</span><span>Projected mean</span></div></figure>`;
}

function weeklyPageGroups(items, perPage) {
  return Array.from({length:Math.ceil(items.length/perPage)}, (_,index)=>items.slice(index*perPage,(index+1)*perPage));
}

function weeklyPlayoffRankTake(team, issue) {
  const last = team.history.at(-1);
  if (!last || issue.missing_weeks.length) return '';
  const moved = Number.isInteger(issue.rank_comparison_week) && Number.isInteger(team.rank_delta);
  const rival = moved && team.rank_explanation
    ? issue.teams.find(t=>t.id===team.rank_explanation.rival) : null;
  const lead = !team.rank ? 'The rankings are not available this week.'
    : moved && team.rank_delta > 0 ? rival ? `They pass ${rival.name} for No. ${team.rank}.` : `They climb to No. ${team.rank}.`
    : moved && team.rank_delta < 0 ? rival ? `${rival.name} passes them, dropping them to No. ${team.rank}.` : `They slip to No. ${team.rank}.`
    : moved ? rival && team.rank_explanation.after > 0 ? `Still No. ${team.rank}, ahead of ${rival.name}.` : `They hold at No. ${team.rank}.`
    : team.rank === 1 ? 'They set the pace at No. 1.' : `They check in at No. ${team.rank}.`;
  const factor = rival ? team.rank_explanation.component : null;
  if (rival && team.rank_delta) {
    const sign = Math.sign(team.rank_delta);
    const directional = (a,b) => Number.isFinite(a) && Number.isFinite(b) && (a-b)*sign > .05;
    const points = value => reportNum(value,1);
    if (factor==='projection' && directional(team.preview_mean,rival.preview_mean)) {
      const priorGap = team.rank_explanation.prior_projection_gap;
      return Number.isFinite(priorGap) && priorGap*sign < -.05
        ? `${lead} Last week’s projections ${sign>0?'favored '+rival.name:'favored them'}; this week it’s ${points(team.preview_mean)} to ${points(rival.preview_mean)} fantasy points ${sign>0?'in their favor':'in '+rival.name+'’s favor'}.`
        : `${lead} The Week ${issue.preview_week} lineup projections put them at ${points(team.preview_mean)} fantasy points to ${rival.name}’s ${points(rival.preview_mean)}.`;
    }
    if (factor==='recent_form' && team.recent_opportunities && team.recent_opportunities===rival.recent_opportunities
        && directional(team.recent_credit,rival.recent_credit)) {
      return `${lead} Over the last three regular-season weeks, their scores beat ${reportPct(team.recent_credit/team.recent_opportunities,0)} of the field, compared with ${reportPct(rival.recent_credit/rival.recent_opportunities,0)} for ${rival.name}.`;
    }
    if (factor==='season_form' && directional(team.all_play,rival.all_play)) {
      return `${lead} Their regular-season scores would have beaten ${reportPct(team.all_play,0)} of opposing lineups, compared with ${reportPct(rival.all_play,0)} for ${rival.name}.`;
    }
    if (factor==='record' && team.record && rival.record && directional(team.record[0],rival.record[0])) {
      return `${lead} They finished the regular season with ${team.record[0]} wins to ${rival.name}’s ${rival.record[0]}.`;
    }
  }
  // The prior issue may have ranks but no underlying scores. Describe the
  // football evidence without passing off a game result as a proven cause.
  const roundGame = issue.playoff.last_round_label ? issue.recap.find(g=>g.a===team.id||g.b===team.id) : null;
  if (roundGame) {
    const other=issue.teams.find(t=>t.id===(roundGame.a===team.id?roundGame.b:roundGame.a));
    const own=roundGame.a===team.id?roundGame.a_points:roundGame.b_points;
    const theirs=roundGame.a===team.id?roundGame.b_points:roundGame.a_points;
    if (other && Number.isFinite(own) && Number.isFinite(theirs) && own!==theirs) {
      return `${lead} They ${own>theirs?'beat':'lost to'} ${other.name} by ${reportNum(Math.abs(own-theirs),2)} in ${issue.playoff.last_round_label.toLowerCase()} play.`;
    }
  }
  const previous = team.history.at(-2);
  const pts = reportNum(last.points,2);
  const week = `Week ${last.week}`;
  const peers = issue.teams.map(t=>t.history.at(-1)).filter(t=>t?.week===last.week);
  const best = peers.every(t=>t.points<=last.points), worst = peers.every(t=>t.points>=last.points);
  const rivalLast = rival?.history.at(-1);
  const relative = !team.rank_delta && rivalLast?.week===last.week && Math.abs(last.points-rivalLast.points)>=10
    ? `They ${last.points>rivalLast.points?'outscored':'trailed'} ${rival.name} by ${reportNum(Math.abs(last.points-rivalLast.points),1)} in ${week}.` : null;
  const detail = best && !worst ? `Their ${pts} led the league in ${week}.`
    : worst && !best ? `Their ${pts} was the league’s lowest score in ${week}.`
    : relative || (previous && Math.abs(last.points-previous.points)>=20
      ? `Their score went from ${reportNum(previous.points,2)} to ${pts} in ${week}.`
    : last.result==='W' && last.credit < (peers.length-1)/2
      ? `They won in ${week} despite scoring below the middle of the league.`
    : last.result==='L' && last.credit > (peers.length-1)/2
      ? `They lost in ${week} despite beating most of the league on points.`
    : `They scored ${pts} in a ${week} ${last.result==='W'?'win':last.result==='L'?'loss':'tie'} against ${last.opponent}.`);
  return `${lead} ${detail}`;
}

function weeklyTeamTake(team, issue, form, scoringLeader, strongestProjection, leaguePPG) {
  const last = team.history.at(-1), previous = team.history.at(-2);
  const pts = value => reportNum(value,2);
  if (!last || last.week !== issue.recap_week || issue.missing_weeks.length) return null;
  const odds = reportPct(team.playoff_odds,1);
  const record = team.record.join('-');
  const recent = `${team.recent_credit} of ${team.recent_opportunities} recent all-play wins`;
  const peak = team.history.reduce((a,b) => a.points >= b.points ? a : b);
  if (team === scoringLeader && previous && team.history.slice(0,-1).every(game => game.points > last.points)) {
    return [`From ${pts(peak.points)} in Week ${peak.week} to ${pts(last.points)} last week. They still lead the league at ${reportNum(team.points_per_game)} PPG.`, 'drop'];
  }
  if (form.slice(0,2).includes(team) && team.recent_credit / team.recent_opportunities >= .65) {
    if (team.rank === 1 && previous) {
      return [`${team.name} lead the rankings after back-to-back scores of ${reportNum(previous.points)} and ${reportNum(last.points)}. They took ${team.recent_credit} of ${team.recent_opportunities} available all-play wins over the last three weeks.`, null];
    }
    const recentHigh = team.history.slice(-3).reduce((best,game)=>game.points>best.points?game:best);
    return [`Week ${recentHigh.week}’s ${pts(recentHigh.points)} was the loud one. The better argument is ${recent}, even at ${record}.`, null];
  }
  if (team === strongestProjection) {
    const result = last.result === 'W' ? 'They banked a win with' : 'They scored';
    const cue = last.result==='W' ? last.points+10<team.points_per_game?'grind':'wins' : null;
    return [`${result} ${pts(last.points)} last week. Now they bring the highest Week ${issue.preview_week} projection at ${reportNum(team.preview_mean)}.`, cue];
  }
  if (team.rank === 1) {
    return [`They lead the power rankings at ${reportNum(team.power_rating)} after scoring ${pts(last.points)} last week.`, null];
  }
  if (team.playoff_odds >= .2 && team.playoff_odds <= .8 && previous) {
    const swing = last.points - previous.points;
    if (swing <= -20 && last.points < leaguePPG * .75) {
      return [`Last week’s ${pts(last.points)} wouldn’t travel far in a playoff game. There’s still a ${odds} chance to get there.`, null];
    }
    if (swing <= -20 && team.schedule_effect < -.75) {
      return [`The schedule has been rough enough. After scoring ${pts(last.points)} last week, they’re at ${odds} to make the playoffs.`, null];
    }
    const lead = swing <= -20 ? `From ${pts(previous.points)} to ${pts(last.points)} in a week. Which lineup shows up next?`
      : swing >= 20 ? `${pts(last.points)} last week gave them something to build on.`
      : `At ${record}, there’s little room left for an off week.`;
    return [`${lead} They’re at ${odds} to make the playoffs.`, null];
  }
  if (team.playoff_odds != null && team.playoff_odds < .05 && previous &&
      Math.min(previous.points,last.points) >= team.points_per_game + 10) {
    return [`Back-to-back scores of ${pts(previous.points)} and ${pts(last.points)}. Their playoff odds are ${odds}, but this form travels.`, 'spoiler'];
  }
  if (team.recent_opportunities && team.recent_credit / team.recent_opportunities <= .15) {
    return [`Just ${recent}. At ${record}, a good Sunday would be a story of its own.`, null];
  }
  if (last.result === 'W' && previous && last.points - previous.points >= 20) {
    const slump = team.history.slice(-3,-1);
    if (slump.length === 2 && slump.every(game=>game.points < leaguePPG * .8)) {
      return [`Two games under ${Math.ceil(Math.max(...slump.map(game=>game.points))/5)*5}, then ${pts(last.points)} and a win. That’s a rough fortnight with a decent ending.`, null];
    }
    return [`After ${pts(previous.points)} the week before, they won with ${pts(last.points)}. The season record is ${record}.`, 'bounce'];
  }
  if (previous && Math.max(previous.points,last.points) < leaguePPG*.76) {
    return [`Two straight weeks under ${Math.ceil(Math.max(previous.points,last.points)/5)*5} points. That’s a tough way to improve on ${record}.`, 'cold'];
  }
  if (team.recent_opportunities && team.recent_credit / team.recent_opportunities <= .32) {
    const [wins,losses] = team.record;
    if (wins > losses) {
      return [`The ${record} record looks respectable. The last three weeks tell a different story with just ${team.recent_credit} of ${team.recent_opportunities} all-play wins.${team.playoff_odds==null?'':` Playoff odds sit at ${odds}.`}`, null];
    }
    return [`Only ${recent}. A ${pts(last.points)}-point week gives them something to ${last.points>=team.points_per_game?'build on':'bounce back from'}.`, null];
  }
  if (team.schedule_effect >= 1 && team.all_play != null) {
    const wins = team.record[0] + .5 * team.record[2];
    const neutral = reportNum(wins-team.schedule_effect);
    return [team.expected_wins != null && team.expected_wins === Math.max(...issue.teams.map(t=>t.expected_wins ?? -1))
      ? `${wins} wins are on the books and they lead the league in projected wins. Their weekly scoring would have earned about ${neutral} wins against a random schedule. Both can be true.`
      : `${wins} wins on the standings page, about ${neutral} against a random schedule. They’ve banked those wins. The power ranking still asks how well they’re scoring.`, null];
  }
  const finish = team.playoff_odds == null ? '' : ` Playoff odds sit at ${odds}.`;
  return [`A ${pts(last.points)}-point ${last.result==='W'?'win':last.result==='L'?'loss':'tie'} left them at ${record}.${finish}`, last.result==='W'?'wins':null];
}

function weeklyLineupWatch(a, b) {
  const players = [a,b].map(team => {
    const lead = team.listed_players?.[0];
    if (!lead) return '';
    const runningMate = team.listed_players.find(player=>player.position!==lead.position);
    return runningMate ? `${lead.name} and ${runningMate.name}` : lead.name;
  });
  return players.every(Boolean) ? `Lineup watch · ${players[0]} vs. ${players[1]}` : '';
}

function weeklyRecapSuperlatives(issue, recaps, teams, faceplant, scoringLeader) {
  const scores = recaps.flatMap(({game})=>[game.a_points,game.b_points]);
  const average = scores.reduce((sum,score)=>sum+score,0)/scores.length;
  const highest = Math.max(...scores);
  const wins = recaps.filter(row=>row.margin>0);
  const lowestWin = Math.min(...wins.map(row=>row.winningScore));
  const highestLoss = Math.max(...wins.map(({game})=>Math.min(game.a_points,game.b_points)));
  const closest = Math.min(...wins.map(row=>row.margin));
  const widest = Math.max(...wins.map(row=>row.margin));
  const complete = issue.missing_weeks.length===0;
  const pts = value => reportNum(value,2);
  const pct = value => reportPct(value,1);
  const nextOpponents = new Map(issue.matchups.flatMap(game=>[[game.a,teams.get(game.b)],[game.b,teams.get(game.a)]]));
  const nearCut = team => team.playoff_odds>=.2 && team.playoff_odds<=.8;
  const streak = (team, result, offset, length) => {
    const end = team.history.length-offset;
    return end>=length && team.history.slice(end-length,end).every(
      (game,i)=>game.week===issue.recap_week-offset-length+1+i && game.result===result);
  };
  const candidates = recaps.flatMap(row => {
    const homeWon = row.game.a_points>row.game.b_points;
    const w = teams.get(homeWon?row.game.a:row.game.b), l = teams.get(homeWon?row.game.b:row.game.a);
    const hi = row.winningScore, lo = Math.min(row.game.a_points,row.game.b_points), gap = row.margin;
    const wBefore = w.history.at(-2), lBefore = l.history.at(-2);
    const wLast = wBefore?.week===issue.recap_week-1 ? wBefore.points : null;
    const lLast = lBefore?.week===issue.recap_week-1 ? lBefore.points : null;
    const next = nextOpponents.get(w.id);
    const passed = scores.filter(score=>score<lo).length;
    const repeatedCover = faceplant && l===scoringLeader;
    const priorHigh = team => Math.max(...team.history.slice(0,-1).map(game=>game.points));
    const wPPG = w.points_per_game??hi, lPPG = l.points_per_game??lo;
    const winCount = w.record?.[0]??0;
    const win = gap>0;
    const rules = [
      [100,'draw','Worst draw',win && lo===highestLoss && passed>scores.length/2,
        `${l.name} outscored ${passed} teams and still drew ${hi===highest?'the one that outscored everybody':w.name}.`],
      [96,'stakes','Spoiler special',win && gap===widest && w.playoff_odds!=null && w.playoff_odds<.05 && next && nearCut(next),
        `The week’s biggest win came from ${w.name}. ${next?.name}, you’re up next.`],
      [93,'score','A win is a win',win && hi===lowestWin && hi<average,
        `${w.name} won with ${pts(hi)}, the lowest winning score of the week. The standings award no style points.`],
      [92,'margin','Photo finish',win && gap===closest && gap<1,
        `${pts(gap)} points separated these two. That’ll be a fun box score to reopen.`],
      [91,'margin','No daylight',!win,
        `Both teams finished on ${pts(hi)}. Even the scoreboard had to call it even.`],
      [89,'form','Streak stopper',win && streak(l,'W',1,4),
        `${w.name} snapped ${l.name}’s ${weeklyTrailing(l,issue.recap_week-1,"W")}-game winning streak.`],
      [88,'form','Off the schneid',win && complete && winCount===1 && issue.recap_week>=4,
        `${w.name} got win No. 1 in Week ${issue.recap_week}. The zero finally comes off the board.`],
      [87,'score','The bar is up there',win && hi===highest && hi>=average*1.35,
        `${w.name} led the slate with ${pts(hi)}. The rest of the league had quite a number to chase.`],
      [86,'stakes','Two teams, one nerve',win && nearCut(w) && nearCut(l) && gap<10,
        `${pts(gap)} points settled a game between two teams still doing playoff math.`],
      [85,'form','Back from the dead',win && streak(w,'L',1,4),
        `${w.name} broke a run of at least four losses. This one was worth reopening the app for.`],
      [84,'draw','Season best, tough luck',win && complete && l.history.length>=4 && lo>priorHigh(l),
        `${l.name} put up a season best at ${pts(lo)} and still went home with the loss.`],
      [83,'form','New high-water mark',win && complete && w.history.length>=4 && hi>priorHigh(w),
        `${w.name} saved its best score of the season for this one at ${pts(hi)}.`],
      [82,'margin','Clear the benches',win && gap===widest && gap>=average*.35,
        `${w.name} won by ${pts(gap)}, the widest gap on the slate. The suspense had the week off.`],
      [81,'stakes','Room to breathe',win && w.playoff_odds>=.9 && l.playoff_odds>=.05 && l.playoff_odds<.25,
        `${pct(w.playoff_odds)} playoff odds for ${w.name}. At ${pct(l.playoff_odds)}, there’s more scoreboard-watching ahead for ${l.name}.`],
      [80,'score','Trading punches',win && lo>=average*1.15 && gap<10,
        `Both teams cleared ${Math.floor(lo)}. It took another ${pts(gap)} points to separate them.`],
      [79,'form','The bounce-back',win && wLast!=null && hi-wLast>=35,
        `${w.name} went from ${pts(wLast)} to ${pts(hi)} in a week. Quite a different Sunday.`],
      [78,'form','Four in a row',win && streak(w,'W',0,4),
        `${w.name} has won at least four straight. The rest of the league is still waiting it out.`],
      [77,'draw','The good kind of loss',win && complete && lo>=lPPG+20,
        `${l.name} beat its season average by ${reportNum(lo-lPPG)} and still came away empty.`],
      [76,'stakes','The pace-setter',win && complete && w.rank===1 && winCount>=7 && nearCut(l),
        `${w.name} collected win No. ${winCount}. The playoff watch continues for ${l.name} at ${pct(l.playoff_odds)}.`],
      [75,'score','A Sunday grind',win && hi<=average*.85 && gap<12,
        `${pts(hi)} was enough to win. This one belongs in the standings column.`],
      [74,'margin','A game for the late window',win && gap===closest && gap<6,
        `The closest game of the week ended ${pts(gap)} points apart. Nobody needed help staying awake for it.`],
      [73,'form','Wrong kind of swing',win && !repeatedCover && lLast!=null && lLast-lo>=45,
        `${l.name} fell from ${pts(lLast)} to ${pts(lo)}. That’s quite a come-down in one week.`],
      [72,'score','The comfortable Sunday',win && hi>=average*1.25 && gap>25,
        `${w.name} put up ${pts(hi)} and gave the group chat very little suspense.`],
      [71,'form','Still knows how to win',win && complete && winCount>=2 && streak(w,'L',1,3),
        `${w.name} had dropped at least three straight. File the win and move on.`],
      [70,'stakes','One more to sweat',win && nearCut(w) && issue.regular_season_left>0 && issue.regular_season_left<=3,
        `A win in the books for ${w.name}, with playoff odds at ${pct(w.playoff_odds)} and ${issue.regular_season_left} weeks left.`],
      [69,'draw','Somebody had to draw them',win && lo>=average*1.1 && passed>=scores.length/2,
        `${l.name} outscored ${passed} teams. The schedule sent ${w.name} anyway.`],
      [68,'form','A better box score',win && lLast!=null && lo-lLast>=30,
        `${l.name} found ${reportNum(lo-lLast)} more points than last week. There’s still a loss on the receipt.`],
      [67,'score','Just enough',win && complete && hi<=wPPG-12 && gap<8,
        `${w.name} finished ${reportNum(wPPG-hi)} points below its season average and got the win anyway.`],
      [66,'form','Back on the board',win && wLast!=null && hi-wLast>=20,
        `${w.name} followed ${pts(wLast)} with ${pts(hi)} and finally got something for the effort.`],
      [65,'form','Rough stretch',win && complete && streak(l,'L',0,4),
        `${l.name} has dropped at least four straight. The next win will feel overdue.`],
      [64,'stakes','A little uncomfortable',win && nearCut(l) && issue.regular_season_left===1,
        `${l.name} heads into the final week at ${pct(l.playoff_odds)} to get in. Check the other scores, too.`],
      [63,'score','Both sides brought points',win && hi>=average*1.16 && lo>=average*1.12,
        `The combined tab came to ${pts(hi+lo)} points. Somebody still had to take the loss.`],
    ];
    return rules.filter(([, , , eligible])=>eligible).map(([priority,family,title,,take])=>({row,priority,family,title,take}));
  }).sort((a,b)=>b.priority-a.priority);

  const picks = new Map(), families = new Set();
  for (const award of candidates) {
    if (picks.size===3) break;
    if (picks.has(award.row) || families.has(award.family)) continue;
    picks.set(award.row,award);
    families.add(award.family);
  }
  return picks;
}

function weeklyRecapTakes(issue, teams, faceplant, scoringLeader) {
  const scores = issue.recap.flatMap(game=>[game.a_points,game.b_points]);
  const highest = Math.max(...scores);
  const widest = Math.max(...issue.recap.map(game=>Math.abs(game.a_points-game.b_points)));
  const complete = issue.missing_weeks.length === 0;
  const mostWins = Math.max(...issue.teams.map(team=>team.record?.[0]??0));
  const points = value => reportNum(value,2);

  const candidates = issue.recap.map(game => {
    const homeWon = game.a_points > game.b_points;
    const winner = teams.get(homeWon?game.a:game.b), loser = teams.get(homeWon?game.b:game.a);
    const winningScore = Math.max(game.a_points,game.b_points), losingScore = Math.min(game.a_points,game.b_points);
    const margin = winningScore - losingScore;
    const priorAverage = team => {
      const prior = team.history.filter(row=>row.week<issue.recap_week);
      return prior.length>=3 ? prior.reduce((sum,row)=>sum+row.points,0)/prior.length : NaN;
    };
    const below = priorAverage(loser)-losingScore;
    const above = winningScore-priorAverage(winner);
    const previousRun = weeklyTrailing(loser,issue.recap_week-1,'W');
    const upset = complete && loser.record?.[0]===mostWins && (winner.record?.[0]??mostWins)<=mostWins-2;
    const stillInIt = issue.regular_season_left>0 && issue.regular_season_left<=3 &&
      winner.playoff_odds>=.05 && winner.playoff_odds<=.85;
    const history = winner.history.filter(row=>row.week<=issue.recap_week);
    const firstWin = complete && history.length===issue.recap_week &&
      history.every((row,index)=>row.week===index+1 && (row.week===issue.recap_week ? row.result==='W' : ['L','T'].includes(row.result)));
    const run = weeklyTrailing(winner,issue.recap_week,'W');
    const leads = [];
    const offer = (cue,order,title,take,strength=margin) => leads.push({cue,order,title,take,strength});
    if (margin === 0) {
      offer('tie',6,'No daylight',`${winner.name} and ${loser.name} both got to ${points(winningScore)}. Neither gets to call it a win.`);
    } else {
      if (winningScore===highest && scores.filter(score=>score===highest).length===1) {
        offer('high',1,stillInIt?'The spoiler special':'Set the bar',stillInIt
          ? `${winner.name} picked the right week to wake up. The best score on the board kept the playoff conversation going.`
          : `Everybody had a number to chase this week. ${winner.name} put it up.`);
      }
      if (firstWin && issue.recap_week>=3) {
        offer('first-win',2,'The zero is gone',`It took ${issue.recap_week} weeks, but ${winner.name} finally got one. Their first win came at ${loser.name}’s expense.`,issue.recap_week);
      }
      for (const pitch of game.story_pitches??[]) {
        if (pitch.winner!==winner.id || pitch.loser!==loser.id || typeof pitch.player!=='string') continue;
        const tally = reportNum(pitch.points,2);
        if (pitch.cue==='trade-reunion') offer(pitch.cue,2.1,'The trade comes home',
          `${loser.name} used to have ${pitch.player} on their side. This week they had to watch those ${tally} points go up on ${winner.name}’s side of the scorecard.`,pitch.points);
        if (pitch.cue==='waiver-rescue') offer(pitch.cue,2.2,'The waiver wire gets the game ball',
          `${winner.name} didn’t have to make a trade for this one. They claimed ${pitch.player} and got ${tally} points in a win by ${reportNum(margin,2)}.`,pitch.points);
      }
      if (upset) offer('upset',3,'The standings can wait',
        `${winner.name} got win No. ${winner.record[0]} at the expense of the team with the most wins. Funny how the standings don’t spot you any points.`);
      if (previousRun>=4) offer('streak-end',4,'The streak ends here',
        `${loser.name} came in with ${previousRun} straight wins. ${winner.name} sent them home without another.`,previousRun);
      if (margin===widest) offer('runaway',5,'The shortest Sunday',
        losingScore===Math.min(...scores)
          ? `${loser.name} brought the lowest score on the slate. ${winner.name} had the least complicated win of the week.`
          : `Nobody had more room to breathe than ${winner.name}. Even their margin led the league.`);
      if (margin<8) offer('close',margin<1?6:9,margin<1?'Down to the decimal':'One play from a different story',
        `${loser.name} came within ${points(margin)} points of tying it. ${winner.name} get the same win in the standings as if it had been 40.`,-margin);
      if (faceplant && loser===scoringLeader) offer('leader-off',7,'Even the best have a floor',
        `The league’s scoring leader went quiet. ${winner.name} picked a good week to be across the field.`);
      if (complete && above>=12) offer('winner-above',8,'The wrong week to draw them',
        `${winner.name} found ${reportNum(above)} more points than they usually put up. Tough week for ${loser.name} to see them on the schedule.`,above);
      if (run>=2) offer('win-run',9,'Make that a run',
        `That’s ${run} straight for ${winner.name}. The win over ${loser.name} keeps it going.`,run);
      if (complete && below>=10) offer('loser-below',10,'Quiet where it counted',
        `${loser.name} finished about ${reportNum(below)} points short of their usual Sunday. ${winner.name} made it count.`,below);
      const tougherDraws = issue.recap.filter(other=>other!==game && other.a_points!==other.b_points &&
        Math.max(other.a_points,other.b_points)>winningScore).length;
      const beatenWinners = issue.recap.filter(other=>other!==game && other.a_points!==other.b_points &&
        Math.max(other.a_points,other.b_points)<losingScore).length;
      if (beatenWinners) offer('wrong-opponent',11,'Good score, wrong address',
        `${loser.name} outscored ${beatenWinners} of this week’s winners. Unfortunately, none of them were ${winner.name}.`,beatenWinners);
      if (tougherDraws) offer('schedule-break',12,'Right name on the schedule',
        `${winner.name} got the win with a score that was lower than ${tougherDraws} other game winners. The schedule only asks you to beat one team at a time.`,tougherDraws);
    }
    const score = points(winningScore);
    const fallback = margin===0
      ? {order:13,title:`${winner.name} and ${loser.name} split it`,take:`Both clubs got to ${score}. Neither side could turn it into a win.`}
      : {order:13,title:`${winner.name} over ${loser.name}`,take:`${winner.name} banked the win. ${loser.name} have ${points(margin)} points to think about before the next one.`};
    return {game,margin,winningScore,leads,fallback};
  });
  // Assign leads across the entire slate. A different title does not make recycled copy a different story.
  const used = new Set(), assignments = new Map();
  const choices = candidates.flatMap(row=>row.leads.map(lead=>({row,lead})))
    .sort((a,b)=>a.lead.order-b.lead.order||b.lead.strength-a.lead.strength);
  for (const {row,lead} of choices) {
    if (assignments.has(row) || used.has(lead.cue)) continue;
    assignments.set(row,lead);
    used.add(lead.cue);
  }
  const recaps = candidates.map(candidate=>{
    const {game,margin,winningScore,fallback} = candidate;
    return {game,margin,winningScore,...(assignments.get(candidate)??fallback)};
  })
    .sort((a,b)=>a.order-b.order||b.winningScore-a.winningScore);
  const awards = weeklyRecapSuperlatives(issue,recaps,teams,faceplant,scoringLeader);
  return recaps.map(row=>{
    const award = awards.get(row);
    return award ? {...row,award,superlative:true,title:award.title,take:award.take,recap:row} : row;
  });
}

function weeklyTrailing(team, end, result) {
  let length = 0;
  for (const game of [...team.history].reverse()) {
    if (game.week > end) continue;
    if (game.week !== end-length || game.result !== result) break;
    length++;
  }
  return length;
}

function weeklyMovement(team, priorWeek, showFlat=false) {
  const delta = team.rank_delta;
  if (!Number.isInteger(delta) || !Number.isInteger(priorWeek)) return '';
  const label = delta===0 ? 'Unchanged' : `${delta>0?'Up':'Down'} ${Math.abs(delta)}`;
  return `<span class="weekly-movement ${delta>0?'up':delta<0?'down':''}" aria-label="${label} since Week ${priorWeek}">${delta>0?'↑ ':delta<0?'↓ ':''}${delta?Math.abs(delta):showFlat?'No change':'—'}</span>`;
}

function weeklyGameAngle(game, teams, issue, line = () => '') {
  const identity = [game.a,game.b].sort().join(':');
  const voice = (cue, facts, fallback) => {
    const pattern = line(cue, identity);
    return pattern ? pattern.replace(/\{([a-z]+)\}/g, (_match,key)=>facts[key]??'') : fallback;
  };
  const a = teams.get(game.a), b = teams.get(game.b);
  const late = issue.regular_season_left > 0 && issue.regular_season_left <= 3;
  const bubble = [a,b].filter(t=>t.playoff_odds>=.05 && t.playoff_odds<=.85)
    .sort((x,y)=>y.playoff_odds-x.playoff_odds);
  if (late && bubble.length) {
    const team=bubble[0], other=team===a?b:a;
    if (bubble.length===1 && other.playoff_odds>=.95) {
      const teamWin = team===a ? game.a_win_estimate : game.b_win_estimate;
      const otherWin = team===a ? game.b_win_estimate : game.a_win_estimate;
      const favorite = Number.isFinite(teamWin) && Number.isFinite(otherWin) && teamWin!==otherWin
        ? (teamWin>otherWin?team:other) : null;
      const detail = favorite===team
        ? `${team.name} have the edge on Sunday and more to lose if it goes wrong. ${other.name} have room to take a loss.`
        : favorite===other
          ? `${other.name} are favored on Sunday. It’s ${team.name} who might be watching the other games by the end of it.`
          : `${team.name} have more riding on this one. ${other.name} have room to take a loss.`;
      return {weight:33+team.playoff_odds,title:'Playoff bubble',detail};
    }
    const detail = bubble.length===2 ? `${a.name} and ${b.name} both have a ticket to chase. Neither can do the other a favor.`
      : team.playoff_odds>=.5 ? `${team.name} are on the right side of the odds. ${other.name} still gets a vote.`
      : other.playoff_odds>=.9 ? `${team.name} need an opening in the race. First they have to get past ${other.name}.`
      : `${team.name} have to get past ${other.name} before the scoreboard-watching starts.`;
    return {weight:30+bubble.length*3+team.playoff_odds,title:'Playoff bubble',detail:
      bubble.length===1&&team.playoff_odds>=.5 ? voice('weekly_bubble_edge',{team:team.name,other:other.name},detail)
        : bubble.length===1&&other.playoff_odds>=.9 ? voice('weekly_bubble_hurdle',{team:team.name,other:other.name},detail)
        : detail};
  }
  const bye = [a,b].filter(t=>t.bye_odds>=.1&&t.bye_odds<=.95).sort((x,y)=>y.bye_odds-x.bye_odds)[0];
  if (late && bye) {
    const other=bye===a?b:a;
    return {weight:20+bye.bye_odds,title:'Bye watch',
      detail: other.rank===1 ? `${bye.name} are chasing a week off. The team at No. 1 is standing in the way.`
        : `${bye.name} are chasing a week off. ${other.name} can still make them work for it.`};
  }
  const aWin=game.a_win_estimate,bWin=game.b_win_estimate;
  const [favorite,other] = aWin>=bWin?[a,b]:[b,a];
  const favoriteWin = Math.max(aWin,bWin);
  if (Number.isFinite(aWin) && Number.isFinite(bWin) && favoriteWin<=.56) {
    return {weight:10+(1-favoriteWin),title:'Call it a coin flip',
      detail:favoriteWin>.5 ? `${favorite.name} have the slight edge. ${other.name} are close enough to keep this one on the big screen.`
        : `There’s no favorite here. ${a.name} and ${b.name} are close enough to keep on the big screen.`};
  }
  const hot = [a,b].find(t=>weeklyTrailing(t,issue.recap_week,'W')>=3);
  if (hot) {
    const next=hot===a?b:a;
    const run=weeklyTrailing(hot,issue.recap_week,'W');
    return {weight:9,title:'The streak is on the line',
      detail:voice('weekly_streak_on_deck',{team:hot.name,other:next.name,run},
        `${hot.name} have won ${run} straight. Next in line: ${next.name}.`)};
  }
  if ([a,b].every(t=>t.history.at(-1)?.week===issue.recap_week&&t.history.at(-1)?.result==='W')) {
    return {weight:5,title:'Looking for an encore',
      detail:`${a.name} and ${b.name} both won last week. One of them has a chance to make it two straight.`};
  }
  if (Number.isFinite(aWin) && Number.isFinite(bWin)) {
    const odds=reportPct(Math.min(aWin,bWin),0);
    return {weight:5+(1-favoriteWin),title:'The line on Sunday',
      detail:voice('weekly_paper_favorite',{team:favorite.name,other:other.name,odds},
        `${favorite.name} look better on paper. ${other.name} have a ${odds} shot at making that paper useless.`)};
  }
  const leading = [a,b].filter(t=>t.record).sort((x,y)=>y.record[0]-x.record[0]);
  return {weight:1,title:'On the schedule',detail:leading.length===2&&leading[0].record[0]>leading[1].record[0]
    ? `${leading[0].name} have more wins on the books. ${leading[1].name} get a chance to chip away at the gap.`
    : `${a.name} and ${b.name} are on the slate. The saved forecast doesn’t have a line on this one.`};
}

function weeklyLongestShot(shot, teams, pct, h) {
  if (!shot || !teams.has(shot.team) || shot.games.length<2) return '';
  const focus=teams.get(shot.team);
  const first=shot.games.find(game=>game.loser===shot.team);
  const others=shot.games.filter(game=>game!==first);
  const swing=[...others].sort((a,b)=>b.winner_points-a.winner_points)[0];
  if (!first || !swing) return '';
  const show = id => h(teams.get(id)?.name || '');
  const extra=others.filter(game=>game!==swing);
  const condition = shot.conditional_rules
    ? 'This path assumes overall record, then season points scored.'
    : 'This path runs through the season-points tiebreaker.';
  return `<aside class="weekly-long-shot"><p class="weekly-kicker">The longest shot</p>
    <h4>How ${h(focus.name)} could miss</h4>
    <p>Give ${show(first.winner)} a ${first.winner_points}–${first.loser_points} win. ${extra.length?`Give ${extra.map(game=>`${show(game.winner)} a win over ${show(game.loser)}`).join(' and ')}. `:''}That’s the easy part.</p>
    <div class="weekly-shot-accent"><strong>${swing.winner_points}</strong><p>That’s what ${show(swing.winner)} would have to put up against ${show(swing.loser)} to make this particular nightmare work.</p></div>
    <p>${shot.ahead_count} teams would finish ahead of ${h(focus.name)}. ${h(condition)}</p><p>Playoff odds: ${pct(focus.playoff_odds)}${pct(focus.playoff_odds)==='100.0%'?' (rounded)':''}.</p></aside>`;
}

function weeklyLateRace(story, teams, h, week) {
  if (!story || !teams.has(story.team)) return '';
  const n = id => h(teams.get(id)?.name??'');
  const team = n(story.team);
  if (story.cue==='clinch') {
    const opponent = n(story.game.find(id=>id!==story.team));
    if (!opponent) return '';
    const atWeek = week ? ` in Week ${week}` : '';
    const help = story.help_winner ? ` and get ${n(story.help_winner)} over ${n(story.help_loser)}${atWeek}` : '';
    const p=story.proof;
    const rail=p && Array.isArray(p.floor) ? `<div class="weekly-clinch-proof">${[
      [p.floor.slice(0,p.floor[2]?3:2).join('–'),'Worst possible finish'],
      [p.spots,'Playoff spots'],
      [p.rivals,'Rivals who could match or beat it'],
    ].map(([value,label])=>`<div><strong>${h(value)}</strong><span>${h(label)}</span></div>`).join('')}</div>` : '';
    return `<article class="weekly-card weekly-route"><p class="weekly-kicker">Two weeks left</p><h4>A ticket without the tiebreaker</h4><p>${team} can put this away a week early. Beat ${opponent}${atWeek}${help}, and no points tiebreak can keep ${team} out.</p>${rail}</article>`;
  }
  if (story.cue==='rooting-interest') {
    const rival=n(story.rival), helper=n(story.help_winner), opponent=n(story.opponent);
    if (!rival || !helper || !opponent) return '';
    return `<article class="weekly-card weekly-route"><p class="weekly-kicker">The game within the game</p><h4>Three teams have a rooting interest</h4><p>${team} have their own game against ${opponent}${week?` in Week ${week}`:''}, but they’ll be watching ${helper} against ${rival}, too. If ${team} and ${helper} both win, ${team} ${story.moves_ahead?'move ahead of':'pull even with'} ${rival} on record. If ${rival} win, they stay ahead either way.</p></article>`;
  }
  return '';
}

function weeklyRaceField(field, teams, h, weeksLeft) {
  if (!field) return '';
  const name=id=>teams.get(id)?.name??'';
  const rec=r=>r.slice(0,r[2]?3:2).join('–');
  const atWeek=week=>weeksLeft>1?` in Week ${week}`:'';
  const help=row=>row.help.length ? ` and get ${row.help.map(r=>`${name(r.winner)} over ${name(r.loser)}${atWeek(r.week)}`).join(' plus ')}` : '';
  const rowMarkup=row=>{
    const detail=row.status==='clinch_this_week'
      ? `Beat ${name(row.opponent)}${atWeek(field.week)}${help(row)}.`
      : row.status==='win_out'
        ? `Win out${help(row)}.`
        : `Beat ${name(row.opponent)}${atWeek(field.week)} to stay on pace for a ${rec(row.best_record)} finish. Could still need help or a points tiebreaker.`;
    return `<article class="weekly-race-row"><h5>${h(name(row.team))}</h5><p>${h(detail)}</p></article>`;
  };
  const section=(label,body)=>body?`<section class="weekly-race-status"><h4>${label}</h4>${body}</section>`:'';
  const group=(status,label)=>{
    const rows=field.paths.filter(row=>row.status===status).map(rowMarkup).join('');
    return section(label,rows?`<div class="weekly-race-list">${rows}</div>`:'');
  };
  const settled=(label,ids)=>section(label,ids.length?`<p>${ids.map(id=>h(name(id))).join(' · ')}</p>`:'');
  return `<div class="weekly-race-field"><p class="weekly-kicker">Playoff paths · ${field.spots} spots</p>
    ${group('clinch_this_week','Can Clinch This Week')}${group('win_out','Path on Record')}${group('in_play','Still in the Mix')}
    <div class="weekly-race-meta">${settled('Already In',field.clinched)}${settled('Already Out',field.eliminated)}</div>
    <p class="weekly-race-note">The clinch and win-out paths shown work without a points tiebreaker. Other routes can depend on points or more help.</p></div>`;
}

function weeklyDraftBoard(board, h, draftStory, finalists) {
  if (!Array.isArray(board?.rows) || !board.rows.length) return '';
  const locked = row => ['settled','official'].includes(row.status) && Number.isInteger(row.slot) && row.slot>0;
  const lockedRows = board.rows.filter(locked).sort((a,b)=>a.slot-b.slot);
  const openRows = board.rows.filter(row=>!locked(row)).sort((a,b)=>a.origin.localeCompare(b.origin));
  const known = board.rows.reduce((n,row)=>n+row.owners.filter(Boolean).length,0);
  const num = (row,round) => `${round}.${String(row.slot).padStart(2,'0')}`;
  const status = row => row.status==='conflict'?'Board conflict':row.status==='provisional'?'Awaiting confirmation':'';
  const codes=new Map();
  if(finalists){
    for(const row of board.rows){
      const parts=row.origin.toUpperCase().replace(/^THE /,'').match(/[A-Z0-9]+/g)||[];
      const base=parts.length>1?parts[0][0]+parts.at(-1).slice(0,4):parts[0]?.slice(0,6)||'T';
      let code=base, i=1;
      while([...codes.values()].includes(code))code=base.slice(0,3)+ ++i;
      codes.set(row.origin,code);
    }
    if(openRows.length===2&&openRows.every(r=>finalists.includes(r.origin)&&r.status!=='conflict')&&
       lockedRows.every((r,i)=>r.slot===i+1)&&openRows[0].owners[0]&&openRows[0].owners[0]===openRows[1].owners[0])
      draftStory=openRows[0].owners[0]+' owns both finalists’ firsts. The order is open, but the same franchise will close Round 1 with back-to-back selections.';
  }
  const legend=codes.size?`<div class="wf-legend">${[...codes].map(([name,key])=>`<div><b>${h(key)}</b>　${h(name)}</div>`).join('')}</div>`:'';
  const table = (rows,isLocked,wide) => `<table class="weekly-draft-grid" aria-label="${isLocked?'Locked picks by round':'Picks with open order by original team'}" data-locked="${isLocked}">
    <thead><tr><th scope="col" aria-label="Round">Rd</th>${rows.map(row=>`<th scope="col">${h(wide&&codes.get(row.origin)||row.origin)}${status(row)?`<small class="weekly-draft-disputed">${h(status(row))}</small>`:''}</th>`).join('')}</tr></thead>
    <tbody>${[1,2,3].map(round=>`<tr><th scope="row">Rd ${round}</th>${rows.map(row=>{
      const owner=row.owners?.[round-1], traded=Boolean(owner&&owner!==row.origin);
      return `<td data-traded="${traded}"${traded?' title="Traded pick"':''}>${isLocked?`<small data-pick-slot title="${row.status==='official'?'Official Sleeper slot':'Locked by league rule'}">${num(row,round)}</small>`:''}<strong>${h(wide&&codes.get(owner)||owner||'—')}</strong></td>`;
    }).join('')}</tr>`).join('')}</tbody></table>`;
  const split = (rows,limit,isLocked) => {
    const n = Math.ceil(rows.length/Math.ceil(rows.length/limit));
    const out=[];
    for(let i=0;i<rows.length;i+=n)out.push(table(rows.slice(i,i+n),isLocked,limit>3));
    return out.join('');
  };
  const band = (rows,isLocked) => rows.length?`<div class="weekly-draft-band"><h4>${isLocked?'Locked in':'Order open'}</h4><span>${rows.length*3} picks</span></div>
    <p class="weekly-note">${isLocked?'Read across each round in actual draft order.':'Columns show pick origin, not draft order.'}</p>
    <div class="weekly-draft-wide">${split(rows,6,isLocked)}</div><div class="weekly-draft-mobile">${split(rows,3,isLocked)}</div>`:'';
  const early = lockedRows.filter(row=>row.slot<=4);
  const focus = new Map();
  for(const row of early)if(row.owners[0])focus.set(row.owners[0],(focus.get(row.owners[0])||0)+1);
  const lead = [...focus].sort((a,b)=>b[1]-a[1])[0];
  const traded = early.find(row=>row.owners[0]&&row.owners[0]!==row.origin);
  const story = board.settlement_note ? h(board.settlement_note) : early.length===4 && lead && lead[1]>=3 ? `${lead[1]} of the first four picks belong to ${h(lead[0])}.`
    : traded ? `${h(traded.owners[0])} holds ${num(traded,1)}, originally from ${h(traded.origin)}.` : '';
  const ruleCount=lockedRows.filter(row=>row.status==='settled').length*3;
  const ruleLabel=ruleCount?` ${ruleCount} picks locked by league rule.`:'';
  const expanded = Math.ceil(lockedRows.length/6) + Math.ceil(openRows.length/6) > 2;
  return `<section class="weekly-section weekly-draft${expanded?' expanded-board':''}" data-weekly-section="The draft board"><p class="weekly-kicker">${h(board.season)} Rookie draft</p><h3>The Draft Board</h3>
    <p class="weekly-note">${known} of ${board.rows.length*3} current holders verified.${ruleLabel}</p>
    ${band(lockedRows,true)}${story?`<p class="weekly-desk-note"><strong>Board watch.</strong> ${story}</p>`:''}
    ${band(openRows,false)}${draftStory?`<p class="weekly-desk-note"><strong>Still in play.</strong> ${h(draftStory)}</p>`:''}<p class="weekly-draft-legend"><i aria-hidden="true"></i> Green tiles mark traded picks. Columns show original teams. Each cell names the current holder.</p>${legend}</section>`;
}

// A saved title simulation can be available without single-game scoring distributions.
function weeklyTitleRace(issue, teams) {
  const race = issue.playoff?.title_race;
  if (!race) return '';
  const field = issue.matchups.flatMap(game=>[teams.get(game.a),teams.get(game.b)]);
  if (!field.length || !field.every(t=>Number.isFinite(t?.title_odds))) return '';
  field.sort((a,b)=>b.title_odds-a.title_odds);
  let caption = `${race.simulations.toLocaleString('en-US')} championship simulations`;
  if (issue.playoff.last_round_label==='Opening round' && issue.playoff.round_label==='Semifinals') {
    const through = new Set(issue.recap.map(g=>g.a_points>g.b_points?g.a:g.b));
    const survivors = field.filter(team=>through.has(team.id));
    if (survivors.length===2 && field.length===4) {
      // Each run has a single champion. The two title events are mutually exclusive.
      const share = survivors.reduce((sum,t)=>sum+t.title_odds,0);
      caption = `An opening-round winner takes the title in ${reportPct(share,1)} of ${race.simulations.toLocaleString('en-US')} simulations.`;
    }
  }
  return `<aside class="weekly-title-race"><p class="weekly-kicker">${race.provisional?'Provisional · ':''}Chance to win the championship</p>
    <div class="weekly-title-band" aria-hidden="true">${field.map(t=>`<i style="width:${100*t.title_odds}%"></i>`).join('')}</div>
    <div class="weekly-title-key">${field.map(t=>`<div><span>${reportEsc(t.name)}</span><b>${reportPct(t.title_odds,1)}</b></div>`).join('')}</div>
    <p class="weekly-chart-source">${caption}${race.provisional?' Some bench projections are missing.':''}</p></aside>`;
}

function weeklyRecord(team) {
  const [wins,losses,ties] = team.record;
  return ties?`${wins}–${losses}–${ties}`:`${wins}–${losses}`;
}

function weeklyPlayoffRecaps(issue, teams) {
  const scores = issue.recap.flatMap(g=>[g.a_points,g.b_points]);
  const field = issue.matchups.flatMap(g=>[teams.get(g.a), teams.get(g.b)]);
  const points = n=>reportNum(n,2);
  return issue.recap.map(game=>{
    const aWon = game.a_points>game.b_points;
    const winner = teams.get(aWon?game.a:game.b), loser = teams.get(aWon?game.b:game.a);
    const won = Math.max(game.a_points,game.b_points), lost = Math.min(game.a_points,game.b_points);
    const margin = won-lost;
    const champion = winner.id===issue.playoff.champion;
    const semi = issue.playoff.last_round_label==='Semifinals';
    const close = margin<6;
    const other = issue.recap.length===2 && issue.recap.find(g=>g!==game);
    const otherWinner = other && Math.max(other.a_points,other.b_points);
    const high = scores.length>2 && won===Math.max(...scores);
    const complete = !issue.missing_weeks.length && winner.history.length && loser.history.length;
    const favorite = issue.playoff.title_race && !issue.playoff.title_race.provisional && field.includes(winner) &&
      field.every(t=>t===winner || winner.title_odds>t.title_odds);
    const path = issue.playoff.rounds.flatMap(r=>r.games).filter(g=>g.winner===winner.id);
    const prize = semi?'the final':issue.playoff.round_label==='Semifinals'?'the semifinals':'the next round';
    const margins = path.map(g=>Math.abs(g.left_points-g.right_points));
    let title, take;
    if (champion) {
      title = 'Champions';
      take = `${winner.name} wins the ${issue.season} championship. ${loser.name} finishes as runner-up.`;
      if (margins.length>1) take += ` The winning margins on the way to the trophy were ${margins.slice(0,-1).map(points).join(', ')} and ${points(margins.at(-1))}.`;
    } else if (other && lost>otherWinner) {
      title = favorite && complete && winner.record[0]===winner.record[1] && winner.record[2]===0
        ? 'From .500 to title favorite':'The second-highest score goes home';
      take = `${loser.name} put up the round’s second-highest score and still lost by ${points(margin)}. `;
      if (favorite && complete && winner.record[0]<loser.record[0]) {
        take += `${winner.name} went ${weeklyRecord(winner)}, knocked out a ${weeklyRecord(loser)} team and now leads the field at ${reportPct(winner.title_odds,1)} to win it all.`;
      } else {
        take += `${winner.name} scored ${points(won)} to reach ${prize}.`;
      }
    } else if (close) {
      title = semi?'A close call in the semifinal':'A narrow escape';
      const better = loser.history.filter(g=>g.points>won).length;
      take = complete && better>loser.history.length/2
        ? `${loser.name} topped ${points(won)} in ${better} of ${loser.history.length} regular-season games. This time, ${winner.name} held on by ${points(margin)} to reach ${prize}.`
        : `${winner.name} held on by ${points(margin)} for a place in ${prize}. The title run ends here for ${loser.name}.`;
    } else if (semi) {
      title = 'A ticket to the final';
      take = `${winner.name} is one win from the title. ${loser.name} fell ${points(margin)} points short of a tie in the semifinal.`;
    } else {
      title = high?'Top score of the round':'Through to the next round';
      take = `${winner.name} knocked ${loser.name} out of the title race by ${points(margin)} points to reach ${prize}.`;
    }
    if(semi && issue.playoff.final && complete && !close && lost<=otherWinner) {
      const low=Math.min(...winner.history.map(g=>g.points));
      const prior=winner.history.filter(g=>g.points>won).length;
      title=won<low?'Below the regular-season low':prior===0?'At the top of the range':'A place in the final';
      take=won<low?`${winner.name} scored ${points(low-won)} below its regular-season low. ${loser.name} managed ${points(lost)}, leaving ${points(margin)} points between them.`:
        `${winner.name} beat ${loser.name} by ${points(margin)}. In the other semifinal, ${points(won)} would have ${won>otherWinner?'won':won===otherWinner?'tied':'fallen short'}.`;
    }
    const award = {winner,title:champion?'The title clincher':close?'The great escape':high?'Knockout of the week':'The clincher',
      signal:close?[points(margin),'point gap']:[points(won),'points'],
      take:`${winner.name} ended the title run of ${loser.name} with a ${points(margin)}-point win.`};
    if (complete) {
      const wins = winner.history.filter(g=>g.result==='W').map(g=>g.points-g.opposingPoints);
      const peak = Math.max(...loser.history.map(g=>g.points));
      const higher = winner.history.filter(g=>g.points>won).length;
      if (issue.playoff.final && won<Math.min(...winner.history.map(g=>g.points))) {
        const games=loser.history.filter(g=>g.points>won).length;
        award.title='The escape';
        award.take=`${loser.name} cleared ${points(won)} in ${games} of ${loser.history.length} regular-season games. This time the door stayed open for ${winner.name}.`;
      } else if (close && wins.length && margin<Math.min(...wins)-.005) {
        award.take = `The tightest regular-season win for ${winner.name} was ${points(Math.min(...wins))} points. With ${champion?'the trophy':'a place in '+prize} on the line, the margin shrank to ${points(margin)}.`;
      } else if (won>peak) {
        award.take = `Even the best regular-season score from ${loser.name} (${points(peak)}) would have fallen ${points(won-peak)} points short against ${winner.name}.`;
      } else if (higher===0) {
        award.take = `${winner.name} ${won===Math.max(...winner.history.map(g=>g.points))?'matched':'beat'} its regular-season high to ${champion?'win the championship':`reach ${prize}`}.`;
      } else if (path.length>1) {
        award.take = `${winner.name} has won ${path.length} playoff games. The closest call came by ${points(Math.min(...margins))} points.`;
      } else {
        award.take = `${winner.name} topped this playoff score in ${higher} of ${winner.history.length} regular-season games. This time it sent ${loser.name} home.`;
      }
    }
    return {game,margin,title,take,award,upset:complete && winner.record[0]<loser.record[0]};
  }).sort((a,b)=>Number(b.upset)-Number(a.upset) || a.margin-b.margin);
}

function weeklyPlayoffChart(issue, team) {
  if (!team.history.length) return '';
  const scores = new Map(team.history.map(g=>[g.week,g.points]));
  const rounds = issue.playoff.rounds;
  for (const round of rounds) {
    for (const game of round.games) {
      const value = game.left===team.id?game.left_points:game.right===team.id?game.right_points:null;
      if (Number.isFinite(value)) scores.set(round.week,value);
    }
  }
  const top = Math.max(50,Math.ceil(Math.max(...scores.values())/50)*50);
  const bottom = Math.min(0,Math.floor(Math.min(...scores.values())/50)*50);
  const height = value=>100*value/(top-bottom);
  const bars = Array.from({length:issue.recap_week},(_,index)=>{
    const week = index+1, points = scores.get(week);
    const bar = Number.isFinite(points) ? `<i style="height:${height(Math.abs(points))}%;bottom:${height(Math.min(points,0)-bottom)}%"></i>` : '';
    return `<div class="${week>=rounds[0].week?'post':''}">${bar}<small>${week}</small></div>`;
  }).join('');
  const alt = Array.from(scores,([week,points])=>`Week ${week}, ${reportNum(points,2)} points`).join('. ');
  return `<figure class="weekly-run"><figcaption>${reportEsc(team.name)} · Points by week</figcaption>
    <div class="weekly-bars" role="img" aria-label="${reportEsc(alt)}"><b>${top}</b><b>${bottom}</b>${bars}</div>
    <p class="weekly-chart-source">Green · Regular season　 Gold · Playoffs${scores.size<issue.recap_week?'　 Gaps · No verified game':''}</p></figure>`;
}

function weeklyScoredBracket(issue, labels, teams) {
  const h = reportEsc;
  const rounds = issue.playoff.rounds.map(round=>{
    const games = round.games.map(g=>{
      const side = (id,from,points)=>{
        const label = teams.get(id)?.name ?? (labels.has(from)?'Winner of '+labels.get(from):'TBD');
        const won = id && id===g.winner;
        return `<span class="weekly-entrant${won?' weekly-bracket-winner':''}"><span>${h(label)}</span>${Number.isFinite(points)?`<b>${reportNum(points,2)}</b>`:''}</span>`;
      };
      return `<span class="weekly-bracket-pair"><small>${h(labels.get(g.game))}</small>
        ${side(g.left,g.left_from,g.left_points)}${side(g.right,g.right_from,g.right_points)}</span>`;
    }).join('');
    return `<article class="${round.week===issue.preview_week?'upcoming':''}"><strong>W${round.week} · ${h(round.label)}</strong>${games}</article>`;
  }).join('');
  return `<div class="weekly-path-scores" aria-label="Championship path">${rounds}</div>`;
}

function weeklyPlayoffPreview(issue, teams, game) {
  const {rounds,round_label:round} = issue.playoff;
  const a = teams.get(game.a), b = teams.get(game.b);
  const semifinal = round==='Semifinals';
  const points = n=>reportNum(n,2);
  const last = rounds.find(r=>r.week===issue.playoff.last_week);
  const current = rounds.find(r=>r.week===issue.preview_week);
  const pairing = current.games.find(g=>g.left===game.a && g.right===game.b);
  if (!last) {
    const parent = pairing && rounds.flatMap(r=>r.games).find(g=>g.left_from===pairing.game || g.right_from===pairing.game);
    const waiting = parent && teams.get(parent.left_from===pairing.game?parent.right:parent.left);
    return {title:round==='Championship'?'One win from the title':'Win or go home',
      detail:waiting?`The winner faces ${waiting.name} in the next round.`:
        round==='Championship'?`The winner takes the ${issue.season} championship.`:'The loser is out of the title race.'};
  }
  const meeting = game.last_meeting;
  const rematch = meeting && (meeting.a_points===meeting.b_points ?
    `Week ${meeting.week} · Tied at ${points(meeting.a_points)}` :
    `Week ${meeting.week} · ${meeting.a_points>meeting.b_points?a.name:b.name} won ${points(Math.max(meeting.a_points,meeting.b_points))}–${points(Math.min(meeting.a_points,meeting.b_points))}`);
  const previous = last.games.filter(g=>g.winner===a.id || g.winner===b.id);
  if (previous.length===2) {
    const [tight,wide] = previous.sort((x,y)=>Math.abs(x.left_points-x.right_points)-Math.abs(y.left_points-y.right_points));
    const gap = g=>points(Math.abs(g.left_points-g.right_points));
    const final = round==='Championship';
    const title = final?(meeting?'A rematch for the trophy':'The last two standing'):semifinal?'One win from the final':'The next hurdle';
    const detail = `${teams.get(tight.winner).name} advanced by ${gap(tight)}. ${teams.get(wide.winner).name} won by ${gap(wide)}. `+
      (final?`One of them takes the ${issue.season} title this week.`:semifinal?'The winner plays for the championship.':'Only one can advance.');
    return {title,detail,rematch};
  }

  // A single feeder in the verified bracket means the other team had a bye.
  const win = previous[0];
  const survivor = teams.get(win.winner), eliminated = teams.get(win.winner===win.left?win.right:win.left);
  const rested = survivor===a?b:a;
  const score = Math.max(win.left_points,win.right_points);
  const field = issue.teams;
  const complete = !issue.missing_weeks.length && field.every(t=>t.record && t.history.length && Number.isFinite(t.points_per_game));
  if (!complete) return {title:'The bye is over',detail:`${survivor.name} eliminated ${eliminated.name} to earn a shot at ${rested.name}.`};

  const leads = (team,metric)=>field.every(t=>t===team || metric(team)>metric(t));
  const backToBack = eliminated.record[0]>=10 && rested.record[0]>=10 && last.week+1===issue.preview_week;
  const title = leads(rested,t=>t.record[0]+.5*t.record[2]) && leads(survivor,t=>t.points_per_game)
    ? 'Best record vs. scoring leader':backToBack?'Two 10-win teams in two weeks?':'The bye is over';
  const better = rested.history.filter(g=>g.points>score);
  const bar = points(score);
  const route = backToBack ? `${survivor.name} put up ${bar} to knock out ${weeklyRecord(eliminated)} ${eliminated.name}.`
    : `${survivor.name} scored ${bar} to advance.`;
  let detail;
  if (better.length===1) {
    detail = `${route} ${rested.name} topped that just once in ${rested.history.length} weeks, with ${points(better[0].points)} in Week ${better[0].week}.`;
  } else if (!better.length) {
    detail = `${route} ${rested.name} never topped that in the regular season.`;
  } else {
    const question = backToBack?route:`Can ${survivor.name} survive another week on ${bar}?`;
    detail = `${question} ${rested.name} cleared that mark in ${better.length} of ${rested.history.length} regular-season games.`;
  }
  return {title,detail,rematch};
}

function weeklySemifinalStakes(issue,teams) {
  const {rounds,round_label:round} = issue.playoff;
  if (round!=='Semifinals' || issue.matchups.length!==2) return '';
  const finalWeek = rounds.at(-1).week;
  const advanced = new Set(issue.recap.map(g=>g.a_points>g.b_points?g.a:g.b));
  const both = !issue.missing_weeks.length && issue.matchups.every(({a,b})=>{
    if (advanced.has(a)===advanced.has(b)) return false;
    const winner = teams.get(advanced.has(a)?a:b), rested = teams.get(advanced.has(a)?b:a);
    return winner.history.filter((g,i)=>g.points>rested.history[i].points).length>winner.history.length/2;
  });
  return `<p class="weekly-stakes">${both?'Both teams coming off byes face opponents who outscored them in more than half the regular-season weeks. ':''}The winners meet in Week ${finalWeek} for the championship.</p>`;
}

// Compare scores from the same regular-season weeks. These are not matchup probabilities.
function weeklyScoringComparison(issue, a, b) {
  if (issue.missing_weeks.length || !a.history.length || a.history.length!==b.history.length) return '';
  let left = 0, right = 0;
  const cells = a.history.map((g,i)=>{
    const other = b.history[i];
    if (g.points>other.points) left++;
    if (g.points<other.points) right++;
    const side = g.points>other.points?'left':g.points<other.points?'right':'tie';
    const label = `Week ${g.week} · ${a.name} ${reportNum(g.points,2)}, ${b.name} ${reportNum(other.points,2)}`;
    return `<span class="${side}" aria-label="${reportEsc(label)}" title="${reportEsc(label)}">${g.week}</span>`;
  }).join('');
  const ties = a.history.length-left-right;
  return `<div class="weekly-comparison">
    <div><b>${left}</b><span>Weeks with the higher score${ties?' · '+ties+' tied':''}</span><b>${right}</b></div>
    <div class="weekly-week-strip">${cells}</div></div>`;
}

function weeklyDraftHand(row, season) {
  if (!row.picks) return '';
  const lines = [1,2,3].map(number=>{
    const picks = row.picks.filter(p=>p.round===number);
    const open = picks.filter(p=>p.slot==null);
    const labels = picks.filter(p=>p.slot!=null).map(p=>`${number}.${String(p.slot).padStart(2,'0')}`);
    if (open.length) labels.push(`${open.length} pending`);
    return `<div><b>Round ${number}</b><span>${labels.join(' · ') || 'None'}</span></div>`;
  }).join('');
  return `<div class="weekly-draft-hand"><p class="weekly-kicker">${season} picks in hand</p>${lines}</div>`;
}

function weeklyOffseason(issue, h) {
  const rows = issue.offseason || [];
  if (!rows.length) return '';
  const season = issue.draft_board?.season;
  const section = (kind, label, headline, content) =>
    `<section class="weekly-section weekly-offseason ${kind}" data-weekly-section="${headline}"><p class="weekly-kicker">${label}</p><h3>${headline}</h3><div class="weekly-recap-list">${content}</div></section>`;
  if (!rows.some(row=>row.analysis)) {
    return section('', 'For the teams out of the bracket','Next on the clock', rows.map(row=>
      `<article class="weekly-card"><h4>${h(row.team)}${row.newly_out?' <span class="weekly-posture" data-out="true">Just eliminated</span>':''}</h4><p class="weekly-kicker">${h(row.note)}</p><p>${h(row.question)}</p>${weeklyDraftHand(row,season)}</article>`
    ).join(''));
  }
  const parts = [];
  const features = rows.filter(r=>r.newly_out), briefs = rows.filter(r=>!r.newly_out);
  for(let i=0;i<features.length;i+=2){
    const cards=features.slice(i,i+2).map(row=>{
      const splits = row.records ? `<div class="weekly-splits">${['Regular season','vs. semifinalists','vs. rest of league'].map((label,j)=>
        `<div><b>${h(row.records[j])}</b><span>${label}</span></div>`).join('')}</div>` : '';
      return `<article class="weekly-card"><h4>${h(row.team)}</h4><p class="weekly-kicker">${h(row.note)}</p>
        ${splits}<p>${h(row.analysis)}</p><div class="weekly-exit-plan"><p>${h(row.question)}</p>${weeklyDraftHand(row,season)}</div></article>`;
    }).join('');
    parts.push(section('weekly-exits',`Eliminated in Week ${issue.recap_week}`,'Next on the clock',cards));
  }
  const capacity=issue.playoff?.final?8:6;
  for(let i=0;i<briefs.length;i+=capacity){
    const hand=row=>!issue.playoff?.final||!row.picks?weeklyDraftHand(row,season):
      `<div class="weekly-draft-hand"><b>${season} · </b>${row.picks.map(p=>'<span>'+(p.slot==null?
        'R'+p.round+' pending':p.round+'.'+String(p.slot).padStart(2,'0'))+'</span>').join('')||'No picks'}</div>`;
    const cards=briefs.slice(i,i+capacity).map(row=>`<article class="weekly-card"><h4>${h(row.team)}</h4>
      <p class="weekly-kicker">${h(row.note)}</p><p>${h(row.question)}</p>${hand(row)}</article>`).join('');
    parts.push(section('weekly-briefs','Next on the clock · Around the league','Offseason notebook',cards));
  }
  return parts.join('');
}

function weeklyPlayoffSide(issue, team) {
  const game = issue.recap.find(g=>g.a===team.id || g.b===team.id);
  const previous = game ? `Won by ${reportNum(Math.abs(game.a_points-game.b_points),2)}` : 'Bye';
  const record = team.record && weeklyRecord(team);
  return `<div><h4>${reportEsc(team.name)}</h4><p>W${issue.recap_week} · ${previous}</p>
    ${record && !issue.missing_weeks.length?`<b class="weekly-score">${reportNum(team.points_per_game,1)} PPG</b><p>${record} regular season</p>`:''}</div>`;
}


function weeklyChampionshipRecaps(issue, teams, path, label) {
  const h=reportEsc, score=x=>reportNum(x,2);
  const games=issue.playoff.rounds.at(-2).games.map(g=>{
    const win=teams.get(g.winner), lose=teams.get(g.left===win.id?g.right:g.left);
    const a=g.left===win.id?g.left_points:g.right_points, b=g.left===win.id?g.right_points:g.left_points;
    const prior=issue.teams.filter(t=>t.name===lose.name).length===1&&win.history.filter(x=>x.opponent===lose.name).at(-1);
    const opening=issue.playoff.rounds.at(-3)?.games.find(x=>x.winner===win.id);
    const complete=!issue.missing_weeks.length&&win.history.length&&lose.history.length;
    return {win,lose,a,b,prior,opening,complete};
  });
  const cards=games.map(({win,lose,a,b,prior,opening,complete},i)=>{
    const margin=a-b, other=games[1-i];
    const title=margin===0?'Level at the finish':b>other.a?'Second best went home':margin<3?'Down to the wire':'Through to the final';
    const then=opening&&Math.max(opening.left_points,opening.right_points);
    const story=opening&&then>a?
      `A week after putting up ${score(then)}, ${h(win.name)} survived a ${score(then-a)}-point drop.`:
      b>other.a?`${h(lose.name)} would have beaten either team in the other semifinal. Instead it drew the round’s highest score.`:
      `${h(win.name)} advanced ${margin?'by '+score(margin):'on a tiebreak'}.`;
    const previous=prior&&prior.points-prior.opposingPoints;
    const detail=previous>0&&previous-margin>5&&b>prior.opposingPoints?
      `${h(lose.name)} improved by ${score(b-prior.opposingPoints)} on its Week ${prior.week} showing, nearly reversing a ${score(previous)}-point loss.`:
      previous>0&&margin>previous?
      `${h(win.name)} won the Week ${prior.week} meeting by ${score(previous)} and widened the gap by ${score(margin-previous)} to reach the final.`:
      complete?`${h(lose.name)} beat that winning score in ${lose.history.filter(g=>g.points>a).length} of ${lose.history.length} regular-season weeks.`:'';
    return `<article class="wf-report">${label(title)}<h4>${h(win.name)}<b>${score(a)}</b></h4><h4>${h(lose.name)}<b>${score(b)}</b></h4><p>${story} ${detail}</p></article>`;
  }).join('');
  const honors=games.map(({a,b,win,lose,complete},i)=>{
    const best=a>=games[1-i].a, margin=a-b;
    const wins=win.history.filter(g=>g.points>g.opposingPoints).map(g=>g.points-g.opposingPoints);
    const avg=win.points_per_game;
    const field=issue.teams.filter(t=>t.history.length===win.history.length);
    const weeklyLeads=win.history.filter((g,k)=>field.every(t=>t.history[k]?.points<=g.points)).length;
    const detail=!complete?`A place in the championship after beating ${h(lose.name)}.`:best?
      `${h(win.name)} led the league in scoring ${weeklyLeads} ${weeklyLeads===1?'time':'times'} in the regular season. It led the final four at ${score(Math.abs(a-avg))} points ${a<avg?'below':'above'} its average.`:
      wins.length&&Math.min(...wins)>margin?`Every regular-season win came by at least ${score(Math.min(...wins))}. The semifinal margin was just ${score(margin)}.`:
      `Only ${lose.history.filter(g=>g.points<=a).length} of ${lose.history.length} regular-season scores from ${h(lose.name)} would have left the door open.`;
    return `<article class="wf-award">${label(best?'Top score':'The escape')}<h4>${h(win.name)}</h4><p>${detail}</p></article>`;
  }).join('');
  return `${label('Week '+issue.recap_week+' / Semifinals')}<h3>The week that was</h3><div class="wf-pair">${cards}</div>
    ${label('The championship bracket')}${path}<h3>The Weekly Hardware</h3><div class="wf-pair">${honors}</div>`;
}

function weeklyFieldArt(){
  return weeklyChartImage(640,960,'',c=>{
    c.strokeStyle='#386254'; c.lineWidth=.8;
    for(let i=0;i<=12;i++){
      const y=240+i*27;
      c.beginPath(); c.moveTo(0,y); c.lineTo(640,y); c.stroke();
      for(const x of [132,508])for(let j=0;j<5;j++) c.strokeRect(x,y+j*5.4,4,.3);
    }
    for(const r of [112,128,209,308]){
      c.beginPath(); c.arc(320,375,r,0,2*Math.PI); c.stroke();
    }
    c.strokeStyle='#ae9158'; c.strokeRect(18,18,604,924);
    for(const x of [18,622])for(const y of [18,942]){
      c.save(); c.translate(x,y); c.scale(x===18?1:-1,y===18?1:-1);
      c.beginPath(); c.moveTo(0,55); c.lineTo(55,0); c.stroke(); c.restore();
    }
  });
}

function weeklyFinalArc(team, field, color) {
  const scores=field.flatMap(t=>t.history.map(g=>g.points));
  if (!scores.length) return '';
  const lo=Math.floor(Math.min(...scores)/10)*10, hi=Math.max(lo+20,Math.ceil(Math.max(...scores)/10)*10);
  const end=Math.max(...field.flatMap(t=>t.history.map(g=>g.week)));
  const x=w=>42+494*(w-1)/Math.max(1,end-1), y=p=>103-90*(p-lo)/(hi-lo);
  const alt=team.history.map(g=>`Week ${g.week} · ${g.points}`).join(', ');
  return weeklyChartImage(558,140,alt,c=>{
    c.font='bold 15px sans-serif';
    for(const value of [lo,(hi+lo)/2,hi]){
      c.fillStyle='#465951'; c.fillText(value,0,y(value)+5);
      c.fillStyle='#bdcabe'; c.fillRect(40,y(value),505,1);
    }
    c.strokeStyle=c.fillStyle=color; c.lineWidth=3;
    c.beginPath();
    team.history.forEach((g,i)=>{
      if(team.history[i-1]?.week===g.week-1)c.lineTo(x(g.week),y(g.points));
      else c.moveTo(x(g.week),y(g.points));
    });
    c.stroke();
    c.textAlign='center';
    for(const g of team.history){
      c.beginPath(); c.arc(x(g.week),y(g.points),4,0,Math.PI*2); c.fill();
      if(g.points===Math.max(...team.history.map(r=>r.points))||g.points===Math.min(...team.history.map(r=>r.points))){
        c.save(); c.strokeStyle='#cb8822'; c.lineWidth=3; c.beginPath(); c.arc(x(g.week),y(g.points),7,0,Math.PI*2); c.stroke(); c.restore();
      }
      if(g.week===1||g.week===end||(g.week%4===0&&end-g.week>1))c.fillText('W'+g.week,x(g.week),130);
    }
  });
}

function weeklyFinalSpecial(issue, teams, date, path) {
  const h=reportEsc, n=reportNum, p=issue.playoff, f=p.final, game=issue.matchups[0];
  const field=[teams.get(game.a),teams.get(game.b)], colors=['#105648','#903e20'];
  const names=field.map(t=>h(t.name)), complete=!issue.missing_weeks.length;
  const section=(title,kind,html)=>`<section class="weekly-section wf ${kind}" data-weekly-section="${title}">${html}</section>`;
  const label=text=>`<p class="weekly-kicker">${text}</p>`;
  const seed=t=>f.seeds[t.id]?`No. ${f.seeds[t.id]} seed`:'Seed unconfirmed';
  const monogram=t=>h(t.name.trim().split(/\s+/).filter((_,i,a)=>!i||i===a.length-1)
    .map(s=>Array.from(s)[0]).join('').toUpperCase());
  const badge=(t,i)=>`<span class="wf-badge" style="background:${colors[i]}">${monogram(t)}</span>`;
  const identities=field.map((t,i)=>`<div>${badge(t,i)}<strong>${names[i]}</strong>${seed(t)}${complete?' · '+weeklyRecord(t):''}${f.all_play[t.id]?'<br>'+weeklyRecord({record:f.all_play[t.id]})+' all-play':''}</div>`);
  const trophy=weeklyChartImage(100,110,'Championship trophy',c=>{
    c.strokeStyle=c.fillStyle='#efbe68';c.lineWidth=5;
    for(const x of [29,71]){c.beginPath();c.arc(x,27,21,0,Math.PI*2);c.stroke();}
    c.beginPath();c.moveTo(20,3);c.lineTo(80,3);c.quadraticCurveTo(78,66,50,66);c.quadraticCurveTo(22,66,20,3);c.fill();
    c.fillRect(45,60,10,30);c.fillRect(31,86,38,6);c.fillRect(22,96,56,8);
    c.fillStyle='#143430';c.font='bold 32px serif';c.fillText('1',42,42);
  });
  const semis=field.map(t=>p.rounds.at(-2).games.find(g=>g.winner===t.id));
  const scores=semis.map(g=>Math.max(g.left_points,g.right_points));
  const high=Number(scores[1]>scores[0]), gap=Math.abs(scores[0]-scores[1]);
  const last=f.meetings.at(-1);
  const split=complete&&f.meetings.length===2 && (last.scores[0]-last.scores[1])*(f.meetings[0].scores[0]-f.meetings[0].scores[1])<0;
  const sweep=complete&&f.meetings.length===2&&field.findIndex((_,i)=>f.meetings.every(m=>m.scores[i]>m.scores[1-i]));
  const swept=sweep===0||sweep===1;
  const distance=complete?Math.abs(field[0].points_per_game-field[1].points_per_game)*field[0].history.length:Infinity;
  const winsApart=Math.abs(field[0].record?.[0]-field[1].record?.[0]);
  const closeRace=distance>0.05&&distance<20&&winsApart>=2;
  const headline=closeRace?`<em>${winsApart} wins apart.</em><br>Just ${n(distance)} points<br>between them.`:swept?'Two wins down.<br>One to go.':split?`One win apiece.<br>Now for the title.`:last?
    `Week ${last.week} gets a sequel`:gap>0?`Can ${names[1-high]} close a ${n(gap,2)}-point gap?`:
    `Level on ${n(scores[0],2)}.<br>Who breaks away?`;
  const deck=closeRace&&swept?
    `${names[sweep]} took both meetings. Across ${field[0].history.length} weeks, these offenses were almost level. ${names[1-sweep]} gets one more shot, this time for the title.`:swept?
    `${names[sweep]} beat ${names[1-sweep]} by ${f.meetings.map(m=>n(m.scores[sweep]-m.scores[1-sweep],2)).join(' and ')} points. But only ${n(Math.abs(field[0].points_per_game-field[1].points_per_game)*field[0].history.length,1)} points separated them over the regular season. The third meeting decides the title.`:
    `${names[high]} scored ${n(scores[high],2)} in the semifinal. ${names[1-high]} advanced with ${n(scores[1-high],2)}.${split?
    ' The third meeting decides the '+issue.season+' championship.':last?
    ` In Week ${last.week}, the score was ${names[0]} ${n(last.scores[0],2)}, ${names[1]} ${n(last.scores[1],2)}. This time, the trophy is at stake.`:
    ' This week they play for the '+issue.season+' championship.'}`;
  const proof=issue.controlled_fixture?'Controlled fixture · Sample data only':'';
  const cover=`<article class="weekly-edition wf-edition" data-weekly-ranking-phase="playoffs" data-weekly-date="${proof||date}" data-weekly-issue="${issue.season} · Week ${issue.week}">
    <header class="weekly-cover">${label((proof?proof+' / ':'')+'Week '+issue.week+' / Championship edition')}
    <h2>THE FSFFL<br>WEEKLY</h2><div class="wf-duel">${identities[0]}${trophy}${identities[1]}</div>
    <h3>${headline}</h3><p class="wf-deck">${deck}</p>
    <p class="weekly-date">${h(issue.league)} · ${date}</p><button class="weekly-print" data-print-weekly>Save PDF</button></header>`;
  const contents=section('Championship edition','wf-index',label('Inside this issue')+
    '<div class="wf-pair"><div>02　Semifinals & hardware<br>03　The title matchup</div><div>04–05　Finalist profiles<br>06–08　Draft & offseason</div></div>');
  const results=section('The week that was','weekly-game-recap',weeklyChampionshipRecaps(issue,teams,path,label));
  const order=['QB','RB','WR','TE','FLEX','SF'];
  const slots=Object.entries(f.starters?.slots||{}).map(([slot,players])=>({
    slot:slot==='SUPERFLEX'?'SF':slot, players, totals:players.map(side=>side.reduce((a,b)=>a+b.points,0))
  })).sort((a,b)=>(order.indexOf(a.slot)+1||99)-(order.indexOf(b.slot)+1||99));
  const means=slots.length?field.map((_,i)=>slots.reduce((sum,row)=>sum+row.totals[i],0)):
    [game.a_scoring?.mean,game.b_scoring?.mean];
  const forecast=means.every(Number.isFinite);
  const peak=Math.max(1,...slots.flatMap(row=>row.totals));
  const starters=list=>list.map(({player,points})=>{
    const bits=player.split(' ');
    return '<span>'+h(bits.length>1?bits.shift()[0]+'. '+bits.join(' '):player)+' '+n(points)+'</span>';
  }).join(' · ');
  const bars=slots.map(({slot,players,totals:[a,b]})=>`<div class="wf-bar"><b>${n(a)}</b>
    <span><i style="width:${100*Math.max(0,a)/peak}%"></i></span><strong>${h(slot)}</strong>
    <span><i style="width:${100*Math.max(0,b)/peak}%"></i></span><b>${n(b)}</b></div>
    <div class="wf-players"><div>${starters(players[0])}</div><div>${starters(players[1])}</div></div>`).join('');
  const edge=(row,i)=>row.totals[i]-row.totals[1-i];
  const edges=field.map((t,i)=>[...slots].sort((a,b)=>edge(b,i)-edge(a,i))[0]);
  const swings=field.map((t,i)=>{
    const row=edges[i];
    if(!row) return complete?`${t.history.filter(g=>g.points>field[1-i].points_per_game).length} of ${t.history.length} scores beat the other finalist’s average of ${n(field[1-i].points_per_game)}.`:
      `Won the semifinal by ${n(Math.abs(semis[i].left_points-semis[i].right_points),2)} points.`;
    const lead=[...row.players[i]].sort((a,b)=>b.points-a.points)[0];
    if(row.players[i].length===1&&row.players[1-i].length===1&&edge(row,i)>0)
      return `${h(lead.player)} projects for ${n(lead.points)} at ${h(row.slot)}, ${n(edge(row,i))} ahead of ${h(row.players[1-i][0].player)}.`;
    return `${h(lead.player)} accounts for ${n(lead.points)} of the ${n(row.totals[i])} at ${h(row.slot)}. ${edge(row,i)>0?
      'That group projects '+n(edge(row,i))+' ahead.':'This is the closest positional contest.'}`;
  });
  const factors=field.map((t,i)=>{
    const row=edges[i], counter=edges[1-i];
    if(!row||edge(row,i)<=0)return swings[i];
    const lead=[...row.players[i]].sort((a,b)=>b.points-a.points)[0];
    const opposing=[...counter.players[i]].sort((a,b)=>b.points-a.points)[0];
    if(means[i]<means[1-i]&&edge(counter,1-i)>means[1-i]-means[i])
      return `${h(lead.player)} gives ${h(row.slot)} a ${n(edge(row,i))}-point edge. If ${h(opposing.player)} can pull ${h(counter.slot)} even, that flips the forecast.`;
    return `${h(lead.player)} leads a ${h(row.slot)} group projected ${n(edge(row,i))} ahead. ${edge(row,i)>means[i]-means[1-i]&&means[i]>means[1-i]?'Without that advantage, the other side leads.':'That buys room for a quieter game at '+h(counter.slot)+'.'}`;
  });
  const odds=field.map((t,i)=>`<div style="border-color:${colors[i]}">${label(seed(t))}<h4>${names[i]}</h4>
    ${p.title_race?`<strong>${reportPct(t.title_odds,1)}</strong> title chance`:''}</div>`).join('');
  const meetings=f.meetings.map(m=>`W${m.week}　${m.scores.map(x=>n(x,2)).join(' – ')}`).join('　 /　 ');
  const published=f.published_at?' · Generated '+h(f.published_at.slice(0,10)):'';
  const matchup=section('The final','wf-match',`${label('Championship preview / Week '+issue.week)}<h3>The tale of the tape</h3>
    <div class="wf-pair wf-odds">${odds}</div>
    <p class="weekly-note">${p.title_race?`${p.title_race.provisional?'Provisional · limited bench coverage. ':''}${p.title_race.simulations.toLocaleString('en-US')} simulated brackets · Share won by each finalist${published}.`:'Title odds unavailable for this publication.'}</p>
    ${complete?`<p class="weekly-note">Last three regular-season games · ${field.map((t,i)=>monogram(t)+' '+n(t.history.slice(-3).reduce((a,g)=>a+g.points,0)/t.history.slice(-3).length)+' PPG').join('　/　 ')}</p>`:''}
    ${label(slots.length?'Projected legal starters · Points by slot':'Scoring comparison · Recorded results')}
    <div class="wf-pair wf-names"><b>${names[0]}</b><b>${names[1]}</b></div>
    ${bars||weeklyScoringComparison(issue,...field)||path}
    ${forecast?`<div class="wf-total"><b>${n(means[0])}</b> Forecast · ${means[0]===means[1]?'Even':monogram(field[Number(means[1]>means[0])])+' +'+n(Math.abs(means[1]-means[0]))} <b>${n(means[1])}</b></div>`:''}
    <p class="weekly-note">${slots.length?(f.weekly_bridge?'Provisional weekly estimates from rest-of-season projections':'Projected starters may change')+' · '+h(f.starters.as_of.slice(0,10)):
      (forecast?'Team forecasts only.':'No qualified single-game forecast.')+' Starter projections unavailable.'}</p>
    <div class="wf-box">${label('Previous meetings / '+names.join(' vs. '))}${meetings||(complete?'First meeting this season.':'No verified meeting in the available results.')}</div>
    ${label('The swing factors')}<div class="wf-pair">${factors.map((s,i)=>`<div><h4>${names[i]}</h4>${s}</div>`).join('')}</div>`);
  const features=field.map((t,i)=>{
    const other=field[1-i], rival=names[1-i], history=t.history;
    const road=p.rounds.map(r=>{
      const g=r.games.find(g=>[g.left,g.right].includes(t.id));
      const opponent=g&&h(teams.get(g.left===t.id?g.right:g.left).name);
      return `<div>${label(h(r.label))}<b>${opponent||'Bye'}</b>${g?.winner?n(Math.max(g.left_points,g.right_points),2)+' – '+n(Math.min(g.left_points,g.right_points),2):'Week '+r.week}</div>`;
    }).join('');
    const best=Math.max(...history.map(g=>g.points)), record=f.all_play[t.id];
    const higher=history.filter((g,j)=>g.points>other.history[j].points).length;
    const lastThree=history.slice(-3), recent=lastThree.reduce((s,g)=>s+g.points,0)/lastThree.length;
    const peakGame=history.find(g=>g.points===best);
    const firstWin=p.rounds.length>2&&p.rounds[0].games.find(g=>g.winner===t.id);
    const lastMargin=Math.abs(semis[i].left_points-semis[i].right_points);
    const openingPoints=firstWin&&Math.max(firstWin.left_points,firstWin.right_points);
    const low=Math.min(...history.map(g=>g.points));
    const rebound=complete&&history.length>1&&history.at(-1).points===best&&history.at(-2).points===low&&best>low;
    const hook=rebound?
      `A ${n(best-low,2)}-point turnaround.`:firstWin&&lastMargin>0&&lastMargin<5?
      `A season saved by ${n(lastMargin,2)}.`:swept?(i===sweep?'One more win for the sweep':'A third chance to break through'):complete&&scores[i]<Math.min(...history.map(g=>g.points))&&p.rounds.filter(r=>r.games.some(g=>g.winner===t.id)).length===1?'Through on a season low':complete&&scores[i]>best?'Above the regular-season peak':i===high&&gap?'The higher semifinal score':complete&&higher>history.length/2?'The weekly edge':`A ${n(Math.abs(semis[i].left_points-semis[i].right_points),2)}-point semifinal win`;
    const threat=edges[1-i], advantage=edges[i];
    const leader=row=>[...row.players[i]].sort((a,b)=>b.points-a.points)[0];
    const star=advantage&&leader(advantage);
    const pivot=threat&&edge(threat,1-i)>0?threat:slots.find(r=>r!==advantage);
    const target=pivot&&leader(pivot);
    const enemy=pivot&&[...pivot.players[1-i]].sort((a,b)=>b.points-a.points)[0];
    const danger=target&&enemy&&edge(pivot,1-i)>0?
      `${h(enemy.player)} leads the opposing ${h(pivot.slot)} group. Its ${n(edge(pivot,1-i))}-point edge puts pressure on ${h(target.player)}.`:
      `${rival} scored ${n(scores[1-i],2)} in the semifinal. ${complete?history.filter(g=>g.points<=scores[1-i]).length+' of '+history.length+' regular-season scores would not have beaten it.':''}`;
    const support=advantage?.players[i].filter(x=>x!==star).sort((a,b)=>b.points-a.points)[0];
    const secondary=slots.filter(r=>r!==advantage&&r!==pivot).sort((a,b)=>Math.abs(edge(a,i))-Math.abs(edge(b,i)))[0];
    const x=support||(secondary&&leader(secondary));
    const route=advantage&&edge(advantage,i)>0&&means[i]<means[1-i]&&threat&&edge(threat,1-i)>means[1-i]-means[i]?
      `Keep ${h(star.player)}’s edge at ${h(advantage.slot)} and hold the ${h(threat.slot)} deficit under ${n(edge(threat,1-i)-(means[1-i]-means[i]),2)} points. That wins it if the other projections hold.`:
      support&&edge(advantage,i)>0&&means[i]>means[1-i]&&advantage.totals[i]-star.points>means[i]-means[1-i]?
      `If ${h(star.player)} hits his number, ${advantage.players[i].filter(x=>x!==star).map(x=>h(x.player)).join(' and ')} must top ${n(advantage.totals[i]-star.points-(means[i]-means[1-i]))} combined if every other projection holds.`:
      last?`If ${rival} repeats its Week ${last.week} score, the target is more than ${n(last.scores[1-i],2)}. ${names[i]} scored ${n(last.scores[i],2)} that week.`:
      `Match the semifinal output of ${n(scores[i],2)} and ${rival} would need to beat it to win outright.`;
    const deck=firstWin&&swept&&i!==sweep?`Two playoff wins have bought a third crack at ${rival}. The gap last time was ${n(Math.abs(last.scores[0]-last.scores[1]),2)} points.`:firstWin?`From ${n(openingPoints,2)} in the opener to ${n(scores[i],2)} in the semifinal. Next up, ${rival}.`:
      complete&&swept&&i===sweep?`Two wins over ${rival}. A third would turn a ${weeklyRecord(t)} regular season into a championship.`:
      `The semifinal win over ${h(teams.get(semis[i].left===t.id?semis[i].right:semis[i].left).name)} earned a shot at ${rival}.`;
    const strength=rebound?`The lowest score of the regular season came in Week ${history.at(-2).week}. A week later, ${n(best,2)} against ${h(peakGame.opponent)} set a season high.`:complete&&firstWin?
      `This team outscored ${rival} in ${higher} of ${history.length} weeks. It beat the other finalist’s ${n(other.points_per_game)} average ${history.filter(g=>g.points>other.points_per_game).length} times.`:
      complete?`${history.filter(g=>g.points>other.points_per_game).length} scores beat the opposing average of ${n(other.points_per_game)}. The offense averaged ${n(recent)} over the final ${lastThree.length} games.`:'';
    const change=f.starters?.decisions?.[t.id];
    const factor=change?(change.incoming.length===1?
      `The forecast assumes ${h(change.incoming[0])} comes off the bench for ${h(change.outgoing[0])}. That change isn’t in the saved lineup.`:
      `The forecast starts ${change.incoming.map(h).join(' and ')}. The saved lineup has ${change.outgoing.map(h).join(' and ')} instead.`):support?`${h(x.player)} is the second option by projection. ${enemy&&x.points>=enemy.points?'His '+n(x.points)+' would cover the full '+n(enemy.points)+' projected for '+h(enemy.player)+'.':'He accounts for '+n(x.points)+' of '+n(advantage.totals[i])+' points at '+h(advantage.slot)+'.'}`:
      x?`${h(x.player)} and ${h(secondary.players[1-i][0].player)} are separated by ${n(Math.abs(x.points-secondary.players[1-i][0].points))} at ${h(secondary.slot)}. A big play there could take pressure off ${h(star.player)}.`:swings[i];
    const line=(title,copy)=>`<div class="wf-line">${label(title)}<p>${copy}</p></div>`;
    return section('Finalist profile','wf-profile',`<div class="wf-banner" style="background:${colors[i]}">${badge(t,i)}
      ${label('Finalist profile / '+seed(t))}<h3>${names[i]}</h3><h4>${hook}</h4><p>${deck}</p></div>
      ${complete?`<div class="wf-stats"><div>${weeklyRecord(t)}${label('Regular season')}</div>
      <div>${n(history.reduce((s,g)=>s+g.points,0))}${label('Points for')}</div>
      <div>${weeklyRecord({record})}${label('All-play')}</div></div>`:'<p>Incomplete regular-season results · Season totals withheld.</p>'}
      ${label('Road to the final')}<div class="wf-road">${road}</div>
      ${history.length?label(`Season arc / ${complete?'Peak':'High shown'} W${peakGame.week} · ${n(best,2)}　 /　 Low W${history.find(g=>g.points===low).week} · ${n(low,2)}`)+weeklyFinalArc(t,field,colors[i]):''}
      ${complete?line('What worked',strength):''}
      ${star?line('Projected standout',swings[i]):''}
      ${line('The vulnerability',danger)}${(x||change?line(change?'X-factor / lineup':'The X-factor',factor):star?'':line('The comparison',swings[i]))}
      <div class="wf-box">${label('Path to victory')}${route}</div>`);
  }).join('');
  return cover+contents+results+matchup+features;
}


function weeklyReportMarkup(issue, voiceBank = {}) {
  const h = reportEsc;
  const playoff = issue.playoff;
  const playoffOnly = issue.ranking_phase === 'playoffs' || playoff?.last_week != null;
  const finalRank = !playoffOnly && (issue.ranking_phase === 'final' || Boolean(playoff));
  const rankingTitle = finalRank ? 'Final power rankings' : 'Power rankings';
  const resultsRanking = issue.ranking_mode === 'results';
  const teams = new Map(issue.teams.map(team => [team.id, team]));
  const knockedOut=new Set(playoff?.knocked_out||[]), out=new Set(playoff?.eliminated||[]);
  const posture=id=>id===playoff?.champion?'Champion':knockedOut.has(id)?'Eliminated':out.has(id)?'Missed playoffs':playoff?.byes?.includes(id)?'Bye':'In the bracket';
  const record = team => team.record?.join('-') || '—';
  const number = (value, digits = 1) => reportNum(value, digits);
  const pct = value => reportPct(value, 1);
  const name = id => h(teams.get(id).name);
  const week = issue.week ? `Week ${issue.week}` : 'Weekly edition';
  const published = new Date(issue.as_of);
  const date = published.toLocaleDateString('en-US', {month:'long', day:'numeric', timeZone:'UTC'});
  const line = reportLinePicker(voiceBank, `weekly:${issue.season}:${issue.week}`);
  const withLine = (text,cue,identity) => cue ? `${text} ${line(cue,identity)}`.trim() : text;
  const stories = [];
  const form = issue.teams.filter(team => team.recent_credit != null)
    .sort((a,b) => b.recent_credit-a.recent_credit);
  if (issue.features?.run) {
    stories.push(['The run',issue.features.run.headline,issue.features.run.body]);
  } else if (form.length && (form.length === 1 || form[0].recent_credit > form[1].recent_credit)) {
    const team = form[0];
    stories.push(['The heat', `${team.name} had the hottest three weeks`,
      `${team.recent_credit} of ${team.recent_opportunities} all-play wins from a ${record(team)} team. The standings tell only half the story.`]);
  }
  const ranked = issue.teams.filter(team => team.rank != null);
  const cluster = ranked.slice(1,4);
  const clusterGap = !resultsRanking && cluster.length === 3 ? cluster[0].power_rating-cluster[2].power_rating : null;
  if (!finalRank && clusterGap!=null && clusterGap <= 1) {
    const headline = `Three teams within ${number(clusterGap,2)} power points`;
    stories.push(['The logjam', headline,
      `${cluster.map(team=>team.name).join(', ')}. There’s barely room to breathe ${playoff?'between them':'in the chase'}.`]);
  } else if (ranked.length) {
    const first = ranked[0];
    stories.push(['The order', `${first.name} ${finalRank?'finishes No. 1':resultsRanking?'leads the results ranking':'leads the power rankings'}`,
      resultsRanking || finalRank ? `Their regular-season head-to-head record is ${record(first)}.` : `${number(first.power_rating)} out of 100. Their head-to-head record is ${record(first)}.`]);
  }
  const scorers = issue.teams.filter(team => team.points_per_game != null)
    .sort((a,b) => b.points_per_game-a.points_per_game);
  const scoringLeader = scorers[0];
  const projections = issue.teams.filter(team=>Number.isFinite(team.preview_mean)).sort((a,b)=>b.preview_mean-a.preview_mean);
  const strongestProjection = projections[0]?.preview_mean > projections[1]?.preview_mean ? projections[0] : null;
  const lastGame = scoringLeader?.history.at(-1);
  const faceplant = !issue.missing_weeks.length && issue.recap_week != null && lastGame?.week === issue.recap_week &&
    scoringLeader.history.length > 1 && scoringLeader.history.slice(0,-1).every(game => game.points > lastGame.points);
  if (issue.features?.change) {
    stories.push(['What changed',issue.features.change.headline,issue.features.change.body]);
  } else if (faceplant) {
    stories.push(['The faceplant', `${scoringLeader.name} dropped to ${number(lastGame.points,2)}`,
      `The box score needs a minute. They’re still the league’s scoring leader at ${number(scoringLeader.points_per_game)} points a game.`]);
  } else if (issue.recap.length) {
    const game = [...issue.recap].sort((a,b)=>Math.abs(b.a_points-b.b_points)-Math.abs(a.a_points-a.b_points))[0];
    const winner = game.a_points >= game.b_points ? game.a : game.b;
    const margin = Math.abs(game.a_points-game.b_points);
    if (margin > 0) stories.push(['The result', `${teams.get(winner).name} had the biggest win`,
      `A ${number(margin,2)}-point margin in Week ${issue.recap_week}.`]);
  }
  const order = ranked.map(team => `<div class="weekly-order-row"><span class="weekly-rank">${team.rank}</span><strong class="weekly-name">${h(team.name)}</strong><span>${weeklyMovement(team,resultsRanking ? null : issue.rank_comparison_week)}</span>${finalRank?'':`<span>${number(team.power_rating)}</span>`}</div>`).join('');
  const history = issue.teams.flatMap(team => team.history);
  const through = Math.max(1,...issue.missing_weeks,...history.map(game => game.week));
  const floor = Math.min(50,Math.floor(Math.min(...history.map(game => game.points))/10)*10);
  const ceiling = Math.max(215,Math.ceil(Math.max(...history.map(game => game.points))/10)*10);
  const leaguePPG = scorers.length ? scorers.reduce((total,team)=>total+team.points_per_game,0)/scorers.length : 0;
  const cards = issue.teams.map(team => {
    const trend = weeklyScoreTrend(team.history,through,floor,ceiling);
    const recent = team.recent_credit == null ? '—' : `${team.recent_credit}/${team.recent_opportunities}`;
    const last = team.history.at(-1);
    const take = playoff ? null : weeklyTeamTake(team,issue,form,scoringLeader,strongestProjection,leaguePPG);
    const playoffTake = playoff ? weeklyPlayoffRankTake(team,issue) : '';
    const profileMovement = weeklyMovement(team,resultsRanking ? null : issue.rank_comparison_week,Boolean(playoff));
    const initials = (team.name.replace(/^The\s+/i,'').match(/[\p{L}\p{N}]+/gu)||[]).slice(0,2).map(word=>[...word][0]).join('').toUpperCase();
    return `<article class="weekly-profile"><div><div class="weekly-card-head"><h4 class="weekly-name"><span class="weekly-profile-rank"><span class="weekly-rank">${team.rank??'—'}</span>${playoff?profileMovement:''}</span> <span aria-hidden="true" class="weekly-monogram">${h(initials)}</span> ${h(team.name)}</h4><strong>${record(team)}</strong></div>${playoffTake?`<p class="weekly-profile-detail">${h(playoffTake)}</p>`:!playoff&&take?`<p class="weekly-profile-detail">${h(withLine(...take,team.id))}</p>`:''}<div class="weekly-stats"><span>${number(team.points_per_game)} PPG</span><span>${pct(team.all_play)} all-play</span><span>${recent} last 3</span>${playoff?`<span class="weekly-posture" data-out="${out.has(team.id)}">${h(posture(team.id))}</span>`:team.playoff_odds!=null?`<span>${pct(team.playoff_odds)} playoffs</span>`:''}${last?`<span>W${last.week} ${last.result} ${number(last.points,2)}</span>`:''}</div></div><div class="weekly-trend-side">${playoff?'<small>Weekly scoring</small>':`<strong>${profileMovement}${number(team.power_rating)}</strong><small>${resultsRanking?'Results / 100':'Power / 100'}</small>`}${trend}</div></article>`;
  });
  const profilePages = weeklyPageGroups(cards,6).map((group,index) =>
    `<section class="weekly-section"><p class="weekly-kicker">${rankingTitle}</p><h3>${!ranked.length?'Team by team':index===0&&group.length===6?'The front six':index===0?'Team by team':playoff?'The rest of the field':'The chase'}</h3>
      <p class="weekly-note">Head-to-head records, scoring and three-week form.${issue.missing_weeks.length?` Verified weeks only. Missing weeks ${h(issue.missing_weeks.join(', '))}.`:''}${history.length?` Score trends share a ${floor}–${ceiling} point scale.`:''}${issue.rank_comparison_week?` Movement vs. Week ${issue.rank_comparison_week}.`:playoff?' No comparable prior ranking.':''}</p><div class="weekly-profile-list">${group.join('')}</div></section>`).join('');
  const showByes = issue.has_playoff_byes;
  const race = [...issue.teams].sort((a,b)=>(b.playoff_odds??-1)-(a.playoff_odds??-1)).map(team => {
    const odds = team.playoff_odds;
    const bar = odds == null ? '' : `<i class="${odds>=.8?'strong-odds':''}" style="width:${odds*100}%"></i>`;
    return `<tr class="weekly-pulse-row"><th scope="row" class="weekly-name">${h(team.name)}<span class="weekly-pulse-compact-record">${record(team)}</span></th><td class="weekly-pulse-number weekly-pulse-record">${record(team)}</td><td class="weekly-pulse-number">${number(team.expected_wins)}</td><td class="weekly-pulse-number weekly-pulse-playoff"><div class="weekly-pulse-odds"><strong>${pct(odds)}</strong>${bar?`<span class="weekly-chart-bar" aria-hidden="true">${bar}</span>`:''}</div></td>${showByes?`<td class="weekly-pulse-number">${pct(team.bye_odds)}</td>`:''}<td class="weekly-pulse-number">${pct(team.title_odds)}</td></tr>`;
  }).join('');
  const effectTeams = issue.teams.filter(team => team.schedule_effect != null)
    .sort((a,b) => b.schedule_effect-a.schedule_effect);
  const extent = Math.max(1,...effectTeams.map(team => Math.abs(team.schedule_effect)));
  const schedule = effectTeams.map(team => {
    const effect = team.schedule_effect;
    const size = Math.abs(effect) / extent * 50;
    return `<div class="weekly-schedule-row"><strong class="weekly-name">${h(team.name)}</strong><span class="weekly-chart-bar centered" aria-hidden="true"><i class="${effect>=0?'positive-effect':''}" style="left:${effect<0?50-size:50}%;width:${size}%"></i></span><span>${effect>0?'+':''}${number(effect,2)}</span></div>`;
  }).join('');
  const afterRound = playoffOnly && playoff?.last_week != null && playoff.rounds?.[0]?.week != null;
  const recapAngles = afterRound ? weeklyPlayoffRecaps(issue,teams) : weeklyRecapTakes(issue,teams,faceplant,scoringLeader);
  const hardware = recapAngles.filter(row=>row.award).map(({award,game,margin}) => {
    const loser = teams.get(game.a_points>game.b_points?game.b:game.a);
    const signal = award.signal || (award.title==='Photo finish' ? [number(margin,2),'point gap']
      : award.title==='Streak stopper' ? [weeklyTrailing(loser,issue.recap_week-1,'W'),'wins snapped']
      : award.title==='Worst draw' ? [issue.recap.flatMap(g=>[g.a_points,g.b_points]).filter(score=>score<Math.min(game.a_points,game.b_points)).length,'teams outscored']
      : award.title==='A win is a win' ? [number(Math.max(game.a_points,game.b_points),2),'points to win']
      : null);
    return `<article class="weekly-card" data-weekly-superlative><div class="weekly-card-head"><div><p class="weekly-kicker">Week ${issue.recap_week} award</p><h4>${h(award.title)}</h4></div>${signal?`<div class="weekly-award-signal"><strong>${h(signal[0])}</strong><span>${h(signal[1])}</span></div>`:''}</div><p>${h(award.take)}</p>${award.winner?weeklyPlayoffChart(issue,award.winner):''}<p class="weekly-chart-source">${name(game.a)} ${number(game.a_points,2)} · ${name(game.b)} ${number(game.b_points,2)}</p></article>`;
  }).join('');
  const recap = recapAngles.map(row => {
    const {game,margin,title,take} = row.recap || row;
    const first = game.a_points>=game.b_points ? [game.a,game.a_points] : [game.b,game.b_points];
    const second = game.a_points>=game.b_points ? [game.b,game.b_points] : [game.a,game.a_points];
    return `<article class="weekly-card"><div class="weekly-card-head"><p class="weekly-kicker">${h(title)}</p><span class="weekly-final-tag">${margin?`FINAL · +${number(margin,2)}`:'FINAL · TIE'}</span></div><div class="weekly-final"><strong>${name(first[0])}</strong><b>${number(first[1],2)}</b><strong>${name(second[0])}</strong><b>${number(second[1],2)}</b></div><p class="weekly-recap-take">${h(take)}</p></article>`;
  }).join('');
  const allScoring = issue.matchups.flatMap(game => [game.a_scoring,game.b_scoring]).filter(Boolean);
  const scoringLimit = Math.max(250,...allScoring.map(side => Math.ceil((side.mean+3*side.stddev)/50)*50));
  const actualWins = team => team.record[0]+.5*team.record[2];
  const games = issue.matchups.map(game => {
    const [a,b] = [game.a_scoring,game.b_scoring];
    const preview = playoff?.rounds?.[0]?.week != null && weeklyPlayoffPreview(issue,teams,game);
    const rematch = preview?.rematch?`<p class="weekly-last-meeting">${h(preview.rematch)}</p>`:'';
    if (preview && afterRound && (!a || !b)) {
      return {weight:0,markup:`<article class="weekly-card weekly-form-card"><p class="weekly-kicker">${h(preview.title)}</p>
        <div class="weekly-game">${weeklyPlayoffSide(issue,teams.get(game.a))}<span>vs</span>${weeklyPlayoffSide(issue,teams.get(game.b))}</div>
        ${weeklyScoringComparison(issue,teams.get(game.a),teams.get(game.b))}${rematch}<p class="weekly-matchup-detail">${h(preview.detail)}</p></article>`};
    }
    const curves = weeklyScoringCurves(a,b,scoringLimit,teams.get(game.a).name,teams.get(game.b).name);
    const {a_win_estimate:aWin,b_win_estimate:bWin,tie_estimate:tie} = game;
    const winBar = Number.isFinite(aWin) && Number.isFinite(bWin)
      ? `<div class="weekly-win-bar" aria-hidden="true"><i style="width:${aWin*100}%"></i><i style="width:${bWin*100}%"></i></div><div class="weekly-win-labels"><span>${reportPct(aWin,0)} win</span><span>${tie>=.005?`Tie ${reportPct(tie,0)}`:'Pregame estimate'}</span><span>${reportPct(bWin,0)} win</span></div>`
      : '';
    const side = (id, scoring) => {
      const team = teams.get(id);
      return `<div><h4>${name(id)}</h4><p>${!playoffOnly&&team.rank!=null?`#${team.rank} · `:''}${record(team)}</p><b class="weekly-score">${number(scoring?.mean)}</b>${scoring?`<p>${number(scoring.low,0)}–${number(scoring.high,0)} points</p>`:''}</div>`;
    };
    const listed = weeklyLineupWatch(teams.get(game.a), teams.get(game.b));
    const angle = preview ? {...preview,weight:0} : weeklyGameAngle(game, teams, issue, line);
    return {weight:angle.weight, markup:`<article class="weekly-card${game.a_win_estimate==null?' weekly-no-odds':''}"><p class="weekly-kicker">${h(angle.title)}</p><div class="weekly-game">${side(game.a,a)}<span>vs</span>${side(game.b,b)}</div>${winBar}${curves}${listed?`<p class="weekly-matchup-note">${h(listed)}</p>`:''}${rematch}<p class="weekly-matchup-detail">${h(angle.detail)}</p></article>`};
  }).sort((a,b)=>b.weight-a.weight).map(row=>row.markup);
  const gameLabels=new Map((playoff?.rounds||[]).flatMap((round,i)=>round.games.map((g,j)=>[
    g.game, round.games.length===1 && round.label==='Championship'?'Final':(round.label==='Semifinals'?'SF':round.label==='Opening round'?'R1':'R'+(i+1))+' · '+(j+1),
  ])));
  const path = afterRound ? weeklyScoredBracket(issue,gameLabels,teams) : playoff?.rounds?.length ? `<div class="weekly-bracket-path" aria-label="Championship path">${playoff.rounds.map(round=>`<article><strong>${h(round.label)}</strong>${round.games.map(game=>{
    const side=(team,from)=>teams.has(team)?name(team):from&&gameLabels.has(from)?'Winner of '+h(gameLabels.get(from)):'TBD';
    const winner=teams.has(game.winner)?`<small class="weekly-bracket-winner">${name(game.winner)} ${round.label==='Championship'?'wins':'advances'}</small>`:'';
    return `<span class="weekly-bracket-pair"><small class="weekly-bracket-label">${h(gameLabels.get(game.game))}</small><small>${side(game.left,game.left_from)}<br>${side(game.right,game.right_from)}</small>${winner}</span>`;
  }).join('')}</article>`).join('')}</div>` : '';
  const forecastNote = !afterRound || issue.matchups.every(g=>g.a_scoring && g.b_scoring)
    ? 'Scoring estimates from the saved forecast. Listed players aren’t confirmed starters.'
    : issue.matchups.some(g=>g.a_scoring && g.b_scoring)
      ? 'PPG shows regular-season results. Scoring ranges appear only where both teams have projections.'
      : issue.missing_weeks.length ? 'Single-game forecasts and full regular-season comparisons are unavailable.'
      : 'Green marks weeks the team on the left scored more. Rust marks the team on the right. Records and points per game cover the regular season. Single-game forecasts are unavailable.';
  const stakes = afterRound ? weeklySemifinalStakes(issue,teams) : '';
  const matchups = weeklyPageGroups(games,2).map((group,index) =>
    `<section class="weekly-section${playoff?' weekly-postseason-matchups':''}" data-weekly-section="${playoff?'The bracket':'The week ahead'}"><p class="weekly-kicker">${playoff?'The bracket':'The week ahead'}</p><h3>${playoff?h(playoff.round_label||'Playoff matchups'):(issue.regular_season_left>0&&issue.regular_season_left<=3 ? ['The games that move the race','The bubble and the byes','Around the league'] : ['The games to watch','Around the league','The rest of the slate'])[index]||'More matchups'}</h3>${index===0?stakes+path:''}<div class="weekly-game-list">${group.join('')}</div><p class="weekly-chart-source">${forecastNote}</p></section>`).join('');
  const left = issue.regular_season_left;
  const thanksgiving = 22+(4-new Date(Date.UTC(published.getUTCFullYear(),10,22)).getUTCDay()+7)%7;
  const holidayPreview = issue.preview_week && published.getUTCMonth()===10 &&
      published.getUTCDate()>=thanksgiving-5 && published.getUTCDate()<=thanksgiving;
  const headlineGame = playoff && issue.matchups.find(game => game.a_win_estimate!=null && game.b_win_estimate!=null && Math.abs(game.a_win_estimate-game.b_win_estimate)<.08);
  const playoffLead = !playoff ? '' : playoff.editorial?.headline || (headlineGame ? 'One call too close to make'
    : issue.matchups.length===2 && playoff.byes?.length===2 ? 'Two games. Two teams waiting.'
    : playoff.last_round_label==='Semifinals' && issue.matchups.length===1 ? 'One game left'
    : playoff.round_label);
  const lead = playoff || playoffOnly ? h(playoffLead || 'The playoffs') : holidayPreview ? 'The Thanksgiving Reckoning' : left === 0 ? 'The regular season, in the books' : left === 1 ? 'The last tickets' : left > 0 && left <= 3 ? 'The playoff race tightens' : 'The week ahead';
  const completeOdds = issue.teams.length && issue.teams.every(team=>team.playoff_odds!=null);
  const strong = completeOdds ? issue.teams.filter(team=>team.playoff_odds>=.9).length : null;
  const bubble = completeOdds ? issue.teams.filter(team=>team.playoff_odds>=.05&&team.playoff_odds<=.85)
    .sort((a,b)=>b.playoff_odds-a.playoff_odds) : [];
  const raceTake = completeOdds && strong>0 && issue.playoff_spots
    ? `${strong} teams sit at 90% or better for ${issue.playoff_spots} spots.${bubble.length>=2?` ${bubble[0].name} is at ${pct(bubble[0].playoff_odds)}. ${bubble[1].name} is at ${pct(bubble[1].playoff_odds)}.`:''}` : '';
  const raceLine = raceTake && left>0 && left<=3 && bubble.length>=2 && strong<issue.playoff_spots
    ? withLine(raceTake, 'bubbleSwing', bubble.map(team=>team.id).join(':')) : raceTake;
  const helped = effectTeams[0];
  const squeezed = bubble.filter(team=>team.schedule_effect<0).sort((a,b)=>a.schedule_effect-b.schedule_effect)[0];
  const missingOutlook = issue.teams.some(team=>team.expected_wins==null || team.playoff_odds==null ||
    team.title_odds==null || (showByes && team.bye_odds==null));
  const raceNote = [
    issue.teams.some(team=>team.playoff_odds!=null || team.bye_odds!=null || team.title_odds!=null)
      ? 'Odds can round to 0% or 100%. Official clinching and elimination follow league results.' : '',
    missingOutlook ? 'A dash means the estimate is unavailable.' : '',
  ].filter(Boolean).join(' ');
  const tableRows = (items, format) => items.map((team,i)=>
    `<li><span class="weekly-rank">${i+1}</span><strong class="weekly-name">${h(team.name)}</strong><span>${format(team)}</span></li>`).join('');
  const standings = issue.teams.filter(team=>team.record).sort((a,b)=>actualWins(b)-actualWins(a)
    || b.points_per_game-a.points_per_game || a.id.localeCompare(b.id));
  const allPlay = issue.teams.filter(team=>team.all_play!=null).sort((a,b)=>b.all_play-a.all_play || b.points_per_game-a.points_per_game);
  const landscape = standings.length && allPlay.length ? `<div class="weekly-landscape"><div><h4>Head-to-head</h4><ol>${tableRows(standings,record)}</ol></div><div><h4>All-play</h4><ol>${tableRows(allPlay,team=>pct(team.all_play))}</ol></div></div>` : '';
  const lateRace = left>0 && left<=3;
  const showPulse = !playoff && (lateRace || (left===0 && completeOdds));
  if (lateRace && bubble.length>1) {
    stories.unshift(['The bubble','Where the odds are closest',bubble.map(t=>`${t.name} ${pct(t.playoff_odds)}`).join(' · ')]);
  }
  const raceField=weeklyRaceField(issue.playoff_race_field,teams,h,left);
  const paths = !raceField && left===1 && bubble.length ? bubble.slice(0,3).map(team=>{
    const game=issue.matchups.find(g=>g.a===team.id||g.b===team.id);
    if (!game) return '';
    const other=teams.get(game.a===team.id?game.b:game.a);
    const recordAfterWin=team.record ? [team.record[0]+1,...team.record.slice(1)].join('–') : '';
    const contenders=bubble.filter(t=>t!==team).map(t=>t.name);
    const verified = issue.playoff_routes?.[team.id];
    const help = verified ? verified.length
      ? `For a path without a points tiebreak, root for ${verified.map(row=>`${teams.get(row.winner).name} over ${teams.get(row.loser).name}`).join(' and ')}.`
      : 'That’s enough on record.'
      : contenders.length ? `Then watch ${contenders.join(' and ')}.` : 'Check the other finals before celebrating.';
    return `<article class="weekly-card weekly-route"><div class="weekly-card-head"><p class="weekly-kicker">Modeled playoff odds</p><strong>${pct(team.playoff_odds)}</strong></div><h4>${h(team.name)}</h4><p>${h(`First job: beat ${other.name}${recordAfterWin?` to ${left===1?'finish':'move to'} ${recordAfterWin}`:''}. ${help}`)}</p></article>`;
  }).join('') : '';
  const shot=issue.longest_shot;
  const longestShot=weeklyLongestShot(shot,teams,pct,h);
  const earlyRace=weeklyLateRace(issue.late_race_story,teams,h,left>1?(issue.playoff_race_field?.week??issue.preview_week):null);
  const closer=(paths||longestShot||earlyRace||raceField) ? `<section class="weekly-section" data-weekly-section="The final stretch"><p class="weekly-kicker">The final stretch</p><h3>${left===1?'The last tickets':'The race to the bracket'}</h3><div class="weekly-recap-list">${earlyRace}${paths}</div>${raceField}${longestShot}${longestShot?'<p class="weekly-chart-source">Rounded odds aren’t a clinch. The example is hypothetical.</p>':''}</section>` : '';
  const scheduleTake = helped?.schedule_effect>0 && squeezed
    ? `${helped.name} has ${actualWins(helped)} wins against ${number(actualWins(helped)-helped.schedule_effect,2)} by all-play. ${squeezed.name} has ${actualWins(squeezed)} against ${number(actualWins(squeezed)-squeezed.schedule_effect,2)}. Same standings page, very different weeks.` : '';
  const byes = (playoff?.byes || []).filter(id=>teams.has(id));
  const bracketCover = playoff ? `<div class="weekly-bracket-cover" aria-label="The playoff bracket">${issue.matchups.map(game=>`<span>${name(game.a)} vs ${name(game.b)}</span>`).join('')}${byes.map(id=>`<span>Bye · ${name(id)}</span>`).join('')}</div>` : '';
  const draft = playoff ? weeklyDraftBoard(issue.draft_board,h,playoff.draft_story,playoff.final?[teams.get(issue.matchups[0].a).name,teams.get(issue.matchups[0].b).name]:null) : '';
  const offseason = playoff ? weeklyOffseason(issue,h) : '';
  const cover = `<article class="weekly-edition" data-weekly-date="${h(date)}" data-weekly-issue="${issue.season} · ${week}" data-weekly-ranking-phase="${h(issue.ranking_phase || "")}"><header class="weekly-cover"><p class="weekly-kicker">${issue.season} / ${week} / ${playoff||playoffOnly?'Playoff edition':issue.preview_week?'Preview':'Review'}</p><h2>THE FSFFL<br>WEEKLY</h2><h3>${lead}</h3>${playoff?.editorial?.deck?`<p class="weekly-cover-deck">${h(playoff.editorial.deck)}</p>`:''}${bracketCover}<p class="weekly-date">${h(issue.league)} · ${date}</p><button class="weekly-print" type="button" data-print-weekly>Save PDF</button></header>`;
  const recapSection = `<section class="weekly-section weekly-game-recap" data-weekly-section="The recap"><p class="weekly-kicker">${issue.recap_week?`Week ${issue.recap_week} recap`:'Recap'}</p><h3>${playoff?.last_round_label?h(playoff.last_round_label)+' recap':playoffOnly?'Playoff recap':'The week that was'}</h3><div class="weekly-recap-list">${recap||(playoffOnly?'<p>Verified playoff results are unavailable.</p>':'<p>A complete final-score slate is unavailable.</p>')}</div>${afterRound?weeklyTitleRace(issue,teams):''}</section>`;
  const hardwareSection = hardware?`<section class="weekly-section" data-weekly-section="The Weekly Hardware"><p class="weekly-kicker">From the scorebook</p><h3>The Weekly Hardware</h3><div class="weekly-recap-list weekly-hardware">${hardware}</div></section>`:'';
  const bracketSection = matchups || (playoff || playoffOnly
    ? `<section class="weekly-section" data-weekly-section="The bracket"><h3>The bracket</h3>${path || '<p>Verified playoff matchups are unavailable.</p>'}</section>`
    : '<section class="weekly-section"><h3>Upcoming matchups</h3><p>No unplayed regular-season slate is available.</p></section>');
  if (playoff?.final && !playoff.champion && issue.matchups.length===1) {
    const board=draft||'<section class="weekly-section" data-weekly-section="The draft board"><h3>The draft board</h3>Verified draft positions and holdings unavailable.</section>';
    return weeklyFinalSpecial(issue,teams,date,path)+board+offseason+'</article>';
  }
  if (playoffOnly) return `${cover}${recapSection}${bracketSection}${hardwareSection}${draft}${offseason}</article>`;
  return `${cover}
    <section class="weekly-section weekly-lead" data-weekly-section="The lead"><h3>The lead</h3>${left>0?`<p class="weekly-intro">${left} regular-season ${left===1?'week remains':'weeks remain'}.</p>`:''}<div class="weekly-stories">${stories.map(([tag,title,body])=>`<div class="weekly-story"><span class="weekly-kicker">${h(tag)}</span><p><strong>${h(title)}</strong><br>${h(body)}</p></div>`).join('')}</div><p class="weekly-kicker">${finalRank?rankingTitle:resultsRanking?'The order · Results / 100':'The order · Power / 100'}</p>${finalRank?'<p class="weekly-note">Final order after the regular season. The rankings end here; the next issue follows the bracket.</p>':''}${resultsRanking?'<p class="weekly-note">Every team uses the same regular-season results basis. This issue is not compared to projection-based rankings.</p>':''}<div class="weekly-order" style="--weekly-order-rows:${Math.max(1,Math.ceil(issue.teams.length/2))}">${order}</div>${ranked.length?'':'<p class="weekly-note">Power rankings need a full set of weekly projections and completed results.</p>'}<p class="weekly-chart-source">Inside · ${issue.teams.length} team profiles${showPulse?' · playoff pulse':''}${issue.recap_week?` · Week ${issue.recap_week} recap`:''}${issue.matchups.length?` · ${issue.matchups.length} matchup previews`:''}</p></section>
    ${profilePages}
    <section class="weekly-section" data-weekly-section="The landscape"><p class="weekly-kicker">The landscape</p><h3>Standings vs. strength</h3><p class="weekly-note">Standings count the opponent you drew. All-play compares your score with everyone else that week.</p>${landscape}<h4 class="weekly-subhead">The schedule effect</h4><p class="weekly-note">Actual wins minus all-play expected wins. Ties count as half a win.</p>${schedule||'<p class="weekly-note">No complete scored weeks.</p>'}${scheduleTake?`<p class="weekly-chart-source">${h(scheduleTake)}</p>`:''}</section>
    ${showPulse?`<section class="weekly-section" data-weekly-section="The pulse"><p class="weekly-kicker">The pulse</p><h3>Playoff pulse</h3>${raceLine?`<p>${h(raceLine)}</p>`:''}<table class="weekly-pulse" aria-label="Playoff pulse"><thead><tr><th scope="col">Team<span class="weekly-pulse-compact-record">Record</span></th><th scope="col" class="weekly-pulse-number weekly-pulse-record">Record</th><th scope="col" class="weekly-pulse-number" aria-label="Projected final regular-season wins">Proj. wins</th><th scope="col" class="weekly-pulse-number weekly-pulse-playoff">Playoff</th>${showByes?'<th scope="col" class="weekly-pulse-number">Bye</th>':''}<th scope="col" class="weekly-pulse-number">Title</th></tr></thead><tbody>${race}</tbody></table>${raceNote?`<p class="weekly-note">${raceNote}</p>`:''}</section>`:''}
    ${recapSection}
    ${hardwareSection}
    ${bracketSection}${draft}${offseason}${playoff?'':closer}</article>`;
}

function stageWeeklyPrint(article, doc = document) {
  const frame = doc.createElement('main');
  frame.className = 'weekly-print-sheet';
  const copy = article.cloneNode(true);
  copy.querySelectorAll('[data-print-weekly], .weekly-pdf-status, a.weekly-print').forEach(node => node.remove());
  const cover = copy.querySelector('.weekly-cover');
  const sections = [...copy.querySelectorAll(':scope > section')];
  const rail = (className, left, right) => {
    const row = doc.createElement('div');
    row.className = className;
    for (const value of [left,right]) {
      const span = doc.createElement('span');
      span.textContent = value;
      row.append(span);
    }
    return row;
  };
  copy.replaceChildren(...sections.map((section,index)=>{
    const page = doc.createElement('div');
    page.className = 'weekly-page';
    const label = section.dataset.weeklySection || section.querySelector('.weekly-kicker')?.textContent || 'The Weekly';
    if (!index && copy.classList?.contains('wf-edition')) {
      page.classList.add('wf-front');
      page.insertAdjacentHTML('afterbegin',weeklyFieldArt().replace('<img ','<img class="wf-field" '));
      page.append(cover);
    } else if(section.classList?.contains('wf-profile')) page.classList.add('wf-feature');
    else if (index===0) page.append(cover);
    else page.append(rail('weekly-running-head','The FSFFL Weekly',copy.dataset.weeklyDate));
    page.append(section,rail('weekly-running-foot',`The FSFFL Weekly / ${copy.dataset.weeklyIssue}`,
      `${label} / ${String(index+1).padStart(2,'0')}`));
    return page;
  }));
  frame.append(copy);
  return frame;
}

function printWeeklyReport(article) {
  if (document.body.classList.contains('weekly-print-active')) return;
  const frame = stageWeeklyPrint(article);
  const title = document.title;
  const cleanup = () => {
    frame.remove();
    document.body.classList.remove('weekly-print-active');
    document.title = title;
    window.removeEventListener('afterprint',cleanup);
  };
  window.addEventListener('afterprint',cleanup,{once:true});
  document.title = `The FSFFL Weekly · ${article.dataset.weeklyIssue}`;
  document.body.append(frame);
  document.body.classList.add('weekly-print-active');
  try { window.print(); } catch (error) { cleanup(); throw error; }
}

window.fsfflWeeklyReportMarkup = weeklyReportMarkup;
const weeklyReportStyles = document.createElement('style');
weeklyReportStyles.textContent = weeklyDisplayStyle;
window.fsfflWeeklyPdfStyles = () => weeklyReportStyle +
  weeklyScreenOnlyStyle.replace(/@media screen[^{]*\{(?:[^{}]|\{[^{}]*\})*\}/g, "") + weeklyPrintLayoutStyle;
window.fsfflStageWeeklyPrint = stageWeeklyPrint;
document.head.append(weeklyReportStyles);
