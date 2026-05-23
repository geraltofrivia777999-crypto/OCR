import fitz
import tempfile
import logging
from pathlib import Path
from erke_parsing.config import MIN_TEXT_LENGTH, ENABLE_OCR

logging.getLogger("ppocr").setLevel(logging.ERROR)
logging.getLogger("paddle").setLevel(logging.ERROR)

_paddle_ocr = None


def _get_paddle_ocr():
    global _paddle_ocr
    if _paddle_ocr is None:
        try:
            from paddleocr import PaddleOCR
            _paddle_ocr = PaddleOCR(lang="ru")
        except Exception:
            _paddle_ocr = False
    return _paddle_ocr if _paddle_ocr is not False else None


def _ocr_page(page) -> str:
    ocr = _get_paddle_ocr()
    if ocr is None:
        return ""

    mat = fitz.Matrix(2.0, 2.0)
    pix = page.get_pixmap(matrix=mat)

    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
        f.write(pix.tobytes("png"))
        tmp_path = f.name

    try:
        result = ocr.predict(tmp_path)
        lines = []
        for item in result:
            if "rec_texts" in item:
                for txt, score in zip(item["rec_texts"], item["rec_scores"]):
                    if score > 0.4:
                        lines.append(txt)
        return "\n".join(lines)
    except Exception as e:
        print(f"    OCR error: {e}", flush=True)
        return ""
    finally:
        Path(tmp_path).unlink(missing_ok=True)


def read_pdf(file_path: str) -> dict:
    path = Path(file_path)
    if not path.exists():
        return {"text": "", "pages": [], "page_count": 0, "is_scan": True}

    doc = fitz.open(str(path))
    pages = []
    full_text_parts = []
    used_ocr = False

    for page_num in range(len(doc)):
        page = doc[page_num]
        text = page.get_text("text")

        if ENABLE_OCR and len(text.strip()) < MIN_TEXT_LENGTH:
            ocr_text = _ocr_page(page)
            if len(ocr_text.strip()) > len(text.strip()):
                text = ocr_text
                used_ocr = True

        pages.append({"page": page_num + 1, "text": text})
        full_text_parts.append(text)

    doc.close()
    full_text = "\n".join(full_text_parts)
    is_scan = len(full_text.strip()) < MIN_TEXT_LENGTH

    return {
        "text": full_text,
        "pages": pages,
        "page_count": len(pages),
        "is_scan": is_scan,
        "used_ocr": used_ocr,
    }
