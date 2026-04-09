from __future__ import annotations

import re
from pathlib import Path

import pdfplumber
import pymupdf

from .models import InvoiceData, LineItem


class PDFExtractionError(Exception):
    pass


INVOICE_NO_REGEX = re.compile(
    r"(?:No\.|N[ºo]\.?)\s*(\d{3}-\d{3}-\d{9})",
    re.IGNORECASE,
)

ISSUE_DATE_REGEX = re.compile(
    r"Fecha\s*Emisi[oó]n[:\s]*([0-3]\d/[01]\d/\d{4})",
    re.IGNORECASE,
)

OBS_REGEX_PATTERNS = [
    re.compile(r"(?:Observacion|Observación)\s*#?\s*(\d+)", re.IGNORECASE),
    re.compile(r"#\s*(\d+)\s*(?:Observacion|Observación)", re.IGNORECASE),
]

LUGAR_VENTA_REGEX = re.compile(
    r"Lugar\s+Venta\s+(.+?)\s+(?:Resolucion|Resolución|ICE|Codigo|SUBTOTAL)",
    re.IGNORECASE,
)

LINE_ITEM_REGEX = re.compile(
    r"(?P<code>[A-Z0-9]{7})\s+"
    r"(?P<qty>\d+\.\d{4})\s+"
    r"(?P<desc>.*?)\s+"
    r"(?P<unit>\d+\.\d{4})\s+"
    r"(?P<discount>\d+\.\d{2})\s+"
    r"(?P<total>\d+\.\d{2})",
    re.IGNORECASE,
)

LONG_DIGIT_BLOCK_REGEX = re.compile(r"\d{30,60}")


def _extract_text_pdfplumber(pdf_path: Path) -> str:
    texts: list[str] = []
    with pdfplumber.open(str(pdf_path)) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text() or ""
            if not isinstance(page_text, str):
                page_text = str(page_text)
            texts.append(page_text)
    return "\n".join(texts).strip()


def _extract_text_pymupdf(pdf_path: Path) -> str:
    texts: list[str] = []
    doc = pymupdf.open(str(pdf_path))
    try:
        for page_number in range(len(doc)):
            page = doc.load_page(page_number)
            page_text = page.get_text("text")
            if not isinstance(page_text, str):
                page_text = str(page_text)
            texts.append(page_text)
    finally:
        doc.close()
    return "\n".join(texts).strip()


