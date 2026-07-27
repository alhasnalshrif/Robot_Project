"""Safe local document extractors for the campus knowledge store."""

from __future__ import annotations

from pathlib import Path


def extract_text(path: str) -> str:
    suffix = Path(path).suffix.lower()
    if suffix in {'.txt', '.md'}:
        return Path(path).read_text(encoding='utf-8', errors='ignore')
    if suffix == '.pdf':
        from pypdf import PdfReader
        return '\n'.join(page.extract_text() or '' for page in PdfReader(path).pages)
    if suffix == '.docx':
        from docx import Document
        return '\n'.join(paragraph.text for paragraph in Document(path).paragraphs)
    raise ValueError('Supported formats: PDF, DOCX, TXT, MD.')
