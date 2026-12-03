select
    cast(date_trunc('week', date) as date) as week_start,
    market,
    category,
    sum(orders)          as orders,
    sum(gmv_eur)         as gmv_eur,
    sum(net_revenue_eur) as net_revenue_eur,
    sum(new_buyers)      as new_buyers,
    count(distinct date) as days_in_week
from {{ ref('stg_kpis') }}
group by 1, 2, 3