def _normalize_spaces(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _find_observacion(text: str) -> str:
    for pattern in OBS_REGEX_PATTERNS:
        match = pattern.search(text)
        if match:
            return match.group(1)
    return ""


def _find_lugar_venta(text: str) -> str:
    match = LUGAR_VENTA_REGEX.search(text)
    if not match:
        return ""

    value = _normalize_spaces(match.group(1))

    # Limpieza defensiva adicional por si aparece texto basura residual
    value = re.split(
        r"\s+(?:Resolucion|Resolución|PROPINA|ICE|Codigo|SUBTOTAL)\b",
        value,
        maxsplit=1,
        flags=re.IGNORECASE,
    )[0]

    return _normalize_spaces(value).strip(" -;,")


def _find_numero_autorizacion(text: str) -> str:
    """
    En los PDFs de ejemplo, el número de autorización es el primer bloque
    largo de dígitos del documento.
    """
    candidates = LONG_DIGIT_BLOCK_REGEX.findall(text)
    if candidates:
        return candidates[0].strip()
    return ""


def _clean_description(text: str) -> str:
    text = _normalize_spaces(text)
    text = re.split(r"\bMedida\s*:", text, maxsplit=1, flags=re.IGNORECASE)[0]
    text = re.split(
        r"\bCentro\s+Log[íi]stico\s*:",
        text,
        maxsplit=1,
        flags=re.IGNORECASE,
    )[0]
    text = _normalize_spaces(text)
    return text.strip(" -;,")


def _extract_line_items_from_text(full_text: str) -> list[LineItem]:
    normalized = _normalize_spaces(full_text)

    start_match = re.search(
        r"Cod\.?\s*Principal\s+Cant\s+Descripci[oó]n",
        normalized,
        re.IGNORECASE,
    )
    if start_match:
        start_index = start_match.end()
        relevant = normalized[start_index:]
    else:
        relevant = normalized

    end_match = re.search(
        r"(?:Informaci[oó]n\s+Adicional|Información\s+Adicional|SUBTOTAL)",
        relevant,
        re.IGNORECASE,
    )
    if end_match:
        relevant = relevant[: end_match.start()]

    items: list[LineItem] = []
    for match in LINE_ITEM_REGEX.finditer(relevant):
        try:
            items.append(
                LineItem(
                    cod_principal=match.group("code").strip(),
                    cant=float(match.group("qty")),
                    descripcion=_clean_description(match.group("desc")),
                    precio_unit=float(match.group("unit")),
                    precio_total=float(match.group("total")),
                )
            )
        except ValueError:
            continue

    return items


def _extract_line_items_from_tables(pdf_path: Path) -> list[LineItem]:
    items: list[LineItem] = []
    code_pattern = re.compile(r"^[A-Z0-9]{7}$", re.IGNORECASE)
    qty_pattern = re.compile(r"^\d+\.\d{4}$")

    with pdfplumber.open(str(pdf_path)) as pdf:
        for page in pdf.pages:
            tables = page.extract_tables()
            for table in tables:
                for row in table:
                    if not row:
                        continue

                    clean = [("" if c is None else str(c).strip()) for c in row]
                    if len(clean) < 5:
                        continue

                    code = clean[0]
                    qty = clean[1] if len(clean) > 1 else ""
                    desc = clean[2] if len(clean) > 2 else ""
                    unit = clean[3] if len(clean) > 3 else ""
                    total = clean[-1] if len(clean) >= 5 else ""

                    if not code_pattern.match(code):
                        continue
                    if not qty_pattern.match(qty):
                        continue

                    try:
                        items.append(
                            LineItem(
                                cod_principal=code,
                                cant=float(qty),
                                descripcion=_clean_description(desc),
                                precio_unit=float(unit),
                                precio_total=float(total),
                            )
                        )
                    except ValueError:
                        continue

    return items


def extract_invoice_data(pdf_path: Path) -> InvoiceData:
    text = _extract_text_pdfplumber(pdf_path)
    if not text.strip():
        text = _extract_text_pymupdf(pdf_path)

    if not text.strip():
        raise PDFExtractionError(f"No se pudo extraer texto del PDF: {pdf_path.name}")

    normalized = _normalize_spaces(text)

    invoice_match = INVOICE_NO_REGEX.search(normalized)
    date_match = ISSUE_DATE_REGEX.search(normalized)

    factura_no = invoice_match.group(1) if invoice_match else ""
    fecha_emision = date_match.group(1) if date_match else ""
    observacion = _find_observacion(normalized)
    lugar_venta = _find_lugar_venta(normalized)
    numero_autorizacion = _find_numero_autorizacion(normalized)

    if not factura_no:
        raise PDFExtractionError(f"No se encontró 'Factura No.' en: {pdf_path.name}")

    if not fecha_emision:
        raise PDFExtractionError(f"No se encontró 'Fecha Emisión' en: {pdf_path.name}")

    if not numero_autorizacion:
        raise PDFExtractionError(
            f"No se encontró 'Número de autorización' en: {pdf_path.name}"
        )

    if not lugar_venta:
        raise PDFExtractionError(f"No se encontró 'Lugar venta' en: {pdf_path.name}")

    line_items = _extract_line_items_from_text(text)
    if not line_items:
        line_items = _extract_line_items_from_tables(pdf_path)

    if not line_items:
        raise PDFExtractionError(
            f"No se pudieron extraer líneas de detalle del PDF: {pdf_path.name}"
        )

    return InvoiceData(
        source_file=pdf_path,
        factura_no=factura_no,
        fecha_emision=fecha_emision,
        observacion=observacion,
        lugar_venta=lugar_venta,
        numero_autorizacion=numero_autorizacion,
        line_items=line_items,
        full_text=text,
    )
