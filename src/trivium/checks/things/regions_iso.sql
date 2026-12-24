-- A region that is not a country code of two capital letters.
select id, region
from (select id, unnest(regions) as region from things)
where region is null or not regexp_full_match(region, '[A-Z]{2}')
order by id, region
