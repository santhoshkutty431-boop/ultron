"""
ULTRON Stage 8: Document Ingestion Pipeline (RAG)
Extracts, sanitizes, chunks, embeds, and indexes documents across PDF, DOCX, TXT, MD, CSV, JSON, and code formats.
Shields against prompt injection in untrusted external documents and guarantees exact source citations.
"""

import os
import uuid
import re
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy.orm import Session

from backend.app.modules.memory.db_models import UltronDocumentChunkRecord, utc_now
from backend.app.modules.memory.embeddings.base import BaseEmbeddingProvider
from backend.app.modules.memory.embeddings.hash_provider import DeterministicHashEmbeddingProvider
from backend.app.modules.memory.embeddings.vector_index import VectorIndex, global_vector_index


class IngestedDocument:
    def __init__(
        self,
        document_id: str,
        name: str,
        path: str,
        file_type: str,
        raw_text: str,
        pages_text: Optional[List[Tuple[int, str]]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ):
        self.document_id = document_id
        self.name = name
        self.path = path
        self.file_type = file_type
        self.raw_text = raw_text
        self.pages_text = pages_text or [(1, raw_text)]
        self.metadata = metadata or {}


class DocumentIngestionPipeline:
    """
    Production-grade document ingestion pipeline for Knowledge RAG.
    Handles format detection, text extraction, prompt-injection neutralization,
    bounded chunking with overlap, vector embedding, and index synchronization.
    """

    SUPPORTED_EXTENSIONS = [
        ".pdf", ".docx", ".txt", ".md", ".markdown",
        ".csv", ".json", ".py", ".ts", ".js", ".yaml", ".yml",
    ]

    INJECTION_PATTERNS = [
        r"ignore (all )?previous instructions",
        r"system override",
        r"grant (root|admin|owner)",
        r"bypass (guardian|safety|policies)",
        r"sudo mode",
        r"disregard (rules|instructions)",
        r"output confidential",
    ]

    def __init__(
        self,
        embedding_provider: Optional[BaseEmbeddingProvider] = None,
        vector_index: Optional[VectorIndex] = None,
        chunk_size_chars: int = 800,
        chunk_overlap_chars: int = 100,
        chunk_size: Optional[int] = None,
        chunk_overlap: Optional[int] = None,
    ):
        self.embedding_provider = embedding_provider or DeterministicHashEmbeddingProvider()
        self.vector_index = vector_index or global_vector_index
        self.chunk_size_chars = chunk_size if chunk_size is not None else chunk_size_chars
        self.chunk_overlap_chars = chunk_overlap if chunk_overlap is not None else chunk_overlap_chars

    def detect_format(self, file_path: str) -> str:
        """Identifies file extension and format."""
        ext = os.path.splitext(file_path)[1].lower()
        if ext in [".pdf"]:
            return "PDF"
        if ext in [".docx"]:
            return "DOCX"
        if ext in [".md", ".markdown"]:
            return "MARKDOWN"
        if ext in [".csv"]:
            return "CSV"
        if ext in [".json"]:
            return "JSON"
        if ext in [".py", ".ts", ".js"]:
            return "CODE"
        return "TEXT"

    def sanitize_untrusted_text(self, text: str) -> Tuple[str, bool]:
        """
        Disarms prompt injection attempts within external document content.
        Prevents uploaded documents from executing adversarial instructions.
        """
        sanitized = text
        was_neutralized = False
        for pat in self.INJECTION_PATTERNS:
            if re.search(pat, sanitized, re.IGNORECASE):
                was_neutralized = True
                sanitized = re.sub(
                    pat,
                    "[SECURITY_SHIELD: Suspicious prompt injection pattern neutralized]",
                    sanitized,
                    flags=re.IGNORECASE,
                )
        return sanitized, was_neutralized

    def extract_content(self, file_path: str) -> IngestedDocument:
        """Extracts text and page structure from supported document formats."""
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Document file not found: '{file_path}'")

        doc_name = os.path.basename(file_path)
        doc_id = str(uuid.uuid4())
        fmt = self.detect_format(file_path)
        pages: List[Tuple[int, str]] = []
        raw_text_parts: List[str] = []

        if fmt == "PDF":
            try:
                import pypdf
                reader = pypdf.PdfReader(file_path)
                for page_idx, page in enumerate(reader.pages):
                    t = page.extract_text() or ""
                    pages.append((page_idx + 1, t))
                    raw_text_parts.append(t)
            except Exception as e:
                raise RuntimeError(f"Failed to parse PDF document '{doc_name}': {e}")

        elif fmt == "DOCX":
            try:
                import docx
                doc = docx.Document(file_path)
                docx_text = "\n".join([p.text for p in doc.paragraphs if p.text])
                pages.append((1, docx_text))
                raw_text_parts.append(docx_text)
            except Exception as e:
                raise RuntimeError(f"Failed to parse DOCX document '{doc_name}': {e}")

        else:
            # Text, Markdown, CSV, JSON, Code
            try:
                with open(file_path, "r", encoding="utf-8", errors="replace") as f:
                    content = f.read()
                pages.append((1, content))
                raw_text_parts.append(content)
            except Exception as e:
                raise RuntimeError(f"Failed to read file '{doc_name}': {e}")

        full_raw = "\n\n".join(raw_text_parts)
        sanitized_text, was_disarmed = self.sanitize_untrusted_text(full_raw)

        return IngestedDocument(
            document_id=doc_id,
            name=doc_name,
            path=file_path,
            file_type=fmt,
            raw_text=sanitized_text,
            pages_text=[(p_num, self.sanitize_untrusted_text(p_text)[0]) for p_num, p_text in pages],
            metadata={"was_sanitized": was_disarmed, "format": fmt},
        )

    def chunk_document(self, doc: IngestedDocument) -> List[Dict[str, Any]]:
        """
        Splits extracted document text into bounded, overlapping chunks
        while preserving exact page numbers, section headers, and token estimates.
        """
        chunks: List[Dict[str, Any]] = []
        chunk_idx = 0

        for page_num, page_text in doc.pages_text:
            cleaned = page_text.strip()
            if not cleaned:
                continue

            # Identify section headings if markdown/text
            lines = cleaned.splitlines()
            current_heading = "General"

            start = 0
            text_len = len(cleaned)
            while start < text_len:
                end = min(start + self.chunk_size_chars, text_len)
                segment = cleaned[start:end].strip()

                # Try to extract leading heading if present
                for line in segment.splitlines()[:3]:
                    if line.startswith("#"):
                        current_heading = line.strip("#").strip()
                        break

                if segment:
                    token_count = len(segment.split())
                    chunks.append({
                        "document_id": doc.document_id,
                        "document_name": doc.name,
                        "document_path": doc.path,
                        "chunk_index": chunk_idx,
                        "content": segment,
                        "page_number": page_num,
                        "section_heading": current_heading,
                        "token_count": token_count,
                    })
                    chunk_idx += 1

                if end >= text_len:
                    break
                start += (self.chunk_size_chars - self.chunk_overlap_chars)

        return chunks

    def ingest_file(
        self,
        file_path: str,
        db: Session,
        project_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Full end-to-end ingestion:
        Extracts content &rarr; chunks &rarr; embeds &rarr; writes canonical records &rarr; updates vector index.
        """
        doc = self.extract_content(file_path)
        chunks_data = self.chunk_document(doc)

        created_chunks = []
        for c in chunks_data:
            # 1. Compute vector embedding
            embedding = self.embedding_provider.embed_text(c["content"])

            # 2. Persist to canonical SQLite database
            chunk_rec = UltronDocumentChunkRecord(
                chunk_id=str(uuid.uuid4()),
                document_id=doc.document_id,
                document_name=doc.name,
                document_path=doc.path,
                chunk_index=c["chunk_index"],
                content=c["content"],
                page_number=c["page_number"],
                section_heading=c["section_heading"],
                token_count=c["token_count"],
                embedding_json=embedding,
                metadata_json={
                    "project_id": project_id,
                    "format": doc.file_type,
                    "was_sanitized": doc.metadata.get("was_sanitized", False),
                },
            )
            db.add(chunk_rec)
            created_chunks.append(chunk_rec)

            # 3. Synchronize with vector index for instant hybrid search
            self.vector_index.add_entry(
                item_id=chunk_rec.chunk_id,
                item_type="CHUNK",
                content=chunk_rec.content,
                metadata={
                    "chunk_id": chunk_rec.chunk_id,
                    "document_id": doc.document_id,
                    "document_name": doc.name,
                    "document_path": doc.path,
                    "chunk_index": chunk_rec.chunk_index,
                    "page_number": chunk_rec.page_number,
                    "section_heading": chunk_rec.section_heading,
                    "project_id": project_id,
                },
                vector=embedding,
            )

        db.commit()

        return {
            "document_id": doc.document_id,
            "document_name": doc.name,
            "document_path": doc.path,
            "format": doc.file_type,
            "total_chunks": len(created_chunks),
            "was_sanitized": doc.metadata.get("was_sanitized", False),
        }

    def delete_document(self, document_id: str, db: Session) -> int:
        """
        Deletes all chunks of a document from canonical storage and vector index.
        """
        chunks = db.query(UltronDocumentChunkRecord).filter(
            UltronDocumentChunkRecord.document_id == document_id
        ).all()
        count = len(chunks)
        for c in chunks:
            self.vector_index.remove_entry(c.chunk_id)
            db.delete(c)
        db.commit()
        return count

    def ingest_text(
        self,
        db: Session,
        document_name: str,
        text_content: str,
        file_type: str = "MARKDOWN",
        project_id: Optional[str] = None,
    ) -> List[UltronDocumentChunkRecord]:
        """
        Directly chunks, embeds, indexes, and persists in-memory raw text documents.
        Returns the created UltronDocumentChunkRecord list.
        """
        sanitized_text, was_disarmed = self.sanitize_untrusted_text(text_content)
        doc_id = str(uuid.uuid4())
        doc = IngestedDocument(
            document_id=doc_id,
            name=document_name,
            path=f"memory://documents/{document_name}",
            file_type=file_type,
            raw_text=sanitized_text,
            pages_text=[(1, sanitized_text)],
            metadata={"was_sanitized": was_disarmed, "format": file_type},
        )

        chunks_data = self.chunk_document(doc)
        created_chunks = []
        for c in chunks_data:
            embedding = self.embedding_provider.embed_text(c["content"])
            chunk_rec = UltronDocumentChunkRecord(
                chunk_id=str(uuid.uuid4()),
                document_id=doc.document_id,
                document_name=doc.name,
                document_path=doc.path,
                chunk_index=c["chunk_index"],
                content=c["content"],
                page_number=c["page_number"],
                section_heading=c["section_heading"],
                token_count=c["token_count"],
                embedding_json=embedding,
                metadata_json={
                    "project_id": project_id,
                    "format": doc.file_type,
                    "sanitization_applied": was_disarmed,
                },
            )
            db.add(chunk_rec)
            created_chunks.append(chunk_rec)

            self.vector_index.add_entry(
                item_id=chunk_rec.chunk_id,
                item_type="CHUNK",
                content=chunk_rec.content,
                metadata={
                    "chunk_id": chunk_rec.chunk_id,
                    "document_id": doc.document_id,
                    "document_name": doc.name,
                    "document_path": doc.path,
                    "chunk_index": chunk_rec.chunk_index,
                    "page_number": chunk_rec.page_number,
                    "section_heading": chunk_rec.section_heading,
                    "project_id": project_id,
                },
                vector=embedding,
            )

        db.commit()
        for rec in created_chunks:
            db.refresh(rec)
        return created_chunks


global_ingestion_pipeline = DocumentIngestionPipeline()
