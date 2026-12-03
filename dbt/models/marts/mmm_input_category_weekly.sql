-- One row per market, category and week. Spend is not tagged by category,
-- so each row carries the market's total spend by channel.
select
    k.week_start,
    k.market,
    k.category,
    k.net_revenue_eur,
    k.orders,
    k.new_buyers,
    m.pool,
    m.spend_tv,
    m.spend_online_video,
    m.spend_paid_social,
    m.spend_paid_search,
    m.spend_affiliate,
    m.free_shipping_promo
from {{ ref('int_kpis_weekly') }} as k
join {{ ref('mmm_input_market_weekly') }} as m
    on k.week_start = m.week_start and k.market = m.market
