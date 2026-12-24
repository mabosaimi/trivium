-- A thing in a category the profile does not list. The anti join keeps a thing with no category.
select t.id, t.category
from things as t
anti join profile_categories as c on c.category = t.category
order by t.id
