"""Fixed-size token-based chunker with overlap (ADR-009).

Why fixed size over semantic chunking:
  * Predictable: the number of chunks for a document is deterministic, making
    cost estimates reliable.
  * Debuggable: if retrieval returns the wrong context, the chunk boundaries
    are easy to inspect and reason about.
  * Fast: no extra model call per document.

Overlap rationale (default 120 / 800 = 15%):
  A sentence at a chunk boundary might be cut in half. Overlap ensures that
  sentence appears fully in at least one adjacent chunk so retrieval doesn't
  miss it. More overlap = better recall, higher storage cost. 15% is a common
  sweet spot for business documents (ADR-009).

tiktoken is used instead of whitespace splitting because OpenAI bills in tokens,
not characters. A chunk that is exactly 800 whitespace-words might be 1000+ tokens
on code or hyphenated text, overflowing the embedding context window.
"""

from __future__ import annotations

from dataclasses import dataclass

import tiktoken

from app.config import settings

_enc = tiktoken.get_encoding("cl100k_base")  # same encoding as text-embedding-3-small


@dataclass
class Chunk:
    index: int
    content: str
    token_count: int


def chunk_text(
    text: str,
    chunk_size: int | None = None,
    overlap: int | None = None,
) -> list[Chunk]:
    """Split *text* into token-bounded chunks with overlap.

    Args:
        text: raw document text (already extracted from PDF or pasted).
        chunk_size: max tokens per chunk (defaults to settings value).
        overlap: tokens of overlap between adjacent chunks (defaults to settings value).

    Returns:
        Ordered list of Chunk objects.
    """
    size = chunk_size or settings.chunk_size_tokens
    ovlp = overlap or settings.chunk_overlap_tokens

    tokens = _enc.encode(text)
    chunks: list[Chunk] = []
    start = 0
    idx = 0

    while start < len(tokens):
        end = min(start + size, len(tokens))
        chunk_tokens = tokens[start:end]
        content = _enc.decode(chunk_tokens)
        chunks.append(Chunk(index=idx, content=content, token_count=len(chunk_tokens)))
        idx += 1
        if end == len(tokens):
            break
        start = end - ovlp  # step back by overlap so next chunk shares context

    return chunks
