import re
from typing import Optional


def _first_match(pattern: str, text: str, group: int = 1, flags=re.IGNORECASE) -> Optional[str]:
    m = re.search(pattern, text, flags)
    return m.group(group).strip() if m else None


def extract_iin(text: str) -> Optional[str]:
    patterns = [
        r'ИИН[:\s]*(\d{12})',
        r'ЖСН\s*/?\s*ИИН[:\s]*(\d{12})',
        r'идентификационный\s+номер[:\s]*(\d{12})',
        r'ЖСН/ИИН\s+(\d{12})',
        r'ИИН\s+(\d{12})',
    ]
    for p in patterns:
        val = _first_match(p, text)
        if val and len(val) == 12 and val.isdigit():
            return val
    all_12 = re.findall(r'\b(\d{12})\b', text)
    for candidate in all_12:
        if not candidate.startswith(('18', '19', '20', '24')):
            return candidate
    return None


_CYR = r'А-ЯЁӘҒҚҢӨҰҮІа-яёәғқңөұүі'
_W = f'[{_CYR}]'
_WW = f'{_W}[{_CYR}]+'
_NAME3 = f'({_WW}\\s+{_WW}\\s+{_WW})'
_NAME2 = f'({_WW}\\s+{_WW}(?:\\s+{_WW})?)'


def extract_fio(text: str, doc_type: str) -> Optional[str]:
    if doc_type == "contract":
        patterns = [
            r'гражданин[а-яёә]*\s+' + _NAME3 + r'\s*,?\s*ИИН',
            r'«Пациент»[^' + _CYR + r']*' + _NAME3,
            r'и\s+гражданин[а-яёә]*\s+' + _NAME3,
            r'и\s+' + _NAME3 + r'\s*,\s*ИИН',
        ]
    elif doc_type == "vkk":
        patterns = [
            r'Выдана\s+физическому\s+лицу\s*\n?\s*' + _NAME3,
            r'Жеке\s+тұлғаға\s+берілді[^' + _CYR + r']*' + _NAME3,
            r'физическому\s+лицу\s*\n?\s*' + _NAME3,
            r'берілді\s*\n?\s*' + _NAME2,
            r'физическому\s+лицу\s*\n?\s*' + _NAME2,
        ]
    else:
        patterns = [
            _NAME3 + r'\s*,?\s*ИИН',
        ]

    for p in patterns:
        val = _first_match(p, text, flags=re.MULTILINE)
        if val:
            return val
    return None


_FNAME_SUFFIXES = re.compile(
    r'\s*(?:дог|договор|вкк|заключение|приложение|scan|compressed|copy)\s*\.?\s*$',
    re.IGNORECASE
)

def extract_fio_from_filename(filename: str) -> Optional[str]:
    m = re.search(r'Smile2024_n-?\d+_(.+?)(?:\s*\(\d+\))?\.pdf', filename, re.IGNORECASE)
    if m:
        parts = m.group(1).replace('_', ' ').strip()
        return parts
    name = re.sub(r'\.\w+$', '', filename)
    name = re.sub(r'^\d+_', '', name)
    name = name.replace('_', ' ').strip()
    name = re.sub(r'\s*\(\d+\)\s*$', '', name)
    name = _FNAME_SUFFIXES.sub('', name).strip()
    name = re.sub(r'^(?:вкк|заключение|договор|приложение)\s+', '', name, flags=re.IGNORECASE).strip()
    name = re.sub(r'\s*\d{8,}.*$', '', name).strip()
    m = re.search(r'([А-ЯЁӘҒҚҢӨҰҮІа-яёәғқңөұүі]+(?:[-\s]+[А-ЯЁӘҒҚҢӨҰҮІа-яёәғқңөұүі]+){1,3})', name)
    if m:
        result = m.group(1).strip()
        if len(result.split()) >= 2:
            return result
    return None


