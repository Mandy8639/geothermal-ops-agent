-- The governed metric values, materialised: one row per
-- (metric, key) matching the default query shape of the runtime
-- semantic layer (app/semantic.py). flow_decline_pct is per-well;
-- every other metric is at the 'all' scope. This table is what
-- scripts/check_dbt_parity.py compares against the runtime layer.
select 'well_count' as metric, 'all' as key,
       cast(count(*) as double) as value
from {{ ref('stg_wells') }}

union all
select 'active_well_count', 'all', cast(count(*) as double)
from {{ ref('stg_wells') }}
where status in ('producing', 'injecting', 'monitoring')

union all
select 'total_flow_rate', 'all', round(sum(flow_rate_kg_s), 2)
from {{ ref('historian_latest') }}

union all
select 'mean_downhole_temp', 'all', round(avg(downhole_temp_c), 2)
from {{ ref('stg_historian') }}

union all
select 'flow_decline_pct', well_id, flow_decline_pct
from {{ ref('flow_decline') }}

union all
select 'open_event_count', 'all', cast(count(*) as double)
from {{ ref('events_enriched') }}
where status in ('open', 'acknowledged')

union all
select 'equipment_issue_count', 'all', cast(count(*) as double)
from {{ ref('events_enriched') }}
where status in ('open', 'acknowledged') and entity_kind = 'equipment'
