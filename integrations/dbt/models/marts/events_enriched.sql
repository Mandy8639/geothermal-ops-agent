-- Events enriched with the kind of the affected entity and the pad the
-- event belongs to, mirroring SemanticLayer._pad_of_event in
-- app/semantic.py: well events take the well's pad; equipment events
-- take the pad of their host well, or the host pad itself.
with equipment_hosts as (
    select
        e.id as equipment_id,
        case
            when w.id is not null then 'well'
            when p.id is not null then 'pad'
            when a.id is not null then 'asset'
        end as host_kind,
        coalesce(w.pad_id, p.id) as host_pad_id
    from {{ ref('stg_equipment') }} e
    left join {{ ref('stg_wells') }} w on w.id = e.attached_to
    left join {{ ref('stg_pads') }} p on p.id = e.attached_to
    left join {{ ref('stg_assets') }} a on a.id = e.attached_to
)

select
    ev.id,
    ev.kind,
    ev.severity,
    ev.status,
    ev.entity_id,
    ev.opened,
    ev.summary,
    case
        when w.id is not null then 'well'
        when eq.id is not null then 'equipment'
        when p.id is not null then 'pad'
        when a.id is not null then 'asset'
    end as entity_kind,
    case
        when w.id is not null then w.pad_id
        when eq.id is not null then h.host_pad_id
    end as pad_id
from {{ ref('stg_events') }} ev
left join {{ ref('stg_wells') }} w on w.id = ev.entity_id
left join {{ ref('stg_equipment') }} eq on eq.id = ev.entity_id
left join {{ ref('stg_pads') }} p on p.id = ev.entity_id
left join {{ ref('stg_assets') }} a on a.id = ev.entity_id
left join equipment_hosts h on h.equipment_id = ev.entity_id
