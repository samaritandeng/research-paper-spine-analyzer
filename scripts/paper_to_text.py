#!/usr/bin/env python3
"""Extract readable text from a paper source.

Supports local PDF/DOC/DOCX/TXT/MD/HTML files, direct PDF URLs, arXiv URLs, and
HTML pages. Uses optional PDF libraries when installed and falls back to
`pdftotext` if present.
"""

from __future__ import annotations

import argparse
import html
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path


USER_AGENT = "Mozilla/5.0 (compatible; Codex research-paper-analyzer)"
VENDOR_DIR = Path(__file__).resolve().parent / "vendor"
if VENDOR_DIR.exists():
    sys.path.insert(0, str(VENDOR_DIR))


def normalize_source(source: str) -> str:
    parsed = urllib.parse.urlparse(source)
    if parsed.netloc == "arxiv.org" and parsed.path.startswith("/abs/"):
        arxiv_id = parsed.path.removeprefix("/abs/")
        return urllib.parse.urlunparse(parsed._replace(path=f"/pdf/{arxiv_id}", query=""))
    return source


def is_url(source: str) -> bool:
    return urllib.parse.urlparse(source).scheme in {"http", "https"}


def download(source: str) -> tuple[Path, str | None]:
    request = urllib.request.Request(normalize_source(source), headers={"User-Agent": USER_AGENT})
    response = urllib.request.urlopen(request, timeout=45)
    content_type = response.headers.get("Content-Type")
    suffix = ".pdf" if "pdf" in (content_type or "").lower() else Path(urllib.parse.urlparse(source).path).suffix
    if not suffix:
        suffix = ".html"
    fd, tmp_name = tempfile.mkstemp(suffix=suffix)
    with os.fdopen(fd, "wb") as handle:
        handle.write(response.read())
    return Path(tmp_name), content_type


def looks_like_pdf(path: Path) -> bool:
    with path.open("rb") as handle:
        return handle.read(5) == b"%PDF-"


def looks_like_docx(path: Path) -> bool:
    with path.open("rb") as handle:
        return handle.read(4) == b"PK\x03\x04"


def is_word_source(path: Path, content_type: str | None) -> bool:
    suffix = path.suffix.lower()
    if suffix in {".doc", ".docx"}:
        return True
    lowered = (content_type or "").lower()
    return "msword" in lowered or "wordprocessingml" in lowered


def extract_pdf_with_pymupdf(path: Path, max_pages: int | None) -> str | None:
    try:
        import fitz  # type: ignore
    except Exception:
        return None

    chunks: list[str] = []
    with fitz.open(path) as doc:
        limit = min(len(doc), max_pages) if max_pages else len(doc)
        for page_number in range(limit):
            text = doc[page_number].get_text("text")
            chunks.append(f"\n\n[Page {page_number + 1}]\n{text}")
    return "\n".join(chunks).strip()


def extract_pdf_with_pdfplumber(path: Path, max_pages: int | None) -> str | None:
    try:
        import pdfplumber  # type: ignore
    except Exception:
        return None

    chunks: list[str] = []
    with pdfplumber.open(path) as pdf:
        pages = pdf.pages[:max_pages] if max_pages else pdf.pages
        for index, page in enumerate(pages, start=1):
            chunks.append(f"\n\n[Page {index}]\n{page.extract_text() or ''}")
    return "\n".join(chunks).strip()


def extract_pdf_with_pypdf(path: Path, max_pages: int | None) -> str | None:
    try:
        from pypdf import PdfReader  # type: ignore
    except Exception:
        try:
            from PyPDF2 import PdfReader  # type: ignore
        except Exception:
            return None

    reader = PdfReader(str(path))
    pages = reader.pages[:max_pages] if max_pages else reader.pages
    chunks = []
    for index, page in enumerate(pages, start=1):
        chunks.append(f"\n\n[Page {index}]\n{page.extract_text() or ''}")
    return "\n".join(chunks).strip()


def extract_pdf_with_pdftotext(path: Path, max_pages: int | None) -> str | None:
    if not shutil.which("pdftotext"):
        return None
    cmd = ["pdftotext", "-layout"]
    if max_pages:
        cmd.extend(["-f", "1", "-l", str(max_pages)])
    cmd.extend([str(path), "-"])
    result = subprocess.run(cmd, check=False, capture_output=True, text=True)
    if result.returncode != 0:
        return None
    return result.stdout.strip()


def extract_pdf(path: Path, max_pages: int | None) -> str:
    for extractor in (
        extract_pdf_with_pymupdf,
        extract_pdf_with_pdfplumber,
        extract_pdf_with_pypdf,
        extract_pdf_with_pdftotext,
    ):
        text = extractor(path, max_pages)
        if text:
            return clean_text(text)
    raise RuntimeError("Could not extract PDF text. Install pymupdf, pdfplumber, pypdf, or pdftotext.")


