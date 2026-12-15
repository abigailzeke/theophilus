"""The words of a text, as the memory searches for them."""

from mindpalace.logic.words import words


def test_the_words_are_distinct_in_lowercase_in_the_order_they_first_appear():
    assert words("Ana moved to York; ANA loves York.") == (
        "ana", "moved", "to", "york", "loves")


def test_punctuation_divides_words_and_underscores_and_digits_stay():
    assert words("snake_case, 2026-12-07 & e-mail!") == (
        "snake_case", "2026", "12", "07", "e", "mail")


def test_marks_and_joiners_stay_inside_a_word():
    hindi = "\u0928\u092e\u0938\u094d\u0924\u0947"  # namaste
    persian = "\u0645\u06cc\u200c\u062e\u0648\u0627\u0647\u0645"
    assert words(f"{hindi} {persian}") == (hindi, persian)
    assert words("Ame\u0301lie") == ("ame\u0301lie",)


def test_a_run_of_marks_or_joiners_alone_is_no_word():
    assert words("\u0301 \u200c\u200d \u094d") == ()


def test_a_text_with_no_word_gives_none():
    assert words("") == ()
    assert words("  … — ?! ") == ()
