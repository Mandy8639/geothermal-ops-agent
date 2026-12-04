-- Latest historian row per well, joined to the well's pad and type —
-- the basis for the total_flow_rate metric (sum of latest flow per well,
-- exactly as SemanticLayer computes it).
with ranked as (
    select
        h.*,
        row_number() over (partition by h.well_id order by h.date desc) as rn
    from {{ ref('stg_historian') }} h
)

select
    r.well_id,
    w.pad_id,
    w.type as well_type,
    r.date,
    r.downhole_temp_c,
    r.wellhead_pressure_bar,
    r.flow_rate_kg_s
from ranked r
join {{ ref('stg_wells') }} w on w.id = r.well_id
where r.rn = 1
