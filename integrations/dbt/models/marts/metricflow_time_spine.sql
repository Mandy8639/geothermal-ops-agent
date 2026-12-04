-- MetricFlow time spine (required by the dbt semantic layer): one row
-- per day across the window covering the corpus dates.
{{ config(materialized='table') }}

select cast(d as date) as date_day
from range(date '2025-01-01', date '2027-01-01', interval 1 day) as t(d)