def extract_word_with_textutil(path: Path) -> str | None:
    if not shutil.which("textutil"):
        return None
    result = subprocess.run(
        ["textutil", "-convert", "txt", "-stdout", str(path)],
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        return None
    return result.stdout.strip()


def extract_docx_with_zip(path: Path) -> str | None:
    if path.suffix.lower() != ".docx" and not looks_like_docx(path):
        return None
    try:
        with zipfile.ZipFile(path) as archive:
            names = [
                "word/document.xml",
                "word/footnotes.xml",
                "word/endnotes.xml",
                "word/comments.xml",
            ]
            xml_parts = [archive.read(name).decode("utf-8", errors="replace") for name in names if name in archive.namelist()]
    except Exception:
        return None

    chunks: list[str] = []
    for raw in xml_parts:
        raw = re.sub(r"<w:(?:tab)[^>]*/>", "\t", raw)
        raw = re.sub(r"<w:(?:br|cr)[^>]*/>", "\n", raw)
        raw = re.sub(r"</w:p>", "\n", raw)
        raw = re.sub(r"</w:tr>", "\n", raw)
        raw = re.sub(r"<[^>]+>", "", raw)
        chunks.append(html.unescape(raw))
    text = "\n".join(chunks).strip()
    return text or None


def extract_word(path: Path) -> str:
    for extractor in (extract_word_with_textutil, extract_docx_with_zip):
        text = extractor(path)
        if text:
            return clean_text(text)
    raise RuntimeError("Could not extract Word text. On macOS, make sure textutil can read this .doc/.docx file.")


def strip_html(raw: str) -> str:
    raw = re.sub(r"(?is)<(script|style|noscript).*?>.*?</\1>", " ", raw)
    raw = re.sub(r"(?is)<br\s*/?>", "\n", raw)
    raw = re.sub(r"(?is)</(p|div|section|article|h[1-6]|li|tr)>", "\n", raw)
    raw = re.sub(r"(?is)<.*?>", " ", raw)
    return html.unescape(raw)


def clean_text(text: str) -> str:
    text = strip_word_field_codes(text)
    text = text.replace("\x00", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{4,}", "\n\n\n", text)
    return text.strip()


def strip_word_field_codes(text: str) -> str:
    text = re.sub(r"(?is)ADDIN\s+EN\.CITE\s+<EndNote>.*?</EndNote>", " ", text)
    text = re.sub(r"(?is)<EndNote>.*?</EndNote>", " ", text)
    text = re.sub(r"(?i)ADDIN\s+EN\.CITE(?:\.DATA)?", " ", text)
    text = re.sub(r"(?i)EMBED\s+Equation\.[A-Za-z0-9_.-]+", " equation ", text)
    text = re.sub(r"(?i)MERGEFORMAT", " ", text)
    text = re.sub(r"(?is)<(Cite|record|foreign-keys|contributors|titles|periodical|dates|urls)[^>]*>.*?</\1>", " ", text)
    text = re.sub(r"(?is)</?(rec-number|key|ref-type|author|title|secondary-title|full-title|pages|volume|number|section|year|isbn|electronic-resource-num)[^>]*>", " ", text)
    return html.unescape(text)


def read_text(path: Path) -> str:
    for encoding in ("utf-8", "utf-16", "latin-1"):
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    return path.read_text(errors="replace")


def extract_source(source: str, max_pages: int | None) -> str:
    temp_path: Path | None = None
    try:
        if is_url(source):
            path, content_type = download(source)
            temp_path = path
        else:
            path = Path(source).expanduser()
            content_type = None
            if not path.exists():
                raise FileNotFoundError(path)

        if looks_like_pdf(path) or path.suffix.lower() == ".pdf" or "pdf" in (content_type or "").lower():
            return extract_pdf(path, max_pages)

        if is_word_source(path, content_type):
            return extract_word(path)

        raw = read_text(path)
        if path.suffix.lower() in {".html", ".htm"} or "<html" in raw[:1000].lower():
            return clean_text(strip_html(raw))
        return clean_text(raw)
    finally:
        if temp_path:
            temp_path.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract text from a paper source.")
    parser.add_argument("source", help="Local path, PDF/DOC/DOCX URL, arXiv URL, or HTML URL")
    parser.add_argument("-o", "--output", help="Write text to this file instead of stdout")
    parser.add_argument("--max-pages", type=int, help="Limit PDF extraction to the first N pages")
    args = parser.parse_args()

    try:
        text = extract_source(args.source, args.max_pages)
    except Exception as exc:
        print(f"paper_to_text.py: {exc}", file=sys.stderr)
        return 1

    if args.output:
        Path(args.output).expanduser().write_text(text + "\n", encoding="utf-8")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
