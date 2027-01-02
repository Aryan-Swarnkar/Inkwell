from app.core.profanity import censor


def test_censor_masks_words_with_same_length_asterisks() -> None:
    assert censor("fuck this shit") == "**** this ****"
    assert censor("what the hell") == "what the ****"


def test_censor_is_case_insensitive_and_keeps_external_punctuation() -> None:
    assert censor("FuCk!") == "****!"
    assert censor("SHIT, really?") == "****, really?"


def test_censor_includes_extra_word_list() -> None:
    assert censor("you absolute numpty") == "you absolute ******"
    assert censor("asshat") == "******"


def test_censor_leaves_clean_text_and_empty_input_untouched() -> None:
    assert censor("") == ""
    assert censor("hello there, drawer!") == "hello there, drawer!"
    assert censor("class assignment") == "class assignment"


def test_censor_handles_nicknames_and_duplicate_suffixes() -> None:
    assert censor("Shit Head") == "**** Head"
    assert censor("Shit Head (2)") == "**** Head (2)"
    assert censor("FuCkFace") == "********"
