-- A fame that is missing or outside (0, 1].
select id, fame
from things
where fame is null or fame <= 0 or fame > 1
order by id
