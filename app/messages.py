"""Fixed texts in every supported language."""

FALLBACK = {
    'en': "I can't confirm this from verified sources. "
          'Please ask the airport information desk or check the airport website.',
    'sk': 'Túto informáciu nemôžem potvrdiť z overených zdrojov. '
          'Obráťte sa, prosím, na informačné centrum letiska alebo navštívte web letiska.',
}

UNAVAILABLE = {
    'en': 'The assistant is temporarily unavailable. Please ask the airport information desk.',
    'sk': 'Asistent je dočasne nedostupný. Obráťte sa, prosím, na informačné centrum letiska.',
}


def text(table: dict[str, str], lang: str) -> str:
    """Pick the text for the language, English if the language is not supported."""
    return table.get(lang, table['en'])
