"""
RecoverIQ PDF Text Search (powers the viewer's search bar / Ctrl+F)
The viewer shows server-rendered page images, so the browser's own find cannot see the text.
This searches the PDF text layer with PyMuPDF and returns hit boxes as page percentages,
matching the highlight-overlay format the UI already uses for evidence.

Matching works on word boxes (page.get_text("words")), so a phrase that is split by justified
spacing or wraps onto the next line still counts as ONE hit:
  - single-word query: case-insensitive substring of a word (like a browser's find)
  - multi-word query: first word must end with the first term, middle words equal,
    last word must start with the last term (surrounding punctuation ignored)
"""

import string
from typing import Any, Dict, List, Tuple

MIN_QUERY_CHARS = 2
MAX_QUERY_CHARS = 200
DEFAULT_MAX_HITS = 500

_PUNCT = string.punctuation + "“”‘’–—…"

# Word boxes of the most recently searched document (re-used while the user steps through searches)
_WORDS_CACHE: Dict[str, Any] = {"doc": None, "pages": None}


def _norm(token: str) -> str:
    return token.lower().strip(_PUNCT)


def _page_words(doc) -> List[List[Tuple]]:
    if _WORDS_CACHE["doc"] is not doc:
        # Native text order (same as page.get_text()), so phrases match exactly what the extractor reads
        _WORDS_CACHE["pages"] = [doc[i].get_text("words") for i in range(len(doc))]
        _WORDS_CACHE["doc"] = doc
    return _WORDS_CACHE["pages"]


def _pct_rect(x0: float, y0: float, x1: float, y1: float, page_rect) -> Dict[str, float]:
    return {
        "left": round((x0 / page_rect.width) * 100, 2),
        "top": round((y0 / page_rect.height) * 100, 2),
        "width": round(((x1 - x0) / page_rect.width) * 100, 2),
        "height": round(((y1 - y0) / page_rect.height) * 100, 2),
    }


def _merge_line_boxes(words: List[Tuple]) -> List[Tuple[float, float, float, float]]:
    """Joins the boxes of consecutive words on the same text line into one box per line."""
    boxes: List[List[float]] = []
    last_line = None
    for w in words:
        x0, y0, x1, y1, _txt, block, line = w[:7]
        if boxes and (block, line) == last_line:
            b = boxes[-1]
            b[0], b[1], b[2], b[3] = min(b[0], x0), min(b[1], y0), max(b[2], x1), max(b[3], y1)
        else:
            boxes.append([x0, y0, x1, y1])
        last_line = (block, line)
    return [tuple(b) for b in boxes]


def _matches_at(words: List[Tuple], i: int, terms: List[str]) -> bool:
    n = len(terms)
    if i + n > len(words):
        return False
    if n == 1:
        return terms[0] in words[i][4].lower()
    toks = [_norm(words[i + k][4]) for k in range(n)]
    if not toks[0].endswith(terms[0]) or not toks[-1].startswith(terms[-1]):
        return False
    return all(toks[k] == terms[k] for k in range(1, n - 1))


def search_pdf(doc, query: str, max_hits: int = DEFAULT_MAX_HITS) -> Dict[str, Any]:
    """
    Case-insensitive search across every page of an open PyMuPDF document.
    Returns hits ordered by page, then the PDF's text order; each hit has one box per text line it covers.
    """
    q = " ".join(str(query or "").split())[:MAX_QUERY_CHARS]
    result: Dict[str, Any] = {"query": q, "total": 0, "hits": [], "pages_with_hits": [], "truncated": False}
    if doc is None or len(q) < MIN_QUERY_CHARS:
        return result

    raw_terms = q.split(" ")
    terms = [raw_terms[0].lower()] if len(raw_terms) == 1 else [_norm(t) for t in raw_terms]
    if not all(terms[1:-1]) and len(terms) > 2:
        terms = [t for t in terms if t]  # drop pure-punctuation middle tokens
    if not terms or not terms[0]:
        return result

    hits: List[Dict[str, Any]] = []
    for p_idx, words in enumerate(_page_words(doc)):
        page_rect = doc[p_idx].rect
        i = 0
        while i < len(words):
            if _matches_at(words, i, terms):
                boxes = _merge_line_boxes(words[i:i + len(terms)])
                hits.append({"page": p_idx + 1, "rects": [_pct_rect(*b, page_rect) for b in boxes]})
                if len(hits) >= max_hits:
                    result["truncated"] = True
                    break
                i += len(terms)
            else:
                i += 1
        if result["truncated"]:
            break

    result["hits"] = hits
    result["total"] = len(hits)
    result["pages_with_hits"] = sorted({h["page"] for h in hits})
    return result
