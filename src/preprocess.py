"""Clean the user's text before the conversation logic sees it.

Task 1 owns this file. It does not decide the trip and it does not call tools.
"""

# The six cities named in the architecture. We only fix capitalisation.
# Task 2 owns the fares. This dictionary is not a second fare table.
CITY_NAMES = {
    "bengaluru": "Bengaluru",
    "mumbai": "Mumbai",
    "delhi": "Delhi",
    "jaipur": "Jaipur",
    "goa": "Goa",
    "chennai": "Chennai",
}

# The architecture limits one turn to 1000 characters.
MAX_CHARS = 1000


class PreprocessError(Exception):
    """The turn is rejected before any session state is written."""


def preprocess(text: str) -> str:
    """Trim the text, collapse spaces, and fix city capitalisation.

    Raises PreprocessError when the turn is empty or too long.
    The API turns that into HTTP 422 and does not save the turn.
    """
    if text is None:
        raise PreprocessError("Please type a message.")

    # "to   Jaipur" becomes "to Jaipur" so later matching is simple.
    cleaned = " ".join(str(text).split())
    if cleaned == "":
        raise PreprocessError("Please type a message.")
    if len(cleaned) > MAX_CHARS:
        raise PreprocessError(
            "Please keep the message under %s characters." % MAX_CHARS
        )

    words = []
    for word in cleaned.split(" "):
        bare = word.strip(",.?!")
        canonical = CITY_NAMES.get(bare.lower())
        if canonical is None:
            words.append(word)
        else:
            words.append(word.replace(bare, canonical))
    return " ".join(words)
