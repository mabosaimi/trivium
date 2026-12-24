-- A name or accepted spelling that holds every word of a banned keyword.
select t.id, t.text, b.keyword
from thing_words as t
join banned_words as b on b.word = t.word
group by t.id, t.text, b.keyword
having count(distinct b.word) = (select count(*) from banned_words as k where k.keyword = b.keyword)
order by t.id, t.text, b.keyword
