select
    cast(date as date)              as date,
    market,
    category,
    cast(orders as bigint)          as orders,
    cast(gmv_eur as double)         as gmv_eur,
    cast(net_revenue_eur as double) as net_revenue_eur,
    cast(new_buyers as bigint)      as new_buyers
from {{ source('raw', 'daily_kpis') }}
