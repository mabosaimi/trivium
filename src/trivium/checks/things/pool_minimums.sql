-- A category of a pool that holds fewer things than the pool's minimum.
with held as (
    select p.pool, t.category, count(*) as items
    from pool_items as p
    join things as t on t.id = p.item
    group by p.pool, t.category
)
select c.pool, c.category, coalesce(h.items, 0) as items, d.min_per_category
from pool_categories as c
join pool_defs as d on d.pool = c.pool
left join held as h on h.pool = c.pool and h.category = c.category
where coalesce(h.items, 0) < d.min_per_category
order by c.pool, c.category
