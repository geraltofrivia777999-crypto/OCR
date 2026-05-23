from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from erke_parsing import db
from erke_parsing.config import OUTPUT_DIR


HEADER_FONT = Font(bold=True, size=11, color="FFFFFF")
HEADER_FILL = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
HEADER_ALIGNMENT = Alignment(horizontal="center", vertical="center", wrap_text=True)
THIN_BORDER = Border(
    left=Side(style="thin"), right=Side(style="thin"),
    top=Side(style="thin"), bottom=Side(style="thin"),
)

CONFLICT_FILL = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")
MISSING_FILL = PatternFill(start_color="FFEB9C", end_color="FFEB9C", fill_type="solid")
OK_FILL = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")


def _apply_header(ws, headers: list):
    for col_idx, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col_idx, value=header)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = HEADER_ALIGNMENT
        cell.border = THIN_BORDER
    ws.freeze_panes = "A2"


def _auto_width(ws):
    for column_cells in ws.columns:
        max_length = 0
        column_letter = column_cells[0].column_letter
        for cell in column_cells:
            if cell.value:
                max_length = max(max_length, len(str(cell.value)))
        ws.column_dimensions[column_letter].width = min(max_length + 3, 50)


def export_all(conn):
    OUTPUT_DIR.mkdir(exist_ok=True)
    wb = Workbook()

    _export_final(wb, conn)
    _export_raw(wb, conn)
    _export_conflicts(wb, conn)
    _export_missing(wb, conn)
    _export_stats(wb, conn)

    output_path = OUTPUT_DIR / "erke_results.xlsx"
    wb.save(str(output_path))
    return output_path


def _export_final(wb: Workbook, conn):
    ws = wb.active
    ws.title = "Final"
    headers = [
        "№", "ФИО", "ИИН", "№ ВКК", "Дата ВКК",
        "Председатель ВКК", "Секретарь ВКК",
        "Сумма (тенге)", "Клиника", "№ Договора", "Статус"
    ]
    _apply_header(ws, headers)

    cases = conn.execute(
        "SELECT * FROM cases WHERE status IN ('confirmed', 'review') ORDER BY id"
    ).fetchall()

    for idx, case in enumerate(cases, 1):
        row = idx + 1
        ws.cell(row=row, column=1, value=idx).border = THIN_BORDER
        ws.cell(row=row, column=2, value=case["fio"]).border = THIN_BORDER
        ws.cell(row=row, column=3, value=case["iin"]).border = THIN_BORDER
        ws.cell(row=row, column=4, value=case["vkk_number"]).border = THIN_BORDER
        ws.cell(row=row, column=5, value=case["vkk_date"]).border = THIN_BORDER
        ws.cell(row=row, column=6, value=case["chairman"]).border = THIN_BORDER
        ws.cell(row=row, column=7, value=case["secretary"]).border = THIN_BORDER
        ws.cell(row=row, column=8, value=case["total_sum"]).border = THIN_BORDER
        ws.cell(row=row, column=9, value=case["clinic"]).border = THIN_BORDER
        ws.cell(row=row, column=10, value=case["contract_number"]).border = THIN_BORDER

        status = case["status"]
        status_cell = ws.cell(row=row, column=11, value=status)
        status_cell.border = THIN_BORDER
        if status == "confirmed":
            status_cell.fill = OK_FILL
        elif status == "review":
            status_cell.fill = MISSING_FILL

    _auto_width(ws)


def _export_raw(wb: Workbook, conn):
    ws = wb.create_sheet("Raw Extractions")
    headers = [
        "Файл", "Папка", "Тип документа", "Поле",
        "Исходное значение", "Нормализованное", "Confidence", "Метод"
    ]
    _apply_header(ws, headers)

    rows = db.get_all_extractions(conn)
    for idx, row in enumerate(rows, 2):
        ws.cell(row=idx, column=1, value=row["file_name"]).border = THIN_BORDER
        ws.cell(row=idx, column=2, value=row["folder_name"]).border = THIN_BORDER
        ws.cell(row=idx, column=3, value=row["doc_type"]).border = THIN_BORDER
        ws.cell(row=idx, column=4, value=row["field_name"]).border = THIN_BORDER
        ws.cell(row=idx, column=5, value=row["raw_value"]).border = THIN_BORDER
        ws.cell(row=idx, column=6, value=row["normalized_value"]).border = THIN_BORDER
        ws.cell(row=idx, column=7, value=row["confidence"]).border = THIN_BORDER
        ws.cell(row=idx, column=8, value=row["extraction_method"]).border = THIN_BORDER

    _auto_width(ws)


