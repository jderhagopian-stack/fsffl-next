-- Read-only, private research inventory. Run in psql with -v family_id=...
-- Behavioral event time is NOT a verified completion time. This locates
-- pre-event State/Forecast candidates, not PIT-admitted trade experiments.
-- No payloads, owner IDs, or league IDs are emitted.
WITH trade_rows AS (
    SELECT payload->>'season' AS season,
           payload->>'league_external_id' AS external_id,
           event_id, occurred_at
    FROM fsffl.behavior_event
    WHERE league_family_id = :'family_id'
      AND payload->>'kind' = 'trade'
), valid_rows AS (
    SELECT *
    FROM trade_rows
    WHERE event_id ~ '^sleeper:[0-9]+:[0-9]+:roster:[0-9]+$'
      AND external_id = split_part(event_id, ':', 2)
      AND season ~ '^[0-9]{4}$'
), trades AS (
    SELECT season, 'sleeper:' || external_id AS league_id,
           split_part(event_id, ':', 3) AS transaction_id,
           min(occurred_at) AS event_time,
           count(*) AS sides, count(DISTINCT occurred_at) AS clocks
    FROM valid_rows
    GROUP BY 1,2,3
), flags AS (
    SELECT t.*,
           EXISTS (
               SELECT 1 FROM fsffl.state_snapshot_history s
               WHERE s.league_id=t.league_id AND s.as_of<t.event_time
           ) AS has_prior_state,
           EXISTS (
               SELECT 1 FROM fsffl.state_snapshot_history s
               JOIN fsffl.derived_artifact a
                 ON a.scope_kind='league_state' AND a.scope_id=s.state_hash
                AND a.artifact_kind='current_forecast_evidence'
               WHERE s.league_id=t.league_id AND s.as_of<t.event_time
                 AND a.computed_at<t.event_time
                 AND a.computed_at>=s.as_of
           ) AS has_prior_forecast
    FROM trades t
), seasons AS (
    SELECT season, count(*) AS distinct_trades, sum(sides) AS side_rows,
           count(*) FILTER(WHERE clocks<>1) AS inconsistent_clocks,
           count(*) FILTER(WHERE clocks=1 AND has_prior_state) AS prior_state_candidate,
           count(*) FILTER(WHERE clocks=1 AND has_prior_forecast) AS prior_forecast_candidate
    FROM flags GROUP BY season
)
SELECT *, (SELECT count(*) FROM trade_rows) -
          (SELECT count(*) FROM valid_rows) AS excluded_invalid_namespace_rows_all_seasons
FROM seasons
ORDER BY season;
