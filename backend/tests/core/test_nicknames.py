import pytest

from app.core.errors import InvalidNicknameError
from app.core.nicknames import normalize_nickname


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Pencil Pete", "Pencil Pete"),
        ("  Pencil Pete  ", "Pencil Pete"),
        ("\tPencil Pete\n", "Pencil Pete"),
        ("\ufeffPencil Pete\ufeff", "Pencil Pete"),
        ("\u00a0Pencil Pete\u3000", "Pencil Pete"),
        ("ab", "ab"),
        ("A" * 16, "A" * 16),
        ("a_b-c 123", "a_b-c 123"),
    ],
)
def test_normalize_nickname_accepts_valid_names(raw: str, expected: str) -> None:
    assert normalize_nickname(raw) == expected


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ("", "Enter a nickname."),
        ("   ", "Enter a nickname."),
        ("\ufeff\u00a0\u3000", "Enter a nickname."),
        ("x", "Use at least 2 characters."),
        ("A" * 17, "Use 16 characters or fewer."),
        ("bad!", "Use letters, numbers, spaces, underscores, or hyphens only."),
        ("tab\tname", "Use letters, numbers, spaces, underscores, or hyphens only."),
        ("line\nname", "Use letters, numbers, spaces, underscores, or hyphens only."),
        ("\u0085Pete", "Use letters, numbers, spaces, underscores, or hyphens only."),
        ("\u001cPete", "Use letters, numbers, spaces, underscores, or hyphens only."),
        ("\u200bPete", "Use letters, numbers, spaces, underscores, or hyphens only."),
        (
            "Pete\ufeffPete",
            "Use letters, numbers, spaces, underscores, or hyphens only.",
        ),
    ],
)
def test_normalize_nickname_rejects_invalid_names(raw: str, message: str) -> None:
    with pytest.raises(InvalidNicknameError) as exc_info:
        normalize_nickname(raw)

    assert exc_info.value.code == "invalid_nickname"
    assert exc_info.value.status_code == 422
    assert exc_info.value.message == message
