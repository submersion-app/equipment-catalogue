"""Name normalising, the same rule the app matches names with."""


def key(value: str) -> str:
    """Case, spaces and punctuation removed: "Perdix 2" and "perdix2" agree.

    A plus sign is a word, not punctuation: the Mares "Puck Pro +" is a
    different computer from the "Puck Pro", so it reads as "puckproplus".
    """
    return "".join(ch for ch in value.casefold().replace("+", "plus") if ch.isalnum())
