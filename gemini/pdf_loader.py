"""
PDF persona loader — scans the personas/ folder, extracts text from PDFs,
and returns a combined context string for injection into the system prompt.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Dict, List, Optional


class PDFLoader:
    """
    Loads and caches PDF text from the personas folder.
    Uses PyMuPDF (fitz) for robust text extraction.
    """

    def __init__(self, personas_folder: Path):
        self._folder = Path(personas_folder)
        self._cache: Dict[str, str] = {}  # path → extracted text

    def list_pdfs(self) -> List[Path]:
        """Return sorted list of PDF paths in the personas folder."""
        if not self._folder.exists():
            return []
        return sorted(self._folder.glob("*.pdf"))

    def load_pdf(self, path: Path) -> str:
        """
        Extract and cache text from a PDF file.
        Returns the full text content of the PDF.
        """
        path = Path(path)
        cache_key = str(path)

        # Use file mtime + size as cache invalidation key
        try:
            stat = path.stat()
            cache_key = f"{path}:{stat.st_mtime}:{stat.st_size}"
        except OSError:
            pass

        if cache_key in self._cache:
            return self._cache[cache_key]

        text = self._extract_text(path)
        self._cache[cache_key] = text
        return text

    def load_all(self) -> str:
        """Load and concatenate text from all PDFs in the folder."""
        texts = []
        for pdf_path in self.list_pdfs():
            try:
                text = self.load_pdf(pdf_path)
                if text.strip():
                    texts.append(f"=== {pdf_path.stem} ===\n{text}")
            except Exception as e:
                print(f"[PDFLoader] Error loading {pdf_path.name}: {e}")
        return "\n\n".join(texts)

    def load_selected(self, pdf_path: str) -> str:
        """Load text from a single selected PDF file."""
        if not pdf_path:
            return ""
        try:
            return self.load_pdf(Path(pdf_path))
        except Exception as e:
            print(f"[PDFLoader] Error loading selected PDF '{pdf_path}': {e}")
            return ""

    def _extract_text(self, path: Path) -> str:
        """Extract text from a PDF using PyMuPDF."""
        try:
            import fitz  # PyMuPDF
        except ImportError:
            raise RuntimeError(
                "PyMuPDF is not installed. Run: pip install PyMuPDF"
            )

        text_parts: list[str] = []
        try:
            doc = fitz.open(str(path))
            for page_num, page in enumerate(doc):
                text = page.get_text("text")
                if text.strip():
                    text_parts.append(text)
            doc.close()
        except Exception as e:
            raise RuntimeError(f"Failed to parse PDF '{path.name}': {e}") from e

        return "\n\n".join(text_parts)

    def refresh_cache(self) -> None:
        """Clear the cache to force re-reading all PDFs."""
        self._cache.clear()