def extract_vkk_number(text: str) -> Optional[str]:
    patterns = [
        r'Заключение\s+ВКК\s*№\s*([\d\w-]+)',
        r'ВКК\s*№\s*([\d\w-]+)',
        r'Заключение\s+врачебной\s+комиссии\s*№\s*([\d\w-]+)',
        r'врачебн\w*\s+комисс\w*\s*№\s*([\d\w-]+)',
    ]
    for p in patterns:
        val = _first_match(p, text)
        if val:
            return val
    return None


def extract_vkk_date(text: str) -> Optional[str]:
    months_map = {
        'января': '01', 'февраля': '02', 'марта': '03', 'апреля': '04',
        'мая': '05', 'июня': '06', 'июля': '07', 'августа': '08',
        'сентября': '09', 'октября': '10', 'ноября': '11', 'декабря': '12',
        'қаңтар': '01', 'ақпан': '02', 'наурыз': '03', 'сәуір': '04',
        'мамыр': '05', 'маусым': '06', 'шілде': '07', 'тамыз': '08',
        'қыркүйек': '09', 'қазан': '10', 'қараша': '11', 'желтоқсан': '12',
        'январь': '01', 'февраль': '02', 'март': '03', 'апрель': '04',
        'май': '05', 'июнь': '06', 'июль': '07', 'август': '08',
        'сентябрь': '09', 'октябрь': '10', 'ноябрь': '11', 'декабрь': '12',
    }

    m = re.search(r'ВКК\s*№[\d\w-]+\s+от\s+(\d{2}\.\d{2}\.\d{4})', text)
    if m:
        return m.group(1)

    m = re.search(
        r'от\s*[«"]?\s*(\d{1,2})\s*[»"]?\s*(\w+)\s+(\d{4})\s*года',
        text, re.IGNORECASE
    )
    if m:
        day = m.group(1).zfill(2)
        month_word = m.group(2).lower()
        year = m.group(3)
        for k, v in months_map.items():
            if k.startswith(month_word[:3]) or month_word.startswith(k[:3]):
                return f"{day}.{v}.{year}"
        return f"{day}.??.{year}"

    return None


def extract_contract_number(text: str) -> Optional[str]:
    patterns = [
        r'ДОГОВОР\s*№\s*(\d+)',
        r'Договор\s*№?\s*(\d+)',
        r'договор\s*[NnNо№]\s*(\d+)',
    ]
    for p in patterns:
        val = _first_match(p, text)
        if val:
            return val
    return None


def extract_sum(text: str) -> Optional[str]:
    patterns = [
        r'Итого\s+к\s+оплате[:\s]*([\d\s]+)\s*\(',
        r'Итого\s+к\s+оплате[:\s]*([\d\s]+)\s*тенге',
        r'[Сс]умма\s+стоматологических\s+услуг\s+составляет\s+([\d\s]+)',
        r'(?:сумма|итого)[:\s]*([\d\s]+)\s*\(.*?тенге',
        r'([\d\s]{4,})\s*\([а-яёА-ЯЁ\s]+\)\s*тенге',
    ]
    for p in patterns:
        val = _first_match(p, text)
        if val:
            cleaned = re.sub(r'\s+', '', val)
            if cleaned.isdigit() and int(cleaned) > 1000:
                return cleaned
    return None


def extract_clinic(text: str, folder_name: str = "") -> Optional[str]:
    patterns = [
        r'ТОО\s*[«"]\s*([^»"]+?)\s*[»"]',
        r'ЖШС\s*[«"]\s*([^»"]+?)\s*[»"]',
        r'клиника\s*[«"]\s*([^»"]+?)\s*[»"]',
        r'[«"]\s*((?:Art|Smile|Дент|Стом)[^»"]*?)\s*[»"]',
    ]
    clinics_found = []
    for p in patterns:
        matches = re.findall(p, text, re.IGNORECASE)
        clinics_found.extend(matches)

    if clinics_found:
        return clinics_found[0].strip()
    if folder_name:
        m = re.search(r'\d+\s+(.+)', folder_name)
        if m:
            return m.group(1).strip()
    return None


