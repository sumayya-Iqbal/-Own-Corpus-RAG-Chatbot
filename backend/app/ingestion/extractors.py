
from pathlib import Path

import pymupdf
import pytesseract
from PIL import Image
from docx import Document as DocxDocument
from pypdf import PdfReader


# ==========================================
# TESSERACT CONFIGURATION
# ==========================================

# Use the installed Tesseract executable directly.
# This avoids needing to add Tesseract to Windows PATH.
pytesseract.pytesseract.tesseract_cmd = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)


# ==========================================
# PDF EXTRACTION
# ==========================================

def extract_pdf(file_path: str) -> list[dict]:
    """
    Extract PDF text page by page.

    Supports:
    1. Normal selectable PDF text.
    2. Text embedded inside scanned PDF pages.
    3. Text inside embedded PDF images.

    OCR is performed only on pages containing images.
    """

    pages = []

    # Open PDF using PyMuPDF.
    pdf_document = pymupdf.open(file_path)

    # Also use pypdf to preserve the existing text extraction approach.
    reader = PdfReader(file_path)

    try:
        for page_index, pdf_page in enumerate(pdf_document):
            page_number = page_index + 1

            # --------------------------------------
            # 1. Extract selectable PDF text
            # --------------------------------------

            page_text = (
                reader.pages[page_index].extract_text() or ""
            ).strip()

            extracted_parts = []

            if page_text:
                extracted_parts.append(page_text)

            # --------------------------------------
            # 2. Check for embedded images
            # --------------------------------------

            images = pdf_page.get_images(full=True)

            if images:
                ocr_parts = []

                # Extract each image from this PDF page.
                for image_info in images:
                    xref = image_info[0]

                    try:
                        image_data = pdf_document.extract_image(xref)

                        image_bytes = image_data["image"]

                        # Open image using Pillow.
                        import io

                        image = Image.open(
                            io.BytesIO(image_bytes)
                        )

                        # Convert image to RGB for OCR.
                        image = image.convert("RGB")

                        # Run English OCR.
                        ocr_text = pytesseract.image_to_string(
                            image,
                            lang="eng"
                        ).strip()

                        if ocr_text:
                            ocr_parts.append(ocr_text)

                    except Exception as error:
                        print(
                            f"OCR failed on page {page_number}, "
                            f"image {xref}: {error}"
                        )

                if ocr_parts:
                    extracted_parts.append(
                        "\n".join(ocr_parts)
                    )

            # --------------------------------------
            # 3. Save page text
            # --------------------------------------

            combined_text = "\n\n".join(
                part for part in extracted_parts if part.strip()
            ).strip()

            if combined_text:
                pages.append({
                    "page_number": page_number,
                    "text": combined_text,
                })

    finally:
        pdf_document.close()

    return pages


# ==========================================
# DOCX EXTRACTION
# ==========================================

def extract_docx(file_path: str) -> list[dict]:
    """Extract paragraphs from a DOCX document."""

    document = DocxDocument(file_path)

    text = "\n".join(
        paragraph.text.strip()
        for paragraph in document.paragraphs
        if paragraph.text.strip()
    )

    return [{"page_number": None, "text": text}] if text else []


# ==========================================
# DOCUMENT EXTRACTION
# ==========================================

def extract_document(file_path: str, extension: str) -> list[dict]:
    """Choose the appropriate text extractor."""

    extension = extension.lower().lstrip(".")

    if extension == "pdf":
        return extract_pdf(file_path)

    if extension == "docx":
        return extract_docx(file_path)

    raise ValueError(
        f"Unsupported file format: {extension}"
    )
