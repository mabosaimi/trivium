-- A thing with no name in any language of the profile.
select t.id
from things as t
where not exists (
    select 1
    from thing_names as n
    join profile_languages as l on l.lang = n.lang
    where n.id = t.id and trim(n.name) <> ''
)
order by t.id