def extract_chairman(text: str) -> Optional[str]:
    _NAME = r'([А-ЯЁӘҒҚҢӨҰҮІа-яёәғқңөұүі][А-ЯЁӘҒҚҢӨҰҮІа-яёәғқңөұүі]+\s+[А-ЯЁӘҒҚҢӨҰҮІа-яёәғқңөұүі][А-ЯЁӘҒҚҢӨҰҮІа-яёәғқңөұүі]+(?:\s+[А-ЯЁӘҒҚҢӨҰҮІа-яёәғқңөұүі][А-ЯЁӘҒҚҢӨҰҮІа-яёәғқңөұүі]+)?)'
    patterns = [
        r'Председатель\s+врачебной\s+комиссии[:\s]*\n?\s*' + _NAME,
        r'Комиссия\s+торағасы\s*\(Председатель\s+комиссии\)\s*\n?\s*' + _NAME,
        r'\(Председатель\s+комиссии\)\s*' + _NAME,
        r'[Пп]ред[а-яА-ЯёЁ]*тель[^А-ЯЁӘ\n]{0,30}комисс[а-яА-ЯёЁ]*[^А-ЯЁӘ\n]{0,10}' + _NAME,
        r'торағ[а-яА-ЯёЁә]*\s*\([^)]*[Пп]ред[^)]*комисс[^)]*\)\s*' + _NAME,
        r'Председатель[^А-ЯЁӘ\n]*\n?\s*' + _NAME,
        r'Председатель[^А-ЯЁӘ]*' + _NAME,
    ]
    for p in patterns:
        val = _first_match(p, text, flags=re.MULTILINE)
        if val and len(val.split()) >= 2:
            return val
    return None


def extract_secretary(text: str) -> Optional[str]:
    _NAME = r'([А-ЯЁӘҒҚҢӨҰҮІа-яёәғқңөұүі][А-ЯЁӘҒҚҢӨҰҮІа-яёәғқңөұүі]+\s+[А-ЯЁӘҒҚҢӨҰҮІа-яёәғқңөұүі][А-ЯЁӘҒҚҢӨҰҮІа-яёәғқңөұүі]+(?:\s+[А-ЯЁӘҒҚҢӨҰҮІа-яёәғқңөұүі][А-ЯЁӘҒҚҢӨҰҮІа-яёәғқңөұүі]+)?)'
    patterns = [
        r'Секретарь[:\s]*\n?\s*' + _NAME,
        r'Хатшы\s*\(Секретарь\)\s*\n?\s*' + _NAME,
        r'\(Секретарь\)\s*' + _NAME,
        r'[Сс]екретар[а-яА-ЯёЁь]*[^А-ЯЁӘ\n]{0,10}' + _NAME,
    ]
    for p in patterns:
        val = _first_match(p, text, flags=re.MULTILINE)
        if val and len(val.split()) >= 2:
            return val
    return None


def extract_all_fields(text: str, doc_type: str, file_name: str, folder_name: str = "") -> dict:
    fields = {}

    iin = extract_iin(text)
    if iin:
        fields["iin"] = iin

    fio = extract_fio(text, doc_type)
    if not fio:
        fio = extract_fio_from_filename(file_name)
    if fio:
        fields["fio"] = fio

    vkk_number = extract_vkk_number(text)
    if vkk_number:
        fields["vkk_number"] = vkk_number

    vkk_date = extract_vkk_date(text)
    if vkk_date:
        fields["vkk_date"] = vkk_date

    if doc_type == "contract":
        contract_number = extract_contract_number(text)
        if contract_number:
            fields["contract_number"] = contract_number

        total_sum = extract_sum(text)
        if total_sum:
            fields["sum"] = total_sum

    clinic = extract_clinic(text, folder_name)
    if clinic:
        fields["clinic"] = clinic

    if doc_type == "vkk":
        chairman = extract_chairman(text)
        if chairman:
            fields["chairman"] = chairman

        secretary = extract_secretary(text)
        if secretary:
            fields["secretary"] = secretary

        if "sum" not in fields:
            total_sum = extract_sum(text)
            if total_sum:
                fields["sum"] = total_sum

    return fields
