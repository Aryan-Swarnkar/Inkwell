import random
from datetime import datetime, timedelta

MIN_REVEALABLE_LETTERS = 4
REVEAL_FRACTIONS: tuple[float, ...] = (0.4, 0.6, 0.8)


def build_pattern(word: str, revealed_indices: list[int] | set[int]) -> str:
    """Letters become underscores unless revealed; spaces and hyphens stay."""
    revealed = set(revealed_indices)
    characters: list[str] = []
    for index, character in enumerate(word):
        if character.isalpha():
            characters.append(character if index in revealed else "_")
        else:
            characters.append(character)
    return "".join(characters)


def plan_reveals(word: str, rng: random.Random) -> tuple[list[int], int]:
    """Return a shuffled order of letter positions and the max reveal count."""
    positions = [index for index, character in enumerate(word) if character.isalpha()]
    rng.shuffle(positions)
    if len(positions) < MIN_REVEALABLE_LETTERS:
        return positions, 0
    return positions, len(positions) // 2


def reveal_deadlines(
    turn_started_at: datetime,
    draw_time: float,
    planned_reveals: int,
) -> list[datetime]:
    """Return the timestamps of the hint reveals for one turn."""
    slots = min(planned_reveals, len(REVEAL_FRACTIONS))
    return [
        turn_started_at + timedelta(seconds=draw_time * fraction)
        for fraction in REVEAL_FRACTIONS[:slots]
    ]
