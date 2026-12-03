select
    cast(date_trunc('week', date) as date) as week_start,
    market,
    max(free_shipping_promo)               as free_shipping_promo
from {{ ref('stg_promotions') }}
group by 1, 2
