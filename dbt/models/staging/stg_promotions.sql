select
    cast(date as date)                   as date,
    market,
    cast(free_shipping_promo as integer) as free_shipping_promo
from {{ source('raw', 'daily_promotions') }}
