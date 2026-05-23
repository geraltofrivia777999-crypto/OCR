import re
from typing import Optional


def normalize_iin(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    digits = re.sub(r'\D', '', value)
    if len(digits) == 12:
        return digits
    return None


_GARBAGE_NAMES = {
    "выдана физическому лицу", "физическому лицу", "республика казахстан",
    "ой комиссии", "комиссии", "пациент", "исполнитель",
    "стоматологическая клиника", "республикасы", "заключение",
}


def normalize_fio(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    cleaned = re.sub(r'\s+', ' ', value).strip()
    cleaned = re.sub(r'[,;.]$', '', cleaned).strip()
    if cleaned.lower() in _GARBAGE_NAMES:
        return None
    if len(cleaned) < 4:
        return None
    parts = cleaned.split()
    normalized_parts = []
    for part in parts:
        if part:
            normalized_parts.append(part[0].upper() + part[1:].lower() if len(part) > 1 else part.upper())
    result = " ".join(normalized_parts) if normalized_parts else None
    if result and result.lower() in _GARBAGE_NAMES:
        return None
    return result


def normalize_sum(value: Optional[str]) -> Optional[float]:
    if not value:
        return None
    digits = re.sub(r'[^\d]', '', str(value))
    if digits:
        amount = float(digits)
        if amount > 0:
            return amount
    return None


def normalize_vkk_number(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    cleaned = value.strip()
    cleaned = re.sub(r'^[№#NnNo]\s*', '', cleaned)
    cleaned = cleaned.strip()
    return cleaned if cleaned else None


def normalize_clinic(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    cleaned = value.strip()
    cleaned = re.sub(r'[«»"\'\"]', '', cleaned)
    cleaned = re.sub(r'\s+', ' ', cleaned).strip()
    return cleaned if cleaned else None


def normalize_field(field_name: str, value: Optional[str]) -> Optional[str]:
    if value is None:
        return None

    normalizers = {
        "iin": normalize_iin,
        "fio": normalize_fio,
        "sum": lambda v: str(int(normalize_sum(v))) if normalize_sum(v) else None,
        "vkk_number": normalize_vkk_number,
        "clinic": normalize_clinic,
        "chairman": normalize_fio,
        "secretary": normalize_fio,
    }

    normalizer = normalizers.get(field_name)
    if normalizer:
        return normalizer(value)
    return value.strip() if isinstance(value, str) else value
