"""
Keyword RAG Engine & Structured Document Chunking for Project Aethel.
Extracts semantically relevant paragraph hits from active office document buffers,
preserving heading hierarchies, table boundaries, and footnote references,
preventing context window saturation on local LLMs.
Pure Python Standard Library (Zero 3rd-party dependencies).
"""

import re
from typing import List, Dict, Any, Optional, Tuple, Set
from dataclasses import dataclass, field

from config import DEFAULT_RAG_TOP_K, DEFAULT_RAG_MIN_PARAGRAPH_LEN

STOP_WORDS: Set[str] = {
    "a", "an", "the", "and", "or", "but", "if", "then", "of", "to", "in", "on", "at",
    "by", "for", "with", "about", "against", "between", "into", "through", "during",
    "before", "after", "above", "below", "from", "up", "down", "is", "are", "was",
    "were", "be", "been", "being", "have", "has", "had", "do", "does", "did", "this",
    "that", "these", "those", "it", "its", "as", "such", "can", "will", "would", "should"
}


@dataclass
class DocumentChunk:
    chunk_id: int
    text: str
    score: float = 0.0
    matched_terms: List[str] = field(default_factory=list)
    heading_context: Optional[str] = None

    def model_dump(self) -> Dict[str, Any]:
        return {
            "chunk_id": self.chunk_id,
            "text": self.text,
            "score": self.score,
            "matched_terms": list(self.matched_terms),
            "heading_context": self.heading_context,
        }

    def dict(self) -> Dict[str, Any]:
        return self.model_dump()

    @classmethod
    def model_validate(cls, data: Dict[str, Any]) -> "DocumentChunk":
        return cls(
            chunk_id=int(data.get("chunk_id", 0)),
            text=str(data.get("text", "")),
            score=float(data.get("score", 0.0)),
            matched_terms=list(data.get("matched_terms", [])),
            heading_context=data.get("heading_context"),
        )


class KeywordRAGEngine:
    """
    Fast, lightweight, dependency-free keyword matching RAG engine
    tailored for local office document processing with structure-aware chunking.
    """

    def __init__(self, min_length: int = DEFAULT_RAG_MIN_PARAGRAPH_LEN):
        self.min_length = min_length

    def chunk_document(self, text: str, max_chunk_words: int = 250) -> List[DocumentChunk]:
        """
        Segments raw document text into meaningful structure-aware blocks:
        - Preserves heading hierarchies (prepending active heading context).
        - Keeps markdown table boundaries intact without splitting rows across chunks.
        - Preserves footnote references.
        """
        if not text or not text.strip():
            return []

        # Split on double newlines or table boundary demarcations
        raw_sections = re.split(r"\n\s*\n|\r\n\s*\r\n", text)
        chunks: List[DocumentChunk] = []
        chunk_idx = 0
        current_heading = ""

        # Buffer for accumulating contiguous table rows
        table_buffer: List[str] = []

        def flush_table():
            nonlocal chunk_idx, table_buffer
            if table_buffer:
                tbl_text = "\n".join(table_buffer).strip()
                if len(tbl_text) >= self.min_length:
                    full_chunk = f"{current_heading}\n{tbl_text}".strip() if current_heading else tbl_text
                    chunks.append(DocumentChunk(chunk_id=chunk_idx, text=full_chunk, heading_context=current_heading or None))
                    chunk_idx += 1
                table_buffer = []

        for raw_p in raw_sections:
            cleaned = raw_p.strip()
            if not cleaned:
                continue

            # Check if this block is a heading line
            if re.match(r"^#{1,6}\s+", cleaned) or (len(cleaned) < 80 and cleaned.isupper()):
                flush_table()
                current_heading = cleaned
                # Also include heading as an anchor chunk if non-trivial
                continue

            # Check if this block is entirely a Markdown table (starts and contains '|')
            lines = cleaned.splitlines()
            if all(line.strip().startswith("|") and line.strip().endswith("|") for line in lines if line.strip()):
                table_buffer.extend(lines)
                continue
            else:
                flush_table()

            if len(cleaned) < self.min_length:
                continue

            words = cleaned.split()
            # If paragraph is within reasonable size, keep as single chunk
            if len(words) <= max_chunk_words:
                chunk_body = f"{current_heading}\n{cleaned}".strip() if current_heading else cleaned
                chunks.append(DocumentChunk(chunk_id=chunk_idx, text=chunk_body, heading_context=current_heading or None))
                chunk_idx += 1
            else:
                # Subdivide oversized paragraph with word overlap
                for i in range(0, len(words), max_chunk_words - 40):
                    sub_slice = " ".join(words[i:i + max_chunk_words])
                    chunk_body = f"{current_heading}\n{sub_slice}".strip() if current_heading else sub_slice
                    chunks.append(DocumentChunk(chunk_id=chunk_idx, text=chunk_body, heading_context=current_heading or None))
                    chunk_idx += 1

        flush_table()
        return chunks

    def search(
        self,
        full_text: str,
        user_query: str,
        top_k: int = DEFAULT_RAG_TOP_K
    ) -> List[DocumentChunk]:
        """
        Scores document chunks against query terms using term-frequency and density weighting.
        """
        if not full_text or len(full_text.strip()) < 50:
            return []

        chunks = self.chunk_document(full_text)
        if not chunks:
            return []

        # Clean query terms
        query_words = re.findall(r"\b[a-zA-Z0-9_\-]{3,}\b", user_query.lower())
        filtered_terms = [t for t in query_words if t not in STOP_WORDS]
        if not filtered_terms:
            filtered_terms = query_words

        scored_chunks: List[DocumentChunk] = []

        for chunk in chunks:
            chunk_lower = chunk.text.lower()
            chunk_tokens = re.findall(r"\b[a-zA-Z0-9_\-]+\b", chunk_lower)
            chunk_token_set = set(chunk_tokens)

            matched = []
            score = 0.0

            for term in set(filtered_terms):
                if term in chunk_lower:
                    matched.append(term)
                    # Frequency count
                    freq = chunk_tokens.count(term)
                    # Boost for exact word boundaries
                    boost = 1.5 if term in chunk_token_set else 1.0
                    score += freq * boost

            if score > 0:
                # Add term diversity bonus
                diversity_bonus = len(matched) * 2.0
                chunk.score = score + diversity_bonus
                chunk.matched_terms = matched
                scored_chunks.append(chunk)

        # Sort descending by score
        scored_chunks.sort(key=lambda c: c.score, reverse=True)
        return scored_chunks[:top_k]

    def build_rag_context(
        self,
        full_text: str,
        user_query: str,
        top_k: int = DEFAULT_RAG_TOP_K
    ) -> Tuple[str, List[DocumentChunk]]:
        """
        Executes search and formats matched chunks into a clean prompt-ready context block.
        """
        matched = self.search(full_text, user_query, top_k=top_k)
        if not matched:
            return "", []

        blocks = []
        for i, chunk in enumerate(matched, start=1):
            h_info = f" | Section: {chunk.heading_context}" if chunk.heading_context else ""
            blocks.append(f"[Document Block #{i}{h_info} | Relevance: {chunk.score:.1f}]\n{chunk.text}")

        context_str = (
            "\n--- RELEVANT CONTEXT BLOCKS FOUND IN DOCUMENT (RAG) ---\n"
            + "\n\n".join(blocks)
            + "\n-------------------------------------------------------\n"
        )
        return context_str, matched


# Global RAG engine instance
rag_engine = KeywordRAGEngine()
