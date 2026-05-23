import sqlite3
from pathlib import Path
from erke_parsing.config import DB_PATH


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    conn = get_connection()
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS documents (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        file_path TEXT NOT NULL UNIQUE,
        file_name TEXT NOT NULL,
        folder_name TEXT,
        doc_type TEXT,
        is_scan BOOLEAN DEFAULT 0,
        text_content TEXT,
        page_count INTEGER,
        processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS extractions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        document_id INTEGER NOT NULL REFERENCES documents(id),
        field_name TEXT NOT NULL,
        raw_value TEXT,
        normalized_value TEXT,
        confidence REAL DEFAULT 1.0,
        page_number INTEGER,
        extraction_method TEXT DEFAULT 'regex'
    );

    CREATE TABLE IF NOT EXISTS cases (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        iin TEXT,
        fio TEXT,
        vkk_number TEXT,
        vkk_date TEXT,
        chairman TEXT,
        secretary TEXT,
        total_sum REAL,
        clinic TEXT,
        contract_number TEXT,
        contract_date TEXT,
        status TEXT DEFAULT 'draft',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS case_documents (
        case_id INTEGER NOT NULL REFERENCES cases(id),
        document_id INTEGER NOT NULL REFERENCES documents(id),
        match_score REAL,
        PRIMARY KEY (case_id, document_id)
    );

    CREATE TABLE IF NOT EXISTS conflicts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        case_id INTEGER REFERENCES cases(id),
        conflict_type TEXT NOT NULL,
        field_name TEXT,
        value_a TEXT,
        value_b TEXT,
        document_a_id INTEGER REFERENCES documents(id),
        document_b_id INTEGER REFERENCES documents(id),
        resolved BOOLEAN DEFAULT 0,
        resolution TEXT
    );

    CREATE INDEX IF NOT EXISTS idx_extractions_doc ON extractions(document_id);
    CREATE INDEX IF NOT EXISTS idx_extractions_field ON extractions(field_name);
    CREATE INDEX IF NOT EXISTS idx_case_docs ON case_documents(case_id);
    CREATE INDEX IF NOT EXISTS idx_cases_iin ON cases(iin);
    """)
    conn.commit()
    conn.close()


def insert_document(conn, file_path: str, file_name: str, folder_name: str,
                    doc_type: str, is_scan: bool, text_content: str, page_count: int) -> int:
    cur = conn.execute("""
        INSERT OR IGNORE INTO documents (file_path, file_name, folder_name, doc_type, is_scan, text_content, page_count)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (file_path, file_name, folder_name, doc_type, is_scan, text_content, page_count))
    conn.commit()
    if cur.lastrowid:
        return cur.lastrowid
    row = conn.execute("SELECT id FROM documents WHERE file_path = ?", (file_path,)).fetchone()
    return row["id"]


def insert_extraction(conn, document_id: int, field_name: str, raw_value: str,
                      normalized_value: str, confidence: float = 1.0,
                      page_number: int = None, method: str = "regex"):
    conn.execute("""
        INSERT INTO extractions (document_id, field_name, raw_value, normalized_value, confidence, page_number, extraction_method)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (document_id, field_name, raw_value, normalized_value, confidence, page_number, method))
    conn.commit()


def insert_case(conn, **kwargs) -> int:
    cols = ", ".join(kwargs.keys())
    placeholders = ", ".join(["?"] * len(kwargs))
    cur = conn.execute(
        f"INSERT INTO cases ({cols}) VALUES ({placeholders})",
        list(kwargs.values())
    )
    conn.commit()
    return cur.lastrowid


def link_case_document(conn, case_id: int, document_id: int, match_score: float):
    conn.execute("""
        INSERT OR IGNORE INTO case_documents (case_id, document_id, match_score)
        VALUES (?, ?, ?)
    """, (case_id, document_id, match_score))
    conn.commit()


def insert_conflict(conn, case_id: int, conflict_type: str, field_name: str,
                    value_a: str, value_b: str, doc_a_id: int = None, doc_b_id: int = None):
    conn.execute("""
        INSERT INTO conflicts (case_id, conflict_type, field_name, value_a, value_b, document_a_id, document_b_id)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (case_id, conflict_type, field_name, value_a, value_b, doc_a_id, doc_b_id))
    conn.commit()


def get_all_extractions(conn):
    return conn.execute("""
        SELECT e.*, d.file_name, d.file_path, d.folder_name, d.doc_type
        FROM extractions e
        JOIN documents d ON e.document_id = d.id
        ORDER BY e.document_id, e.field_name
    """).fetchall()


def get_extractions_by_document(conn, document_id: int):
    return conn.execute("""
        SELECT field_name, normalized_value, confidence
        FROM extractions
        WHERE document_id = ?
    """, (document_id,)).fetchall()


def get_all_documents(conn):
    return conn.execute("SELECT * FROM documents ORDER BY id").fetchall()


def get_all_cases(conn):
    return conn.execute("SELECT * FROM cases ORDER BY id").fetchall()


def get_case_documents(conn, case_id: int):
    return conn.execute("""
        SELECT d.*, cd.match_score
        FROM case_documents cd
        JOIN documents d ON cd.document_id = d.id
        WHERE cd.case_id = ?
    """, (case_id,)).fetchall()


def get_all_conflicts(conn):
    return conn.execute("""
        SELECT c.*, ca.iin, ca.fio
        FROM conflicts c
        LEFT JOIN cases ca ON c.case_id = ca.id
        ORDER BY c.id
    """).fetchall()


def clear_cases_and_conflicts(conn):
    conn.executescript("""
        DELETE FROM conflicts;
        DELETE FROM case_documents;
        DELETE FROM cases;
    """)
    conn.commit()
