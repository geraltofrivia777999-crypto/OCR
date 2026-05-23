from collections import defaultdict
from erke_parsing import db
from erke_parsing.config import (
    SCORE_IIN, SCORE_VKK_NUMBER, SCORE_SUM, SCORE_FIO, SCORE_CLINIC,
    HIGH_MATCH_SCORE, MEDIUM_MATCH_SCORE,
)


def _get_doc_fields(conn, document_id: int) -> dict:
    rows = db.get_extractions_by_document(conn, document_id)
    fields = {}
    for row in rows:
        fields[row["field_name"]] = row["normalized_value"]
    return fields


def _fio_similarity(fio1: str, fio2: str) -> float:
    if not fio1 or not fio2:
        return 0.0
    f1 = fio1.upper().split()
    f2 = fio2.upper().split()
    if f1 == f2:
        return 1.0
    common = set(f1) & set(f2)
    if len(common) >= 2:
        return len(common) / max(len(f1), len(f2))
    return 0.0


def _compute_match_score(fields_a: dict, fields_b: dict) -> float:
    score = 0.0

    if fields_a.get("iin") and fields_b.get("iin"):
        if fields_a["iin"] == fields_b["iin"]:
            score += SCORE_IIN

    if fields_a.get("vkk_number") and fields_b.get("vkk_number"):
        if fields_a["vkk_number"] == fields_b["vkk_number"]:
            score += SCORE_VKK_NUMBER

    if fields_a.get("sum") and fields_b.get("sum"):
        if fields_a["sum"] == fields_b["sum"]:
            score += SCORE_SUM

    if fields_a.get("fio") and fields_b.get("fio"):
        sim = _fio_similarity(fields_a["fio"], fields_b["fio"])
        if sim >= 0.6:
            score += SCORE_FIO * sim

    if fields_a.get("clinic") and fields_b.get("clinic"):
        c1 = fields_a["clinic"].upper()
        c2 = fields_b["clinic"].upper()
        if c1 == c2 or c1 in c2 or c2 in c1:
            score += SCORE_CLINIC

    return score


def build_cases(conn):
    db.clear_cases_and_conflicts(conn)

    documents = db.get_all_documents(conn)
    doc_fields = {}
    for doc in documents:
        doc_fields[doc["id"]] = _get_doc_fields(conn, doc["id"])

    iin_groups = defaultdict(list)
    no_iin_docs = []

    for doc_id, fields in doc_fields.items():
        iin = fields.get("iin")
        if iin:
            iin_groups[iin].append(doc_id)
        else:
            no_iin_docs.append(doc_id)

    case_id_map = {}

    for iin, doc_ids in iin_groups.items():
        sub_cases = _split_by_vkk(doc_ids, doc_fields)

        for sub_doc_ids in sub_cases:
            merged = _merge_fields(sub_doc_ids, doc_fields)
            case_id = db.insert_case(
                conn,
                iin=merged.get("iin"),
                fio=merged.get("fio"),
                vkk_number=merged.get("vkk_number"),
                vkk_date=merged.get("vkk_date"),
                chairman=merged.get("chairman"),
                secretary=merged.get("secretary"),
                total_sum=float(merged["sum"]) if merged.get("sum") else None,
                clinic=merged.get("clinic"),
                contract_number=merged.get("contract_number"),
                contract_date=merged.get("contract_date"),
                status="confirmed",
            )
            for doc_id in sub_doc_ids:
                score = _compute_match_score(doc_fields[sub_doc_ids[0]], doc_fields[doc_id])
                db.link_case_document(conn, case_id, doc_id, max(score, SCORE_IIN))
                case_id_map[doc_id] = case_id

    existing_case_ids = list(set(case_id_map.values()))
    case_fields_cache = {}
    for cid in existing_case_ids:
        case = conn.execute("SELECT * FROM cases WHERE id = ?", (cid,)).fetchone()
        case_fields_cache[cid] = {
            "iin": case["iin"], "fio": case["fio"],
            "vkk_number": case["vkk_number"], "sum": str(int(case["total_sum"])) if case["total_sum"] else None,
            "clinic": case["clinic"],
        }

    for doc_id in no_iin_docs:
        fields = doc_fields[doc_id]
        best_case_id = None
        best_score = 0

        for existing_case_id in existing_case_ids:
            score = _compute_match_score(fields, case_fields_cache[existing_case_id])
            if score > best_score:
                best_score = score
                best_case_id = existing_case_id

        if best_score >= MEDIUM_MATCH_SCORE and best_case_id:
            db.link_case_document(conn, best_case_id, doc_id, best_score)
            _update_case_from_doc(conn, best_case_id, fields)
            if best_score < HIGH_MATCH_SCORE:
                conn.execute("UPDATE cases SET status = 'review' WHERE id = ?", (best_case_id,))
                conn.commit()
        else:
            merged = dict(fields)
            case_id = db.insert_case(
                conn,
                iin=merged.get("iin"),
                fio=merged.get("fio"),
                vkk_number=merged.get("vkk_number"),
                vkk_date=merged.get("vkk_date"),
                chairman=merged.get("chairman"),
                secretary=merged.get("secretary"),
                total_sum=float(merged["sum"]) if merged.get("sum") else None,
                clinic=merged.get("clinic"),
                contract_number=merged.get("contract_number"),
                contract_date=merged.get("contract_date"),
                status="missing_iin",
            )
            db.link_case_document(conn, case_id, doc_id, 0)


def _split_by_vkk(doc_ids: list, doc_fields: dict) -> list[list[int]]:
    vkk_groups = defaultdict(list)
    no_vkk = []

    for doc_id in doc_ids:
        vkk_num = doc_fields[doc_id].get("vkk_number")
        if vkk_num:
            vkk_groups[vkk_num].append(doc_id)
        else:
            no_vkk.append(doc_id)

    if not vkk_groups:
        return [doc_ids]

    sub_cases = list(vkk_groups.values())

    for doc_id in no_vkk:
        fields = doc_fields[doc_id]
        best_group_idx = 0
        best_score = 0
        for idx, group in enumerate(sub_cases):
            for g_doc_id in group:
                score = _compute_match_score(fields, doc_fields[g_doc_id])
                if score > best_score:
                    best_score = score
                    best_group_idx = idx
        sub_cases[best_group_idx].append(doc_id)

    return sub_cases


def _merge_fields(doc_ids: list, doc_fields: dict) -> dict:
    merged = {}
    priority_order = [
        "iin", "fio", "vkk_number", "vkk_date",
        "chairman", "secretary", "sum", "clinic",
        "contract_number", "contract_date",
    ]

    for field in priority_order:
        for doc_id in doc_ids:
            val = doc_fields[doc_id].get(field)
            if val and field not in merged:
                merged[field] = val

    return merged


def _update_case_from_doc(conn, case_id: int, fields: dict):
    case = conn.execute("SELECT * FROM cases WHERE id = ?", (case_id,)).fetchone()
    updates = {}
    for field in ["fio", "vkk_number", "vkk_date", "chairman", "secretary", "clinic", "contract_number"]:
        case_field = field if field != "sum" else "total_sum"
        if fields.get(field) and not case[case_field]:
            updates[case_field] = fields[field]

    if fields.get("sum") and not case["total_sum"]:
        updates["total_sum"] = float(fields["sum"])

    if updates:
        set_clause = ", ".join(f"{k} = ?" for k in updates)
        conn.execute(
            f"UPDATE cases SET {set_clause} WHERE id = ?",
            list(updates.values()) + [case_id]
        )
        conn.commit()
