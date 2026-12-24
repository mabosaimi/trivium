from helpers import facts

from trivium.things.names import clean_title, name_in, script

MESSI = facts(
    labels={"ar": "ليونيل ميسي", "mul": "Lionel Messi"},
    aliases={"ar": ["ميسي"], "mul": ["Leo Messi", "LM10"]},
)


def test_the_page_title_is_the_name():
    singer = facts(
        labels={"ar": "محمد عبده عثمان العسيري", "mul": "لـمحمد عبده", "en": "Mohammed Abdu"},
        aliases={"ar": ["الفنان محمد عبده", "فنان العرب"], "en": ["Mohamed Abdo"]},
    )
    assert name_in(singer, "ar", "محمد عبده (مغني)") == {
        "name": "محمد عبده",
        "accept": ["محمد عبده عثمان العسيري", "الفنان محمد عبده", "فنان العرب", "لـمحمد عبده"],
    }


def test_clean_title():
    assert clean_title("تيتانيك_(فلم_1997)") == "تيتانيك" and clean_title("Paris, Texas") == "Paris, Texas"
    assert (
        clean_title("A (B) (C)") == "A (B)" and clean_title("(500) Days of Summer") == "(500) Days of Summer"
    )
    assert clean_title("(Untitled)") == "(Untitled)"


def test_a_bracket_inside_a_name_is_not_a_note():
    assert clean_title("F(x)") == "F(x)" and clean_title("F(x)_(group)") == "F(x)"
    assert clean_title(" Mercury_(planet) ") == "Mercury" and clean_title("__") == ""


def test_the_label_when_there_is_no_page():
    club = facts(labels={"ar": "نادي الهلال"}, aliases={"ar": ["الهلال السعودي", "الهلال"]})
    assert name_in(club, "ar", None) == {"name": "نادي الهلال", "accept": ["الهلال السعودي", "الهلال"]}
    assert name_in(club, "ar", " _ ") == {"name": "نادي الهلال", "accept": ["الهلال السعودي", "الهلال"]}


def test_a_shared_label_is_an_accepted_spelling_in_its_own_script():
    assert name_in(MESSI, "en", "Lionel Messi") == {"name": "Lionel Messi", "accept": ["Leo Messi", "LM10"]}
    assert name_in(MESSI, "ar", "ليونيل ميسي") == {"name": "ليونيل ميسي", "accept": ["ميسي"]}


def test_a_spelling_is_accepted_once_and_never_the_name_itself():
    film = facts(
        labels={"en": "Titanic", "mul": "Titanic"},
        aliases={
            "en": ["Titanic", "The Ship of Dreams", "Titanic 1997", "The Ship of Dreams"],
            "mul": ["Titanic 1997"],
        },
    )
    assert name_in(film, "en", "Titanic_(1997_film)") == {
        "name": "Titanic",
        "accept": ["The Ship of Dreams", "Titanic 1997"],
    }


def test_shared_label_never_names_a_thing():
    assert name_in(facts(labels={"mul": "Lionel Messi"}), "ar", None) is None


def test_no_name_without_a_page_or_a_label():
    assert name_in(facts(labels={"en": "Canis"}), "ar", None) is None
    assert name_in(facts(labels={"ar": ""}, aliases={"ar": ["كلب"]}), "ar", "") is None


def test_script():
    assert (script("نادي"), script("Real"), script("(500) Days"), script("123")) == (
        "ARABIC",
        "LATIN",
        "LATIN",
        "",
    )
    assert (script("Москва"), script("東京"), script("")) == ("CYRILLIC", "CJK", "")
