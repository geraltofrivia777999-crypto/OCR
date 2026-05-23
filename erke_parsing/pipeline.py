import time
import gc
from pathlib import Path

from erke_parsing import db
from erke_parsing.pdf_reader import read_pdf
from erke_parsing.classifier import classify_document
from erke_parsing.extractor import extract_all_fields
from erke_parsing.normalizer import normalize_field
from erke_parsing.matcher import build_cases
from erke_parsing.conflict_detector import detect_conflicts
from erke_parsing.exporter import export_all
from erke_parsing.config import PDF_ROOT


def find_pdf_files(root: Path) -> list[Path]:
    return sorted(root.rglob("*.pdf")) + sorted(root.rglob("*.PDF"))


def run_pipeline():
    print("=" * 60)
    print("  ERKE PARSING PIPELINE")
    print("=" * 60)

    start = time.time()

    print("\n[1/6] Initializing database...")
    db.init_db()
    conn = db.get_connection()

    print("[2/6] Finding PDF files...")
    pdf_files = find_pdf_files(PDF_ROOT)
    pdf_files = [f for f in pdf_files if ".venv" not in str(f) and "output" not in str(f)]
    # deduplicate (*.pdf and *.PDF may overlap on case-insensitive FS)
    seen = set()
    unique_files = []
    for f in pdf_files:
        resolved = f.resolve()
        if resolved not in seen:
            seen.add(resolved)
            unique_files.append(f)
    pdf_files = unique_files

    print(f"    Found {len(pdf_files)} PDF files")

    print("[3/6] Processing documents...")
    processed = 0
    skipped = 0
    scan_count = 0

    for pdf_path in pdf_files:
        file_name = pdf_path.name
        folder_name = pdf_path.parent.name if pdf_path.parent != PDF_ROOT else ""

        existing = conn.execute(
            "SELECT id FROM documents WHERE file_path = ?", (str(pdf_path),)
        ).fetchone()
        if existing:
            skipped += 1
            continue

        try:
            result = read_pdf(str(pdf_path))
        except Exception as e:
            print(f"    ERROR reading {file_name}: {e}", flush=True)
            processed += 1
            continue

        is_scan = result["is_scan"]
        if is_scan:
            scan_count += 1

        doc_type = classify_document(result["text"], file_name)
        doc_id = db.insert_document(
            conn, str(pdf_path), file_name, folder_name,
            doc_type, is_scan, result["text"], result["page_count"]
        )

        try:
            fields = extract_all_fields(result["text"], doc_type, file_name, folder_name)
            for field_name, raw_value in fields.items():
                normalized = normalize_field(field_name, raw_value)
                db.insert_extraction(conn, doc_id, field_name, raw_value, normalized)
        except Exception as e:
            print(f"    ERROR extracting {file_name}: {e}", flush=True)

        processed += 1
        label = f"{'SCAN ' if is_scan else ''}{doc_type}"
        _print_progress(processed + skipped, len(pdf_files), file_name, label)

        if processed % 50 == 0:
            gc.collect()

    print(f"\n    Processed: {processed}, Skipped (already in DB): {skipped}, Scans: {scan_count}")

    print("[4/6] Building cases (matching documents)...")
    build_cases(conn)
    case_count = conn.execute("SELECT COUNT(*) FROM cases").fetchone()[0]
    print(f"    Created {case_count} cases")

    print("[5/6] Detecting conflicts...")
    detect_conflicts(conn)
    conflict_count = conn.execute("SELECT COUNT(*) FROM conflicts").fetchone()[0]
    print(f"    Found {conflict_count} conflicts")

    print("[6/6] Exporting Excel...")
    output_path = export_all(conn)
    print(f"    Saved to: {output_path}")

    conn.close()

    elapsed = time.time() - start
    print(f"\nDone in {elapsed:.1f}s")
    print("=" * 60)

    return output_path


def _print_progress(current: int, total: int, file_name: str, doc_type: str):
    pct = current / total * 100
    short_name = file_name[:50] + "..." if len(file_name) > 50 else file_name
    print(f"    [{current}/{total} {pct:.0f}%] {doc_type:15s} {short_name}", flush=True)
