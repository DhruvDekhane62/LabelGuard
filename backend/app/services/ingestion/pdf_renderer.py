"""PDF & image rendering helper at 300 DPI using PyMuPDF (fitz)."""

from __future__ import annotations

import os
from pathlib import Path

import pymupdf


def render_label_to_image(file_path: str, output_dir: str, dpi: int = 300) -> str:
    """Render a PDF (first page at 300 DPI) to PNG, or return existing image path."""
    src = Path(file_path)
    ext = src.suffix.lower()
    if ext in {".png", ".jpg", ".jpeg"}:
        return str(src)

    if ext == ".pdf":
        os.makedirs(output_dir, exist_ok=True)
        out_path = Path(output_dir) / f"{src.stem}_page1.png"
        doc = pymupdf.open(str(src))
        try:
            if len(doc) == 0:
                raise ValueError("PDF contains no pages")
            page = doc[0]
            zoom = dpi / 72.0
            mat = pymupdf.Matrix(zoom, zoom)
            pix = page.get_pixmap(matrix=mat, alpha=False)
            pix.save(str(out_path))
        finally:
            doc.close()
        return str(out_path)

    raise ValueError(f"Unsupported label file extension: {ext}")
