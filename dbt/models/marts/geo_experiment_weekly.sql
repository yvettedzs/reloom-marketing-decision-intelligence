with test_design as (
    -- start date, test weeks and cooldown weeks, as in the data design spec
    select * from (values
        ('de_search', date '2026-09-07', 6, 2),
        ('fr_tv',     date '2026-05-04', 8, 4)
    ) as t(test_id, start_date, test_weeks, cooldown_weeks)
),

weekly as (
    select
        test_id,
        cast(date_trunc('week', date) as date) as week_start,
        region_id,
        test_group,
        sum(net_revenue_eur) as net_revenue_eur,
        sum(spend_eur)       as spend_eur
    from {{ ref('stg_geo_tests') }}
    group by 1, 2, 3, 4
)

select
    w.*,
    case
        when w.week_start < d.start_date then 'pre'
        when w.week_start < d.start_date + to_weeks(d.test_weeks) then 'test'
        else 'cooldown'
    end as period
from weekly as w
join test_design as d on w.test_id = d.test_id
