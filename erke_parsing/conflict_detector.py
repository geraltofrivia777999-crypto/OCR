from collections import defaultdict
from erke_parsing import db


def detect_conflicts(conn):
    cases = db.get_all_cases(conn)

    _check_same_iin_different_values(conn, cases)
    _check_same_vkk_different_iin(conn, cases)
    _check_same_fio_different_iin(conn, cases)
    _check_missing_fields(conn, cases)


def _check_same_iin_different_values(conn, cases):
    iin_groups = defaultdict(list)
    for case in cases:
        if case["iin"]:
            iin_groups[case["iin"]].append(case)

    for iin, group in iin_groups.items():
        if len(group) < 2:
            continue
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                a, b = group[i], group[j]

                if a["total_sum"] and b["total_sum"] and a["total_sum"] != b["total_sum"]:
                    db.insert_conflict(
                        conn, a["id"], "same_iin_different_sum", "sum",
                        str(a["total_sum"]), str(b["total_sum"])
                    )

                if a["clinic"] and b["clinic"] and a["clinic"].upper() != b["clinic"].upper():
                    db.insert_conflict(
                        conn, a["id"], "same_iin_different_clinic", "clinic",
                        a["clinic"], b["clinic"]
                    )

                if a["fio"] and b["fio"] and a["fio"].upper() != b["fio"].upper():
                    fio_a_parts = set(a["fio"].upper().split())
                    fio_b_parts = set(b["fio"].upper().split())
                    if len(fio_a_parts & fio_b_parts) < 2:
                        db.insert_conflict(
                            conn, a["id"], "same_iin_different_fio", "fio",
                            a["fio"], b["fio"]
                        )


def _check_same_vkk_different_iin(conn, cases):
    vkk_groups = defaultdict(list)
    for case in cases:
        if case["vkk_number"]:
            vkk_groups[case["vkk_number"]].append(case)

    for vkk, group in vkk_groups.items():
        if len(group) > 20:
            continue
        iins = set()
        for case in group:
            if case["iin"]:
                iins.add(case["iin"])
        if len(iins) > 1 and len(iins) <= 10:
            iins_list = list(iins)
            for i in range(len(iins_list)):
                for j in range(i + 1, len(iins_list)):
                    db.insert_conflict(
                        conn, group[0]["id"], "same_vkk_different_iin", "iin",
                        iins_list[i], iins_list[j]
                    )


def _check_same_fio_different_iin(conn, cases):
    fio_groups = defaultdict(list)
    for case in cases:
        if case["fio"]:
            fio_groups[case["fio"].upper()].append(case)

    for fio, group in fio_groups.items():
        if len(group) > 10:
            continue
        iins = set()
        for case in group:
            if case["iin"]:
                iins.add(case["iin"])
        if len(iins) > 1 and len(iins) <= 10:
            iins_list = list(iins)
            for i in range(len(iins_list)):
                for j in range(i + 1, len(iins_list)):
                    db.insert_conflict(
                        conn, group[0]["id"], "same_fio_different_iin", "iin",
                        iins_list[i], iins_list[j]
                    )


def _check_missing_fields(conn, cases):
    required = ["iin", "fio", "vkk_number"]
    for case in cases:
        for field in required:
            if not case[field]:
                if case["status"] != "missing_iin" or field != "iin":
                    conn.execute(
                        "UPDATE cases SET status = 'incomplete' WHERE id = ? AND status = 'confirmed'",
                        (case["id"],)
                    )
                    conn.commit()
