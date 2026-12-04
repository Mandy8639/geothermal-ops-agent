-- Per-well flow decline: percent change between the mean of the first
-- 3 historian days and the mean of the last 3, exactly as
-- SemanticLayer's flow_decline_pct computes it. Wells with fewer than
-- 6 readings are excluded, as in the runtime layer.
with numbered as (
    select
        well_id,
        flow_rate_kg_s,
        row_number() over (partition by well_id order by date asc) as rn_asc,
        row_number() over (partition by well_id order by date desc) as rn_desc,
        count(*) over (partition by well_id) as n
    from {{ ref('stg_historian') }}
),

agg as (
    select
        well_id,
        avg(case when rn_asc <= 3 then flow_rate_kg_s end) as first3_mean,
        avg(case when rn_desc <= 3 then flow_rate_kg_s end) as last3_mean
    from numbered
    where n >= 6
    group by well_id
)

select
    a.well_id,
    round((a.last3_mean - a.first3_mean) / a.first3_mean * 100.0, 2) as flow_decline_pct,
    (select max(date) from {{ ref('stg_historian') }}) as window_end_date
from agg a
where a.first3_mean <> 0
