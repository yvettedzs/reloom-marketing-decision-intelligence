select
    cast(date as date)                              as date,
    market,
    channel,
    cast(spend_eur as double)                       as spend_eur,
    cast(impressions as bigint)                     as impressions,
    cast(platform_attributed_revenue_eur as double) as platform_revenue_eur
from {{ source('raw', 'daily_media_spend') }}