def _export_conflicts(wb: Workbook, conn):
    ws = wb.create_sheet("Conflicts")
    headers = [
        "Case ID", "ИИН", "ФИО", "Тип конфликта",
        "Поле", "Значение A", "Значение B", "Решено"
    ]
    _apply_header(ws, headers)

    conflicts = db.get_all_conflicts(conn)
    for idx, c in enumerate(conflicts, 2):
        ws.cell(row=idx, column=1, value=c["case_id"]).border = THIN_BORDER
        ws.cell(row=idx, column=2, value=c["iin"]).border = THIN_BORDER
        ws.cell(row=idx, column=3, value=c["fio"]).border = THIN_BORDER
        ws.cell(row=idx, column=4, value=c["conflict_type"]).border = THIN_BORDER
        ws.cell(row=idx, column=5, value=c["field_name"]).border = THIN_BORDER
        ws.cell(row=idx, column=6, value=c["value_a"]).border = THIN_BORDER
        ws.cell(row=idx, column=7, value=c["value_b"]).border = THIN_BORDER
        ws.cell(row=idx, column=8, value="Да" if c["resolved"] else "Нет").border = THIN_BORDER
        for col in range(1, 9):
            ws.cell(row=idx, column=col).fill = CONFLICT_FILL

    _auto_width(ws)


def _export_missing(wb: Workbook, conn):
    ws = wb.create_sheet("Missing-Incomplete")
    headers = [
        "№", "ФИО", "ИИН", "№ ВКК", "Сумма",
        "Клиника", "Статус", "Файлы"
    ]
    _apply_header(ws, headers)

    cases = conn.execute(
        "SELECT * FROM cases WHERE status IN ('incomplete', 'missing_iin') ORDER BY id"
    ).fetchall()

    for idx, case in enumerate(cases, 1):
        row = idx + 1
        docs = db.get_case_documents(conn, case["id"])
        file_names = ", ".join(d["file_name"] for d in docs)

        ws.cell(row=row, column=1, value=idx).border = THIN_BORDER
        ws.cell(row=row, column=2, value=case["fio"]).border = THIN_BORDER
        ws.cell(row=row, column=3, value=case["iin"]).border = THIN_BORDER
        ws.cell(row=row, column=4, value=case["vkk_number"]).border = THIN_BORDER
        ws.cell(row=row, column=5, value=case["total_sum"]).border = THIN_BORDER
        ws.cell(row=row, column=6, value=case["clinic"]).border = THIN_BORDER
        ws.cell(row=row, column=7, value=case["status"]).border = THIN_BORDER
        ws.cell(row=row, column=8, value=file_names).border = THIN_BORDER
        for col in range(1, 9):
            ws.cell(row=row, column=col).fill = MISSING_FILL

    _auto_width(ws)


def _export_stats(wb: Workbook, conn):
    ws = wb.create_sheet("Stats")
    headers = ["Метрика", "Значение"]
    _apply_header(ws, headers)

    total_docs = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
    text_docs = conn.execute("SELECT COUNT(*) FROM documents WHERE is_scan = 0").fetchone()[0]
    scan_docs = conn.execute("SELECT COUNT(*) FROM documents WHERE is_scan = 1").fetchone()[0]

    total_cases = conn.execute("SELECT COUNT(*) FROM cases").fetchone()[0]
    confirmed = conn.execute("SELECT COUNT(*) FROM cases WHERE status = 'confirmed'").fetchone()[0]
    review = conn.execute("SELECT COUNT(*) FROM cases WHERE status = 'review'").fetchone()[0]
    incomplete = conn.execute("SELECT COUNT(*) FROM cases WHERE status = 'incomplete'").fetchone()[0]
    missing_iin = conn.execute("SELECT COUNT(*) FROM cases WHERE status = 'missing_iin'").fetchone()[0]

    total_conflicts = conn.execute("SELECT COUNT(*) FROM conflicts").fetchone()[0]

    contracts = conn.execute("SELECT COUNT(*) FROM documents WHERE doc_type = 'contract'").fetchone()[0]
    vkks = conn.execute("SELECT COUNT(*) FROM documents WHERE doc_type = 'vkk'").fetchone()[0]
    unknowns = conn.execute("SELECT COUNT(*) FROM documents WHERE doc_type = 'unknown'").fetchone()[0]

    total_sum = conn.execute(
        "SELECT SUM(total_sum) FROM cases WHERE status = 'confirmed'"
    ).fetchone()[0] or 0

    stats = [
        ("Всего документов", total_docs),
        ("Текстовых PDF", text_docs),
        ("Сканов (без текста)", scan_docs),
        ("", ""),
        ("Тип: Договор", contracts),
        ("Тип: ВКК", vkks),
        ("Тип: Неизвестный", unknowns),
        ("", ""),
        ("Всего случаев (cases)", total_cases),
        ("Подтверждённых", confirmed),
        ("На проверке", review),
        ("Неполных", incomplete),
        ("Без ИИН", missing_iin),
        ("", ""),
        ("Конфликтов", total_conflicts),
        ("", ""),
        ("Общая сумма (подтверждённые)", f"{total_sum:,.0f} тенге"),
    ]

    for idx, (metric, value) in enumerate(stats, 2):
        ws.cell(row=idx, column=1, value=metric).border = THIN_BORDER
        ws.cell(row=idx, column=2, value=value).border = THIN_BORDER

    _auto_width(ws)
