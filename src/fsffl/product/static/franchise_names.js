// Current-season presentation only. Historical reports own their dated team labels.
(() => {
  let directory;
  const nameFields = [
    ['current_team_id', 'current_team_name'], ['team_id', 'display_name'], ['team_id', 'team_name'], ['id', 'name'],
    ['owner_team_id', 'owner_team_name'], ['original_team_id', 'original_team_name'],
    ['counterparty_team_id', 'counterparty_team_name'], ['focal_team_id', 'focal_team_name']
  ];

  function applyNames(row, names) {
    if (!row || typeof row !== 'object') return;
    if (Array.isArray(row)) {
      row.forEach(item => applyNames(item, names));
      return;
    }
    for (const [id, label] of nameFields) {
      if (Object.hasOwn(names, row[id]) && Object.hasOwn(row, label)) row[label] = names[row[id]];
    }
    if (row.asset_kind === 'pick' && row.pick_id && Object.hasOwn(names, row.original_team_id)) {
      row.detail = ['Originally ' + names[row.original_team_id], row.position_reason].filter(Boolean).join(' · ');
    }
    if (row.bracket_team_names) {
      for (const id of Object.keys(row.bracket_team_names)) {
        if (Object.hasOwn(names, id)) row.bracket_team_names[id] = names[id];
      }
    }
    for (const value of Object.values(row)) {
      if (value && typeof value === 'object') applyNames(value, names);
    }
  }

  async function load(context) {
    const league = context.league_id;
    const key = JSON.stringify([context.user_id, league, context.season]);
    if (directory?.key === key && Date.now() < directory.expires) return directory.promise;
    const entry = {key, expires: Date.now() + 600000};
    directory = entry;
    entry.promise = fetch('/api/franchise-names?league_id=' + encodeURIComponent(league), {
      headers: {Accept: 'application/json'}, cache: 'no-store'
    }).then(async response => {
      if (!response.ok) throw new Error();
      const result = await response.json();
      if (result.league_id !== league || !result.names) throw new Error();
      return result;
    }).catch(() => {
      entry.expires = Date.now() + 30000;
      return {};
    });
    return entry.promise;
  }

  window.fsfflNamePresentation = async function(path, payload, context) {
    if (!window.fsfflStudioEnabled || !payload) return payload;
    const isContext = Array.isArray(payload.teams) && 'user_id' in payload && 'state_id' in payload;
    if (isContext) context = payload;
    if (!/^sleeper:\d+$/.test(context?.league_id)) return payload;
    if (!isContext && !/^\/api\/(?:home$|my-team$|league\/|trade-center\/|opportunities\/|analytics\/studio$|behavioral\/profiles$|player-intelligence\/[^/]+$|players?\/)/.test(path)) return payload;
    const directory = await load(context);
    const labels = {...directory.names};
    if (isContext && directory.source) payload.franchise_name_source = directory.source;
    for (const team of context.teams || []) {
      const id = String(team.team_id);
      const prefix = context.league_id + ':team:';
      if (!Object.hasOwn(labels, id) && id.startsWith(prefix) && /^\d+$/.test(id.slice(prefix.length)))
        labels[id] = 'Team ' + id.slice(prefix.length);
    }
    applyNames(payload, labels);
    return payload;
  };
})();
