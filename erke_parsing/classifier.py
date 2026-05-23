import re


def classify_document(text: str, file_name: str) -> str:
    text_lower = text.lower()
    fname_lower = file_name.lower()

    vkk_text_signals = [
        "заключение врачебной комиссии",
        "заключение врачебной комиссии о направлении",
        "единовременных пенсионных выплат",
        "приложение 2",
        "председатель врачебной комиссии",
        "председатель",
        "pensionpaymentcommitteeconclusionreport",
        "дәрігерлік - консультациялық комиссияның",
        "консультациялық комиссияның қорытындысы",
    ]

    contract_text_signals = [
        "договор №",
        "договор no",
        "на оказание платных медицинских услуг",
        "предмет договора",
        "исполнитель",
        "итого к оплате",
        "пациент обязан",
        "реквизиты сторон",
    ]

    appendix_text_signals = [
        "приложение №",
        "приложение 1",
        "план лечения",
        "перечень услуг",
    ]

    fname_vkk = any(kw in fname_lower for kw in [
        "вкк", "заключение", "pensionpayment", "приложение 2", "приложение_2"
    ])
    fname_contract = any(kw in fname_lower for kw in [
        "договор", "contract", " дог", "_дог", "дог.", "дог ", "дог_",
    ])
    fname_smile = "smile2024" in fname_lower.replace(" ", "").replace("_", "")

    vkk_score = sum(1 for s in vkk_text_signals if s in text_lower)
    contract_score = sum(1 for s in contract_text_signals if s in text_lower)
    appendix_score = sum(1 for s in appendix_text_signals if s in text_lower)

    if fname_vkk:
        vkk_score += 3
    if fname_contract:
        contract_score += 3
    if fname_smile:
        contract_score += 2

    if re.search(r"заключение\s+вкк\s*№", text_lower):
        vkk_score += 2

    if vkk_score > contract_score and vkk_score > appendix_score:
        return "vkk"
    if contract_score > vkk_score and contract_score > appendix_score:
        return "contract"
    if appendix_score > 0:
        return "appendix"

    if vkk_score > 0:
        return "vkk"
    if contract_score > 0:
        return "contract"

    return "unknown"
