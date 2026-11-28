import re

STOP_WORDS = {
    "что", "как", "какой", "какая", "какое", "какие", "чему", "где", "это",
    "для", "при", "вот", "из", "до", "от", "по", "на", "с", "и", "а", "в",
    "к", "у", "о", "же", "бы", "не", "нет", "да", "или", "если", "то",
    "канча", "кайсы", "эмне", "эмнени", "кайда", "кантип", "бул", "үчүн",
    "менен", "жана", "же", "бирок", "болсо", "анда", "жок", "бар", "да",
}

_NUMBER_PREFIX = re.compile(r"^\s*\d+\s*[\.\)]\s*")
_NON_WORD = re.compile(r"[^\w\s]+", re.UNICODE)


def normalize(text):
    value = _NUMBER_PREFIX.sub("", text or "")
    value = _NON_WORD.sub(" ", value.lower())
    return " ".join(value.split())


def fingerprint(text):
    return normalize(text)[:200]


def tokens(text):
    return {
        word for word in normalize(text).split()
        if len(word) > 2 and word not in STOP_WORDS
    }


def too_similar(first, second, limit=0.78):
    left, right = tokens(first), tokens(second)
    if not left or not right:
        return normalize(first) == normalize(second)
    return len(left & right) / len(left | right) >= limit


def validate_options(options, correct_index):
    cleaned = [normalize(option) for option in options]
    if not all(cleaned):
        return "среди вариантов есть пустой"
    if len(set(cleaned)) != len(cleaned):
        return "варианты ответа повторяются"
    if not 0 <= correct_index < len(options):
        return "неверный номер правильного ответа"
    return None
