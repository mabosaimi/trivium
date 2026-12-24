-- An ID that more than one thing carries.
select id, count(*) as things
from things
group by id
having count(*) > 1
order by id
