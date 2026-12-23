"""
Document Processing module for the GenAI Document Summarization Pipeline.

Reads a plain text document from disk, estimates its token count, and splits
it into chunks if it exceeds a configurable token threshold (default 5000,
per assignment spec). Returns structured metadata alongside the chunks.

Token estimation note: this uses a simple heuristic (characters / 4) as an
approximation of token count. This is NOT an exact tokenizer count - a real
implementation would use the model provider's actual tokenizer (e.g.
Anthropic's token counting API) for precision. The heuristic is used here
to keep the module dependency-free, per the assignment's scope.
"""

import os
from dataclasses import dataclass, field
from typing import List


CHARS_PER_TOKEN_ESTIMATE = 4  # rough heuristic: ~4 chars per token in English text
DEFAULT_TOKEN_LIMIT = 5000


@dataclass
class ProcessedDocument:
    """Structured output for a processed document."""
    chunks: List[str]
    chunk_count: int
    character_count: int
    estimated_tokens: int
    was_chunked: bool
    source_path: str


def estimate_tokens(text: str) -> int:
    """
    Estimate token count from character count.
    Approximation only - not a true tokenizer. See module docstring.
    """
    return max(1, len(text) // CHARS_PER_TOKEN_ESTIMATE) if text else 0


def chunk_text(text: str, token_limit: int = DEFAULT_TOKEN_LIMIT) -> List[str]:
    """
    Split text into chunks that each stay under the token limit.
    Splits on paragraph boundaries first (double newline), falling back to
    single newlines, to avoid cutting sentences/words mid-way where possible.
    """
    char_limit = token_limit * CHARS_PER_TOKEN_ESTIMATE

    if len(text) <= char_limit:
        return [text]

    # Prefer splitting on paragraph breaks to keep chunks semantically coherent
    paragraphs = text.split("\n\n")
    chunks = []
    current_chunk = ""

    for paragraph in paragraphs:
        # +2 accounts for the "\n\n" separator we'd add back
        candidate_len = len(current_chunk) + len(paragraph) + 2

        if candidate_len <= char_limit:
            current_chunk = f"{current_chunk}\n\n{paragraph}" if current_chunk else paragraph
        else:
            if current_chunk:
                chunks.append(current_chunk)
            # If a single paragraph itself exceeds the limit, hard-split it
            if len(paragraph) > char_limit:
                for i in range(0, len(paragraph), char_limit):
                    chunks.append(paragraph[i:i + char_limit])
                current_chunk = ""
            else:
                current_chunk = paragraph

    if current_chunk:
        chunks.append(current_chunk)

    return chunks


def process_document(file_path: str, token_limit: int = DEFAULT_TOKEN_LIMIT) -> ProcessedDocument:
    """
    Read a plain text document from file_path and return structured,
    chunked output with metadata.

    Raises:
        FileNotFoundError: if file_path does not exist.
        ValueError: if the file is empty.
    """
    if not os.path.isfile(file_path):
        raise FileNotFoundError(f"No such file: '{file_path}'")

    with open(file_path, "r", encoding="utf-8") as f:
        text = f.read()

    if not text.strip():
        raise ValueError(f"Document at '{file_path}' is empty.")

    character_count = len(text)
    estimated_token_count = estimate_tokens(text)
    chunks = chunk_text(text, token_limit=token_limit)

    return ProcessedDocument(
        chunks=chunks,
        chunk_count=len(chunks),
        character_count=character_count,
        estimated_tokens=estimated_token_count,
        was_chunked=len(chunks) > 1,
        source_path=file_path,
    )


if __name__ == "__main__":
    # Example run against sample_document.txt in the same folder.
    sample_path = os.path.join(os.path.dirname(__file__), "sample_document.txt")

    try:
        result = process_document(sample_path)
        print(f"Source file: {result.source_path}")
        print(f"Character count: {result.character_count}")
        print(f"Estimated tokens: {result.estimated_tokens}")
        print(f"Chunk count: {result.chunk_count}")
        print(f"Was chunked: {result.was_chunked}")
        print("-" * 40)
        for i, chunk in enumerate(result.chunks, start=1):
            preview = chunk[:100].replace("\n", " ")
            print(f"Chunk {i} ({len(chunk)} chars): {preview}...")
    except FileNotFoundError as e:
        print(f"Error: {e}")
    except ValueError as e:
        print(f"Error: {e}")