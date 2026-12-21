-- Diagnostic only. Run privately in psql with -v before_id=... -v after_id=...
-- A matching distribution board is necessary for using archived scoring panels
-- as a frozen-evidence witness, but is not sufficient for replay admission.
-- State identity, provenance, availability, byes, lineup rules and effective
-- transaction clocks must be validated separately.
WITH artifacts AS (
    SELECT id, payload
    FROM fsffl.derived_artifact
    WHERE artifact_kind='current_forecast_evidence' AND scope_kind='league_state'
      AND id IN (:'before_id'::bigint, :'after_id'::bigint)
), expanded AS (
    SELECT id, f->>'player_id' AS player_id, f->>'horizon' AS horizon,
           f->'distribution' AS distribution
    FROM artifacts a
    CROSS JOIN LATERAL jsonb_array_elements(a.payload->'league_scored_forecasts') f
    WHERE f->>'metric'='fantasy_points'
), grouped AS (
    SELECT id, player_id, horizon, count(*) AS n,
           jsonb_agg(distribution ORDER BY distribution) AS distributions,
           bool_and(jsonb_typeof(distribution)='object'
                    AND jsonb_typeof(distribution->'mean')='number') AS valid
    FROM expanded GROUP BY id,player_id,horizon
), b AS (
    SELECT * FROM grouped WHERE id=:'before_id'::bigint
), a AS (
    SELECT * FROM grouped WHERE id=:'after_id'::bigint
), metrics AS (
    SELECT count(*) FILTER (WHERE b.id IS NOT NULL AND a.id IS NOT NULL) AS matched,
           count(*) FILTER (WHERE b.id IS NOT NULL AND a.id IS NOT NULL
                            AND b.distributions IS DISTINCT FROM a.distributions) AS changed,
           count(*) FILTER (WHERE b.id IS NULL) AS after_only,
           count(*) FILTER (WHERE a.id IS NULL) AS before_only,
           count(*) FILTER (WHERE coalesce(b.n,1)<>1 OR coalesce(a.n,1)<>1
                            OR coalesce(b.player_id,a.player_id) IS NULL
                            OR coalesce(b.horizon,a.horizon) IS NULL
                            OR (b.id IS NOT NULL AND b.valid IS DISTINCT FROM true)
                            OR (a.id IS NOT NULL AND a.valid IS DISTINCT FROM true)) AS ambiguous_or_invalid
    FROM b FULL JOIN a USING(player_id,horizon)
)
SELECT *, (SELECT count(*) FROM artifacts) =
           CASE WHEN :'before_id'::bigint=:'after_id'::bigint THEN 1 ELSE 2 END
           AND matched>0 AND changed=0 AND before_only=0 AND after_only=0
           AND ambiguous_or_invalid=0 AS distributions_match
FROM metrics;
