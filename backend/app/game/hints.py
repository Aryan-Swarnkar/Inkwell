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
