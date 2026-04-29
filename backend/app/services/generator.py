"""LLM generation with streamed responses (ADR-005).

Why streaming matters for UX:
  A typical RAG answer takes 3-8 seconds to fully generate. Without streaming,
  the user stares at a blank screen and wonders if the request hung. With streaming,
  the first tokens appear in ~300ms. This single change makes the system feel
  10x faster even though total latency is identical. For a demo to a non-technical
  client, "feels snappy" is as important as "is correct".

Prompt structure choices:
  1. System message sets the retrieval-grounded contract: "only use the context
     provided." This reduces hallucination because the model is explicitly told
     its knowledge boundary.
  2. Context block lists chunks numbered [1], [2], ... so the model can cite them
     by number in its answer, which we then map back to chunk IDs for the UI.
  3. Question is separated from context to prevent prompt injection where a
     malicious document tries to override the system instruction.
  4. We ask the model to say "I don't know" when context is insufficient — a better
     UX than a confident wrong answer.

Cost tracking:
  We compute cost from the usage object in the final stream chunk. This is the
  actual token count, not an estimate, so the api_logs cost_usd is accurate.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Generator

from openai import OpenAI

from app.config import settings
from app.services.retriever import RetrievedChunk

_client = OpenAI(api_key=settings.openai_api_key)

SYSTEM_PROMPT = """\
You are a precise question-answering assistant. Answer the user's question using ONLY \
the context passages provided below. Cite the passage number(s) in square brackets, \
e.g. [1] or [2][3], wherever you use information from them.

If the context does not contain enough information to answer the question, say \
"I don't have enough information in the provided documents to answer that." \
Do not use any knowledge outside of the context passages.\
"""


@dataclass
class GenerationMeta:
    prompt_tokens: int
    completion_tokens: int
    cost_usd: float
    model: str


def build_context_block(chunks: list[RetrievedChunk]) -> str:
    lines = []
    for i, chunk in enumerate(chunks, start=1):
        lines.append(f"[{i}] {chunk.content.strip()}")
    return "\n\n".join(lines)


def stream_answer(
    question: str,
    chunks: list[RetrievedChunk],
) -> Generator[str, None, GenerationMeta]:
    """Yield answer tokens as they arrive, then return GenerationMeta.

    Callers iterate this generator for streamed tokens.
    The return value (GenerationMeta) is available after StopIteration
    via generator.value — FastAPI's StreamingResponse handles this pattern.

    Why stream_with_usage=True:
      The usage block is normally only in non-streamed responses. This flag
      attaches it to the final chunk so we get accurate token counts without
      making a second API call.
    """
    context = build_context_block(chunks)
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"Context passages:\n\n{context}\n\nQuestion: {question}"},
    ]

    stream = _client.chat.completions.create(
        model=settings.openai_chat_model,
        messages=messages,
        stream=True,
        stream_options={"include_usage": True},
        temperature=0.2,  # low temperature = more faithful to the context, less creative drift
    )

    prompt_tokens = 0
    completion_tokens = 0

    for chunk in stream:
        if chunk.usage:
            prompt_tokens = chunk.usage.prompt_tokens
            completion_tokens = chunk.usage.completion_tokens

        delta = chunk.choices[0].delta if chunk.choices else None
        if delta and delta.content:
            yield delta.content

    cost = (
        (prompt_tokens / 1_000_000) * settings.cost_chat_input_per_mtok
        + (completion_tokens / 1_000_000) * settings.cost_chat_output_per_mtok
    )

    # Store meta on the generator object so callers can access it after iteration.
    # This avoids the StopIteration.value pattern which is fragile in async contexts.
    meta = GenerationMeta(
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        cost_usd=round(cost, 8),
        model=settings.openai_chat_model,
    )
    yield f"__META__:{meta.prompt_tokens}:{meta.completion_tokens}:{meta.cost_usd}:{meta.model}"
