select
    market,
    pool,
    cast(launch_date as date)            as launch_date,
    cast(revenue_share_of_gmv as double) as revenue_share_of_gmv
from {{ source('raw', 'markets') }}
