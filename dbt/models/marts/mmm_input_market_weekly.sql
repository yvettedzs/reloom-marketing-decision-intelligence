with revenue as (
    select week_start, market, sum(net_revenue_eur) as net_revenue_eur
    from {{ ref('int_kpis_weekly') }}
    group by 1, 2
),

spend as (
    select
        week_start,
        market,
        sum(case when channel = 'tv'           then spend_eur else 0 end) as spend_tv,
        sum(case when channel = 'online_video' then spend_eur else 0 end) as spend_online_video,
        sum(case when channel = 'paid_social'  then spend_eur else 0 end) as spend_paid_social,
        sum(case when channel = 'paid_search'  then spend_eur else 0 end) as spend_paid_search,
        sum(case when channel = 'affiliate'    then spend_eur else 0 end) as spend_affiliate
    from {{ ref('int_media_spend_weekly') }}
    group by 1, 2
)

select
    r.week_start,
    r.market,
    m.pool,
    r.net_revenue_eur,
    s.spend_tv,
    s.spend_online_video,
    s.spend_paid_social,
    s.spend_paid_search,
    s.spend_affiliate,
    p.free_shipping_promo
from revenue as r
left join spend as s
    on r.week_start = s.week_start and r.market = s.market
left join {{ ref('int_promotions_weekly') }} as p
    on r.week_start = p.week_start and r.market = p.market
left join {{ ref('stg_markets') }} as m
    on r.market = m.market
