-- An ID that is not a Wikidata item's: "wd:Q" and digits.
select id
from things
where id is null or not regexp_full_match(id, 'wd:Q[0-9]+')
order by id
