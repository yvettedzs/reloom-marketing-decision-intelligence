select
    cast(date_trunc('week', date) as date) as week_start,
    market,
    channel,
    sum(spend_eur)            as spend_eur,
    sum(impressions)          as impressions,
    sum(platform_revenue_eur) as platform_revenue_eur,
    count(distinct date)      as days_in_week
from {{ ref('stg_media_spend') }}
group by 1, 2, 3
