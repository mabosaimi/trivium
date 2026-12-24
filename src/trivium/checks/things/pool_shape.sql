-- A pool item that is not a thing, a pool holding more than its size, or a pool holding nothing.
select p.pool, 'not a thing' as fault, p.item as detail
from pool_items as p
anti join things as t on t.id = p.item
union all
select d.pool, 'over its size', count(*) || ' of ' || d.size
from pool_defs as d
join pool_items as p on p.pool = d.pool
group by d.pool, d.size
having count(*) > d.size
union all
select d.pool, 'empty', null
from pool_defs as d
anti join pool_items as p on p.pool = d.pool
order by 1, 2, 3
