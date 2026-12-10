import re
from database import find_canary, add_leak
from ml_classifier import humanize, extract_fields

CANARY_PATTERN = re.compile(r"[#]?CANARY[:]?([A-F0-9]{16,24})", re.I)


def scan_text(text: str, source: str = "unknown"):
    """
    Ищет canary-коды в переданном тексте. Возвращает список находок.
    """
    hits = []
    codes = set(CANARY_PATTERN.findall(text))
    # дополнительно ищем по полю "Код маяка"
    codes.update(extract_fields(text).get("canary_code", "").split())
    for code in codes:
        if not code:
            continue
        code = code.upper()
        record = find_canary(code)
        if not record:
            continue
        _, human = humanize(text[:2000])
        add_leak(code, source, 1.0, raw_context=human)
        hits.append({
            "canary_code": code,
            "student": record["full_name"],
            "email": record["email"],
            "material": record["material_name"],
            "human_readable": human,
        })
    return hits