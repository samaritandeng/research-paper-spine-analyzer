#!/usr/bin/env python3
"""Lookup scholarly metadata and candidate full-text URLs for a paper query.

Supports DOI, arXiv ID/URL, title, and citation-like text. Uses public APIs with
no required dependencies. Unpaywall lookup is enabled only when an email is
provided via --email or UNPAYWALL_EMAIL.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any


USER_AGENT = "Codex research-paper-analyzer/1.0 (scholarly metadata lookup)"
DOI_RE = re.compile(r"\b10\.\d{4,9}/[-._;()/:A-Z0-9]+\b", re.IGNORECASE)
ARXIV_RE = re.compile(
    r"(?:arxiv:)?(?P<id>(?:\d{4}\.\d{4,5}|[a-z-]+(?:\.[A-Z]{2})?/\d{7})(?:v\d+)?)",
    re.IGNORECASE,
)


def http_json(url: str, *, timeout: int = 30) -> tuple[dict[str, Any] | None, str | None]:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.load(response), None
    except Exception as exc:
        return None, str(exc)


def http_text(url: str, *, timeout: int = 30) -> tuple[str | None, str | None]:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read().decode("utf-8", errors="replace"), None
    except Exception as exc:
        return None, str(exc)


def clean_doi(value: str) -> str | None:
    match = DOI_RE.search(urllib.parse.unquote(value))
    if not match:
        return None
    return match.group(0).rstrip(".,;)")


def clean_arxiv_id(value: str) -> str | None:
    parsed = urllib.parse.urlparse(value)
    if parsed.netloc.lower() == "arxiv.org":
        parts = parsed.path.strip("/").split("/")
        if len(parts) >= 2 and parts[0] in {"abs", "pdf", "e-print"}:
            return parts[1].removesuffix(".pdf")
    match = ARXIV_RE.search(value)
    if match:
        return match.group("id")
    return None


def strip_arxiv_version(arxiv_id: str) -> str:
    return re.sub(r"v\d+$", "", arxiv_id, flags=re.IGNORECASE)


def normalize_author_list(authors: list[dict[str, Any]] | None) -> list[str]:
    if not authors:
        return []
    names: list[str] = []
    for author in authors:
        if "name" in author:
            names.append(str(author["name"]))
        else:
            given = author.get("given", "")
            family = author.get("family", "")
            name = " ".join(part for part in [given, family] if part).strip()
            if name:
                names.append(name)
    return names


def first_date_year(parts: list[list[int]] | None) -> int | None:
    if not parts:
        return None
    first = parts[0]
    return int(first[0]) if first else None


def add_candidate(candidates: list[dict[str, Any]], candidate: dict[str, Any]) -> None:
    key = (
        (candidate.get("doi") or "").lower(),
        (candidate.get("arxiv_id") or "").lower(),
        (candidate.get("title") or "").lower(),
        candidate.get("url") or "",
    )
    for existing in candidates:
        existing_key = (
            (existing.get("doi") or "").lower(),
            (existing.get("arxiv_id") or "").lower(),
            (existing.get("title") or "").lower(),
            existing.get("url") or "",
        )
        if key == existing_key:
            return
    candidates.append(candidate)


def crossref_lookup_by_doi(doi: str, diagnostics: list[dict[str, Any]]) -> dict[str, Any] | None:
    url = "https://api.crossref.org/works/" + urllib.parse.quote(doi, safe="")
    data, error = http_json(url)
    diagnostics.append({"source": "crossref", "url": url, "ok": error is None, "error": error})
    if not data:
        return None
    item = data.get("message", {})
    title = (item.get("title") or [None])[0]
    return {
        "source": "crossref",
        "title": title,
        "authors": normalize_author_list(item.get("author")),
        "year": first_date_year((item.get("published-print") or item.get("published-online") or item.get("issued") or {}).get("date-parts")),
        "venue": (item.get("container-title") or [None])[0],
        "doi": item.get("DOI") or doi,
        "url": item.get("URL"),
        "abstract": item.get("abstract"),
        "citation_count": item.get("is-referenced-by-count"),
    }


def crossref_search(query: str, diagnostics: list[dict[str, Any]], limit: int) -> list[dict[str, Any]]:
    params = urllib.parse.urlencode({"query.bibliographic": query, "rows": str(limit)})
    url = f"https://api.crossref.org/works?{params}"
    data, error = http_json(url)
    diagnostics.append({"source": "crossref", "url": url, "ok": error is None, "error": error})
    out: list[dict[str, Any]] = []
    for item in (data or {}).get("message", {}).get("items", [])[:limit]:
        out.append(
            {
                "source": "crossref",
                "title": (item.get("title") or [None])[0],
                "authors": normalize_author_list(item.get("author")),
                "year": first_date_year((item.get("published-print") or item.get("published-online") or item.get("issued") or {}).get("date-parts")),
                "venue": (item.get("container-title") or [None])[0],
                "doi": item.get("DOI"),
                "url": item.get("URL"),
                "citation_count": item.get("is-referenced-by-count"),
            }
        )
    return out


def semantic_scholar_lookup(identifier: str, diagnostics: list[dict[str, Any]]) -> dict[str, Any] | None:
    fields = "title,authors,year,venue,abstract,url,externalIds,citationCount,fieldsOfStudy,openAccessPdf"
    url = "https://api.semanticscholar.org/graph/v1/paper/" + urllib.parse.quote(identifier, safe=":") + "?" + urllib.parse.urlencode({"fields": fields})
    data, error = http_json(url)
    diagnostics.append({"source": "semantic_scholar", "url": url, "ok": error is None, "error": error})
    if not data:
        return None
    external = data.get("externalIds") or {}
    return {
        "source": "semantic_scholar",
        "title": data.get("title"),
        "authors": [a.get("name") for a in data.get("authors", []) if a.get("name")],
        "year": data.get("year"),
        "venue": data.get("venue"),
        "doi": external.get("DOI"),
        "arxiv_id": external.get("ArXiv"),
        "url": data.get("url"),
        "pdf_url": (data.get("openAccessPdf") or {}).get("url"),
        "abstract": data.get("abstract"),
        "citation_count": data.get("citationCount"),
        "fields_of_study": data.get("fieldsOfStudy"),
    }


def semantic_scholar_search(query: str, diagnostics: list[dict[str, Any]], limit: int) -> list[dict[str, Any]]:
    fields = "title,authors,year,venue,abstract,url,externalIds,citationCount,fieldsOfStudy,openAccessPdf"
    url = "https://api.semanticscholar.org/graph/v1/paper/search?" + urllib.parse.urlencode({"query": query, "limit": str(limit), "fields": fields})
    data, error = http_json(url)
    diagnostics.append({"source": "semantic_scholar", "url": url, "ok": error is None, "error": error})
    out: list[dict[str, Any]] = []
    for item in (data or {}).get("data", [])[:limit]:
        external = item.get("externalIds") or {}
        out.append(
            {
                "source": "semantic_scholar",
                "title": item.get("title"),
                "authors": [a.get("name") for a in item.get("authors", []) if a.get("name")],
                "year": item.get("year"),
                "venue": item.get("venue"),
                "doi": external.get("DOI"),
                "arxiv_id": external.get("ArXiv"),
                "url": item.get("url"),
                "pdf_url": (item.get("openAccessPdf") or {}).get("url"),
                "abstract": item.get("abstract"),
                "citation_count": item.get("citationCount"),
                "fields_of_study": item.get("fieldsOfStudy"),
            }
        )
    return out


def openalex_lookup(identifier: str, diagnostics: list[dict[str, Any]], email: str | None) -> dict[str, Any] | None:
    params = {}
    if email:
        params["mailto"] = email
    query = ("?" + urllib.parse.urlencode(params)) if params else ""
    url = "https://api.openalex.org/works/" + urllib.parse.quote(identifier, safe=":") + query
    data, error = http_json(url)
    diagnostics.append({"source": "openalex", "url": url, "ok": error is None, "error": error})
    if not data:
        return None
    primary = data.get("primary_location") or {}
    source = primary.get("source") or {}
    oa = data.get("open_access") or {}
    return {
        "source": "openalex",
        "title": data.get("title"),
        "authors": [
            ((a.get("author") or {}).get("display_name"))
            for a in data.get("authorships", [])
            if (a.get("author") or {}).get("display_name")
        ],
        "year": data.get("publication_year"),
        "venue": source.get("display_name"),
        "doi": (data.get("doi") or "").removeprefix("https://doi.org/") or None,
        "url": data.get("id"),
        "pdf_url": primary.get("pdf_url") or oa.get("oa_url"),
        "is_open_access": oa.get("is_oa"),
        "citation_count": data.get("cited_by_count"),
    }


def openalex_search(query: str, diagnostics: list[dict[str, Any]], email: str | None, limit: int) -> list[dict[str, Any]]:
    params = {"search": query, "per-page": str(limit)}
    if email:
        params["mailto"] = email
    url = "https://api.openalex.org/works?" + urllib.parse.urlencode(params)
    data, error = http_json(url)
    diagnostics.append({"source": "openalex", "url": url, "ok": error is None, "error": error})
    out: list[dict[str, Any]] = []
    for item in (data or {}).get("results", [])[:limit]:
        primary = item.get("primary_location") or {}
        source = primary.get("source") or {}
        oa = item.get("open_access") or {}
        out.append(
            {
                "source": "openalex",
                "title": item.get("title"),
                "authors": [
                    ((a.get("author") or {}).get("display_name"))
                    for a in item.get("authorships", [])
                    if (a.get("author") or {}).get("display_name")
                ],
                "year": item.get("publication_year"),
                "venue": source.get("display_name"),
                "doi": (item.get("doi") or "").removeprefix("https://doi.org/") or None,
                "url": item.get("id"),
                "pdf_url": primary.get("pdf_url") or oa.get("oa_url"),
                "is_open_access": oa.get("is_oa"),
                "citation_count": item.get("cited_by_count"),
            }
        )
    return out


def unpaywall_lookup(doi: str, diagnostics: list[dict[str, Any]], email: str | None) -> dict[str, Any] | None:
    if not email:
        diagnostics.append({"source": "unpaywall", "ok": False, "error": "UNPAYWALL_EMAIL not set; skipped"})
        return None
    url = "https://api.unpaywall.org/v2/" + urllib.parse.quote(doi, safe="") + "?" + urllib.parse.urlencode({"email": email})
    data, error = http_json(url)
    diagnostics.append({"source": "unpaywall", "url": url, "ok": error is None, "error": error})
    if not data:
        return None
    best = data.get("best_oa_location") or {}
    return {
        "source": "unpaywall",
        "title": data.get("title"),
        "authors": [],
        "year": data.get("year"),
        "venue": data.get("journal_name"),
        "doi": data.get("doi") or doi,
        "url": data.get("doi_url"),
        "pdf_url": best.get("url_for_pdf") or best.get("url"),
        "is_open_access": data.get("is_oa"),
        "oa_status": data.get("oa_status"),
    }


def arxiv_lookup(arxiv_id: str, diagnostics: list[dict[str, Any]]) -> dict[str, Any] | None:
    bare = strip_arxiv_version(arxiv_id)
    url = "https://export.arxiv.org/api/query?" + urllib.parse.urlencode({"id_list": bare})
    text, error = http_text(url)
    diagnostics.append({"source": "arxiv", "url": url, "ok": error is None, "error": error})
    if not text:
        return None
    root = ET.fromstring(text)
    ns = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
    entry = root.find("atom:entry", ns)
    if entry is None:
        return None
    title = " ".join((entry.findtext("atom:title", default="", namespaces=ns) or "").split())
    summary = " ".join((entry.findtext("atom:summary", default="", namespaces=ns) or "").split())
    published = entry.findtext("atom:published", default="", namespaces=ns)
    authors = [a.findtext("atom:name", default="", namespaces=ns) for a in entry.findall("atom:author", ns)]
    pdf_url = None
    for link in entry.findall("atom:link", ns):
        if link.attrib.get("title") == "pdf" or link.attrib.get("type") == "application/pdf":
            pdf_url = link.attrib.get("href")
    doi = entry.findtext("arxiv:doi", default="", namespaces=ns) or None
    return {
        "source": "arxiv",
        "title": title,
        "authors": [a for a in authors if a],
        "year": int(published[:4]) if published[:4].isdigit() else None,
        "venue": "arXiv",
        "doi": doi,
        "arxiv_id": bare,
        "url": f"https://arxiv.org/abs/{bare}",
        "pdf_url": pdf_url or f"https://arxiv.org/pdf/{bare}.pdf",
        "abstract": summary,
    }


def parse_arxiv_entries(text: str) -> list[dict[str, Any]]:
    root = ET.fromstring(text)
    ns = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
    out: list[dict[str, Any]] = []
    for entry in root.findall("atom:entry", ns):
        title = " ".join((entry.findtext("atom:title", default="", namespaces=ns) or "").split())
        summary = " ".join((entry.findtext("atom:summary", default="", namespaces=ns) or "").split())
        published = entry.findtext("atom:published", default="", namespaces=ns)
        authors = [a.findtext("atom:name", default="", namespaces=ns) for a in entry.findall("atom:author", ns)]
        abs_url = entry.findtext("atom:id", default="", namespaces=ns)
        arxiv_id = abs_url.rstrip("/").split("/")[-1] if abs_url else None
        pdf_url = None
        for link in entry.findall("atom:link", ns):
            if link.attrib.get("title") == "pdf" or link.attrib.get("type") == "application/pdf":
                pdf_url = link.attrib.get("href")
        doi = entry.findtext("arxiv:doi", default="", namespaces=ns) or None
        out.append(
            {
                "source": "arxiv",
                "title": title,
                "authors": [a for a in authors if a],
                "year": int(published[:4]) if published[:4].isdigit() else None,
                "venue": "arXiv",
                "doi": doi,
                "arxiv_id": strip_arxiv_version(arxiv_id) if arxiv_id else None,
                "url": abs_url or (f"https://arxiv.org/abs/{strip_arxiv_version(arxiv_id)}" if arxiv_id else None),
                "pdf_url": pdf_url or (f"https://arxiv.org/pdf/{strip_arxiv_version(arxiv_id)}.pdf" if arxiv_id else None),
                "abstract": summary,
            }
        )
    return out


def arxiv_search(query: str, diagnostics: list[dict[str, Any]], limit: int) -> list[dict[str, Any]]:
    # Search title first, then all fields if title search misses. arXiv asks clients
    # to avoid high request rates; this function is intentionally conservative.
    out: list[dict[str, Any]] = []
    for search_query in (f'ti:"{query}"', f'all:"{query}"'):
        url = "https://export.arxiv.org/api/query?" + urllib.parse.urlencode(
            {"search_query": search_query, "start": "0", "max_results": str(limit)}
        )
        text, error = http_text(url)
        diagnostics.append({"source": "arxiv", "url": url, "ok": error is None, "error": error})
        if text:
            for candidate in parse_arxiv_entries(text):
                add_candidate(out, candidate)
        if out:
            break
        time.sleep(0.5)
    return out


def normalized_title(value: str | None) -> str:
    if not value:
        return ""
    value = re.sub(r"[^a-z0-9]+", " ", value.lower())
    return " ".join(value.split())


def candidate_score(query: str, candidate: dict[str, Any]) -> float:
    query_title = normalized_title(query)
    title = normalized_title(candidate.get("title"))
    score = 0.0
    if query_title and title == query_title:
        score += 80
    elif query_title and (query_title in title or title in query_title):
        score += 35
    if candidate.get("pdf_url"):
        score += 12
    if candidate.get("source") == "arxiv":
        score += 30
    elif candidate.get("source") == "semantic_scholar":
        score += 8
    elif candidate.get("source") == "crossref":
        score += 5
    elif candidate.get("source") == "openalex":
        score += 4
    if candidate.get("doi"):
        score += 3
    citations = candidate.get("citation_count")
    if isinstance(citations, int):
        score += min(citations / 1000, 8)
    return score


def sort_candidates(query: str, candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(candidates, key=lambda candidate: candidate_score(query, candidate), reverse=True)


def preferred_urls(candidates: list[dict[str, Any]]) -> list[str]:
    urls: list[str] = []
    for candidate in candidates:
        for key in ("pdf_url", "url"):
            url = candidate.get(key)
            if url and url not in urls:
                urls.append(url)
    return urls


def lookup(query: str, email: str | None, limit: int) -> dict[str, Any]:
    diagnostics: list[dict[str, Any]] = []
    candidates: list[dict[str, Any]] = []
    doi = clean_doi(query)
    arxiv_id = clean_arxiv_id(query)
    detected = {"doi": doi, "arxiv_id": arxiv_id}

    if arxiv_id:
        arxiv_candidate = arxiv_lookup(arxiv_id, diagnostics)
        if arxiv_candidate:
            add_candidate(candidates, arxiv_candidate)
            doi = doi or arxiv_candidate.get("doi")
            detected["doi"] = doi
        s2 = semantic_scholar_lookup(f"ARXIV:{strip_arxiv_version(arxiv_id)}", diagnostics)
        if s2:
            add_candidate(candidates, s2)

    if doi:
        for candidate in (
            crossref_lookup_by_doi(doi, diagnostics),
            semantic_scholar_lookup(f"DOI:{doi}", diagnostics),
            openalex_lookup(f"doi:{doi}", diagnostics, email),
            unpaywall_lookup(doi, diagnostics, email),
        ):
            if candidate:
                add_candidate(candidates, candidate)

    if not doi and not arxiv_id:
        for candidate in arxiv_search(query, diagnostics, limit):
            add_candidate(candidates, candidate)
        time.sleep(0.5)
        for candidate in crossref_search(query, diagnostics, limit):
            add_candidate(candidates, candidate)
        time.sleep(0.2)
        for candidate in semantic_scholar_search(query, diagnostics, limit):
            add_candidate(candidates, candidate)
        for candidate in openalex_search(query, diagnostics, email, limit):
            add_candidate(candidates, candidate)

    sorted_candidates = sort_candidates(query, candidates)
    return {
        "query": query,
        "detected": detected,
        "candidates": sorted_candidates,
        "preferred_full_text_urls": preferred_urls(sorted_candidates),
        "diagnostics": diagnostics,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Lookup paper metadata and candidate full-text URLs.")
    parser.add_argument("query", help="DOI, arXiv ID/URL, title, or citation-like text")
    parser.add_argument("-o", "--output", help="Write JSON to this path")
    parser.add_argument("--email", default=os.environ.get("UNPAYWALL_EMAIL") or os.environ.get("OPENALEX_EMAIL"), help="Email for Unpaywall/OpenAlex polite API use")
    parser.add_argument("--limit", type=int, default=5, help="Candidate limit for title/citation searches")
    args = parser.parse_args()

    result = lookup(args.query, args.email, args.limit)
    text = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).expanduser().write_text(text + "\n", encoding="utf-8")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
