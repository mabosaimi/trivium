-- A name too long to show, or holding a tab or a line break.
select id, lang, name
from thing_names
where length(name) > 80 or regexp_matches(name, '[\t\n\r]')
order by id, lang
