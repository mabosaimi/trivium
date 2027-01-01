-- A name or accepted spelling that holds every word of a banned keyword, on a thing the rules do not allow it.
select t.id, t.text, b.keyword
from thing_words as t
join banned_words as b on b.word = t.word
where not exists (select 1 from allowed_items as a where a.keyword = b.keyword and a.id = t.id)
group by t.id, t.text, b.keyword
having count(distinct b.word) = (select count(*) from banned_words as k where k.keyword = b.keyword)
order by t.id, t.text, b.keyword
