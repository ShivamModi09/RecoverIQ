"""
RecoverIQ Fixed Context Window
Captures a fixed window of document text around every piece of evidence (default 300 chars before,
800 after), continuing across page breaks, so downstream agents see qualifying notes that sit
next to an extracted value (e.g. "the USD 50,000 deductible is subject to ...").

Offsets are expressed against the engine's normalised page texts (`pages_norm`), which is the same
text the grounding and regex steps match against.
"""

from bisect import bisect_right
from typing import Any, Dict, List

DEFAULT_BEFORE_CHARS = 300
DEFAULT_AFTER_CHARS = 800
PAGE_SEPARATOR = " "


class DocumentText:
    """All pages joined into one string, with each page's start offset (enables cross-page windows)."""

    def __init__(self, pages: List[str]):
        self.pages = pages
        self.offsets: List[int] = []
        pos = 0
        for i, txt in enumerate(pages):
            self.offsets.append(pos)
            pos += len(txt) + (len(PAGE_SEPARATOR) if i < len(pages) - 1 else 0)
        self.text = PAGE_SEPARATOR.join(pages)

    def page_of(self, global_pos: int) -> int:
        """1-based page number containing a global character offset."""
        return max(1, bisect_right(self.offsets, global_pos))

    def window(
        self,
        page_idx: int,
        start: int,
        end: int,
        before_chars: int = DEFAULT_BEFORE_CHARS,
        after_chars: int = DEFAULT_AFTER_CHARS,
    ) -> Dict[str, Any]:
        """
        Returns the text before/after the match [start, end) on page `page_idx` (0-based),
        snapped to whole words and spanning neighbouring pages where needed.
        """
        if not self.pages or not (0 <= page_idx < len(self.pages)):
            return {"before": "", "match": "", "after": "", "pages": [], "start_page": None, "end_page": None}

        page_len = len(self.pages[page_idx])
        start = max(0, min(start, page_len))
        end = max(start, min(end, page_len))
        g_start = self.offsets[page_idx] + start
        g_end = self.offsets[page_idx] + end
        text = self.text

        w_start = max(0, g_start - max(0, before_chars))
        if w_start > 0 and not text[w_start - 1].isspace():
            nxt = text.find(" ", w_start, g_start)
            w_start = nxt + 1 if nxt != -1 else g_start

        w_end = min(len(text), g_end + max(0, after_chars))
        if w_end < len(text) and not text[w_end].isspace():
            prev = text.rfind(" ", g_end, w_end)
            w_end = prev if prev != -1 else g_end

        start_page = self.page_of(w_start)
        end_page = self.page_of(max(w_start, w_end - 1))
        return {
            "before": text[w_start:g_start].strip(),
            "match": text[g_start:g_end],
            "after": text[g_end:w_end].strip(),
            "pages": list(range(start_page, end_page + 1)),
            "start_page": start_page,
            "end_page": end_page,
        }
