from __future__ import annotations

from pathlib import Path


def scan_pdf_files(base_dir: Path, recursive: bool = False) -> list[Path]:
    """
    Devuelve todos los PDFs encontrados.
    - Incluye la carpeta principal.
    - Si recursive=True, también incluye subcarpetas.
    - La validación de extensión es case-insensitive.
    """
    if recursive:
        candidates = sorted(base_dir.rglob("*"))
    else:
        candidates = sorted(base_dir.glob("*"))

    pdf_files = [f for f in candidates if f.is_file() and f.suffix.lower() == ".pdf"]

    return pdf_files
