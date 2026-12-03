with de_search as (
    select 'de_search' as test_id, * from {{ source('raw', 'geo_test_de_search_daily') }}
),

fr_tv as (
    select 'fr_tv' as test_id, * from {{ source('raw', 'geo_test_fr_tv_daily') }}
)

select
    test_id,
    cast(date as date)              as date,
    region_id,
    test_group,
    cast(net_revenue_eur as double) as net_revenue_eur,
    cast(spend_eur as double)       as spend_eur
from (
    select * from de_search
    union all
    select * from fr_tv
)
