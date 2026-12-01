import re
import cv2
import fitz
import numpy as np
import pytesseract


def deskew_and_binarize(image_bytes: bytes) -> np.ndarray:
    arr = np.frombuffer(image_bytes, np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("Unable to decode image stream for OpenCV preprocessing.")

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    blurred = cv2.GaussianBlur(gray, (3, 3), 0)
    thresh = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]

    coords = np.column_stack(np.where(thresh > 0))
    if len(coords) > 0:
        angle = cv2.minAreaRect(coords)[-1]
        angle = -(90 + angle) if angle < -45 else -angle
        if abs(angle) > 0.5:
            h, w = gray.shape[:2]
            matrix = cv2.getRotationMatrix2D((w // 2, h // 2), angle, 1.0)
            gray = cv2.warpAffine(
                gray, matrix, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE
            )

    return cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 11
    )


def extract_text_dual_path(file_bytes: bytes, filename: str) -> tuple[str, str]:
    lower_name = filename.lower()
    if lower_name.endswith(".pdf"):
        doc = fitz.open(stream=file_bytes, filetype="pdf")
        digital_text = "\n".join(page.get_text("text") for page in doc).strip()
        if len(digital_text) >= 60:
            return digital_text, "PYMUPDF_DIGITAL"

        ocr_chunks = []
        for page in doc:
            pix = page.get_pixmap(dpi=300)
            processed = deskew_and_binarize(pix.tobytes("png"))
            ocr_chunks.append(pytesseract.image_to_string(processed, config="--psm 6"))
        return "\n".join(ocr_chunks).strip(), "OPENCV_TESSERACT_PDF"

    processed = deskew_and_binarize(file_bytes)
    text = pytesseract.image_to_string(processed, config="--psm 6").strip()
    return text, "OPENCV_TESSERACT_IMAGE"


def parse_thyroid_biomarkers(raw_text: str) -> dict:
    patterns = {
        "TSH": (
            r"(?:TSH|Thyroid\s+Stimulating\s+Hormone)[^\d]{0,25}(\d+(?:\.\d+)?)",
            "mIU/L",
            0.45,
            4.50,
        ),
        "Free T4": (
            r"(?:Free\s*T4|FT4|Free\s*Thyroxine)[^\d]{0,25}(\d+(?:\.\d+)?)",
            "ng/dL",
            0.82,
            1.77,
        ),
        "Free T3": (
            r"(?:Free\s*T3|FT3|Free\s*Triiodothyronine)[^\d]{0,25}(\d+(?:\.\d+)?)",
            "pg/mL",
            2.00,
            4.40,
        ),
        "Anti-TPO": (
            r"(?:Anti[-\s]*TPO|TPOAb|Thyroid\s+Peroxidase)[^\d]{0,25}(\d+(?:\.\d+)?)",
            "IU/mL",
            0.0,
            34.0,
        ),
    }

    date_match = re.search(r"(\d{4}-\d{2}-\d{2}|\d{2}[/-]\d{2}[/-]\d{4})", raw_text)
    extracted_items = []

    for analyte, (pattern, unit, ref_low, ref_high) in patterns.items():
        match = re.search(pattern, raw_text, re.IGNORECASE)
        if match:
            val = float(match.group(1))
            flag = "HIGH" if val > ref_high else ("LOW" if val < ref_low else "NORMAL")
            extracted_items.append(
                {
                    "name": analyte,
                    "value": val,
                    "unit": unit,
                    "ref_low": ref_low,
                    "ref_high": ref_high,
                    "confidence": 0.91,
                    "flag": flag,
                }
            )
        else:
            extracted_items.append(
                {
                    "name": analyte,
                    "value": None,
                    "unit": unit,
                    "ref_low": ref_low,
                    "ref_high": ref_high,
                    "confidence": 0.0,
                    "flag": "UNKNOWN",
                }
            )

    return {
        "detected_date": date_match.group(1) if date_match else None,
        "biomarkers": extracted_items,
        "raw_text_preview": raw_text[:1000],
    }
