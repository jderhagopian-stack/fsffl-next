window.reportEsc = value => String(value ?? '').replaceAll('&', '&amp;').replaceAll('<', '&lt;');
window.reportNum = (value, digits = 1) => Number.isFinite(value) ? value.toFixed(digits) : '—';
window.reportPct = (value, digits = 1) => Number.isFinite(value) ? (100 * value).toFixed(digits) + '%' : '—';
window.reportLinePicker = () => () => '';
const teams = Array.from({length:12},(_,i)=>({
  id:String(i), name:['The Upper Deckers','The Sunday Special','The Longshot Club'][i%3]+' '+i,
  rank:i+1, power_rating:78-3*i, record:[10-i%7,3+i%7,0],
  history:Array.from({length:13},(_,w)=>({week:w+1,result:w%2?'W':'L',points:95+w+(i%4)*16})),
  recent_credit:24-i, recent_opportunities:33, points_per_game:130-2*i,
  all_play:.74-.04*i, playoff_odds:i<5?.98:(i===5?.64:i===6?.26:i===7?.1:0),
  bye_odds:.33-i/40, title_odds:.2-i/65, expected_wins:10.4-.55*i,
  schedule_effect:2.5-i/2, preview_mean:134-i
}));
const games=Array.from({length:6},(_,i)=>({a:String(2*i),b:String(2*i+1),
  a_points:[155,145,137,129,101,92][i],b_points:[79,104,120,115,99,91][i],
  a_scoring:{mean:132-i,stddev:24,low:90,high:173},b_scoring:{mean:122,stddev:20,low:82,high:154},
  a_win_estimate:.61,b_win_estimate:.39,tie_estimate:0}));
const issue = {season:2026,week:14,as_of:'2026-12-08T17:00:00Z',league:'Print regression fixture',
  preview_week:14,recap_week:13,regular_season_left:1,playoff_spots:6,has_playoff_byes:true,
  missing_weeks:[],teams,recap:games,matchups:games,
  longest_shot:{team:'0',ahead_count:6,conditional_rules:true,games:[
    {winner:'1',loser:'0',winner_points:145,loser_points:110},
    {winner:'4',loser:'5',winner_points:232,loser_points:100}
  ]}};
document.body.innerHTML=weeklyReportMarkup(issue);
window.print=()=>{};
printWeeklyReport(document.querySelector('.weekly-edition'));
document.body.setAttribute('data-staged',document.querySelectorAll('.weekly-page').length);
