// Presentation readers for Franchise and Players. All measures arrive from the active publication.
window.fsfflEdition = (() => {
  const {esc, fmt} = window.fsfflMobile;
  const supportedPositions = new Set(['QB', 'RB', 'WR', 'TE']);

  function positionTile(position) {
    const color = supportedPositions.has(position) ? position : 'other';
    return '<i class="ed-tile" data-position="' + color + '">' + esc(position || '—') + '</i>';
  }

  function masthead({section, title, context, metrics = '', team = false}) {
    const initials = (title || '').trim().split(/\s+/).slice(0, 3).map(word => word[0]).join('');
    const mark = team ? '<span class="ed-crest" aria-hidden="true">' + esc(initials) + '</span>' :
      '<span class="ed-scout-mark" aria-hidden="true"></span>';
    return '<header class="ed-mast ' + (team ? 'ed-team' : 'ed-players') + '">' +
      '<div class="ed-mast-copy"><small>' + esc(section) + '</small><h1>' + esc(title) +
      '</h1><p>' + esc(context) + '</p></div>' + mark + metrics + '</header>';
  }

  function positionRooms(rows) {
    const ready = rows.filter(row => row.status === 'ready' && Number.isInteger(row.league_rank) &&
      Number.isInteger(row.team_count) && row.league_rank > 0 && row.league_rank <= row.team_count);
    if (!ready.length) return '<p>Room rankings are awaiting a complete league comparison.</p>';
    return '<div class="ed-rooms">' + ready.map(row => {
      const room = row.position === 'SUPERFLEX' ? 'SF' : row.position;
      return '<button type="button" data-franchise-current-slot="' + esc(row.position) +
        '"><span>' + esc(room) + '</span><b>#' + row.league_rank + '</b><small>of ' +
        row.team_count + '</small></button>';
    }).join('') + '</div>';
  }

  function lineupField(view) {
    const players = (view.players || []).filter(player => player.projected_starter === true);
    if (!players.length) return '';
    const rooms = new Map();
    for (const player of players) {
      const position = player.position || 'Unlisted';
      if (!rooms.has(position)) rooms.set(position, []);
      rooms.get(position).push(player);
    }
    return '<section class="ed-field"><header><small>Projected starters</small><h3>On the field</h3></header>' +
      [...rooms].map(([position, group]) => '<div class="ed-field-room"><b>' + esc(position) +
        '</b><div>' + group.map(player => '<button type="button" data-player-intelligence-id="' +
          esc(player.player_id) + '" data-pi-owner-team-id="' + esc(view.team_id) + '"><strong>' +
          esc(player.full_name) + '</strong><small>' + esc(player.projected_lineup_slot || position) +
          ' · ' + fmt(player.season_fantasy_points_projection, 1) + ' pts</small></button>').join('') +
        '</div></div>').join('') + '<footer>Projected full-season fantasy points</footer></section>';
  }

  // Compare only matching annual observations. Keep actuals and forecast medians separate.
  function annualComparison(players, series) {
    const rows = new Map();
    series.forEach((observations, index) => {
      for (const {year, basis, points} of observations) {
        if (!Number.isInteger(year) || !Number.isFinite(points)) continue;
        const key = year + basis;
        if (!rows.has(key)) rows.set(key, {year, basis, values:[null, null]});
        rows.get(key).values[index] = points;
      }
    });
    if (!rows.size) return '<p>Annual observations are unavailable for this pair.</p>';
    const sorted = [...rows.values()].sort((a,b) => a.year - b.year || a.basis.localeCompare(b.basis));
    const scale = Math.max(1, ...sorted.flatMap(row => row.values.map(value => Math.abs(value ?? 0))));
    const body = sorted.map(({year, basis, values}) => '<tr><th scope="row">' + year +
      '<small>' + esc(basis) + '</small></th>' + values.map(value => '<td>' + fmt(value,1) +
        (value !== null && value >= 0 ? '<i aria-hidden="true" style="width:' + (100*value/scale) + '%"></i>' : '') +
      '</td>').join('') + '</tr>').join('');
    return '<table class="ed-annual"><caption>Annual fantasy points · league scoring</caption><thead><tr><th>Season</th>' +
      players.map(name => '<th scope="col">' + esc(name) + '</th>').join('') + '</tr></thead><tbody>' + body +
      '</tbody></table><p>A dash marks a missing observation.</p>';
  }
  return {masthead, positionRooms, lineupField, positionTile, annualComparison};
})();
