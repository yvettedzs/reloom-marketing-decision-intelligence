-- Total spend in the MMM input must equal total spend in the raw export, to the cent.
-- The test fails if this query returns a row.
with mart as (
    select sum(spend_tv + spend_online_video + spend_paid_social + spend_paid_search + spend_affiliate) as total
    from {{ ref('mmm_input_market_weekly') }}
),

raw as (
    select sum(spend_eur) as total
    from {{ ref('stg_media_spend') }}
)

select mart.total as mart_total, raw.total as raw_total
from mart, raw
where abs(mart.total - raw.total) >= 0.01
