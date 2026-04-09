from collections.abc import Sequence
from pathlib import Path

from sqlalchemy import delete, select

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.models.chunk import Chunk
from app.models.document import Document, DocumentStatus
from app.services.chunking import ChunkPayload, split_sections_into_chunks
from app.services.dashscope_provider import get_dashscope_provider
from app.services.document_parser import DocumentParser
from app.services.keyword_store import get_keyword_store
from app.services.vector_store import get_vector_store


class IndexingService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.parser = DocumentParser()
        self.provider = get_dashscope_provider()
        self.vector_store = get_vector_store()
        self.keyword_store = get_keyword_store()

    def index_document(self, document_id: str) -> None:
        with SessionLocal() as session:
            document = session.get(Document, document_id)
            if document is None:
                return

            try:
                self._update_status(session, document, DocumentStatus.parsing)
                sections = self.parser.parse(Path(document.storage_path), document.file_type)
                if not sections:
                    raise ValueError("文档中未提取到可用文本。")

                self._update_status(session, document, DocumentStatus.chunking)
                chunk_payloads = split_sections_into_chunks(
                    document_id=document.id,
                    filename=document.filename,
                    sections=sections,
                    chunk_size=self.settings.chunk_size,
                    chunk_overlap=self.settings.chunk_overlap,
                    min_chunk_size=self.settings.min_chunk_size,
                    max_chunk_size=self.settings.max_chunk_size,
                )
                if not chunk_payloads:
                    raise ValueError("文档切片后没有可索引内容。")

                self._purge_existing_chunks(session, document.id)
                self._update_status(session, document, DocumentStatus.embedding)

                embeddings = self._embed_chunks(chunk_payloads)
                self.vector_store.upsert_chunks(
                    ids=[chunk.chroma_id for chunk in chunk_payloads],
                    embeddings=embeddings,
                    documents=[chunk.content for chunk in chunk_payloads],
                    metadatas=[self._chunk_metadata(chunk) for chunk in chunk_payloads],
                )
                self.keyword_store.replace_document(document.id, chunk_payloads)

                session.add_all(
                    [
                        Chunk(
                            id=chunk.chunk_id,
                            chroma_id=chunk.chroma_id,
                            document_id=chunk.document_id,
                            content=chunk.content,
                            page_no=chunk.page_no,
                            section_title=chunk.section_title,
                            start_offset=chunk.start_offset,
                            end_offset=chunk.end_offset,
                        )
                        for chunk in chunk_payloads
                    ]
                )
                document.status = DocumentStatus.ready
                document.error_message = None
                session.add(document)
                session.commit()
            except Exception as exc:
                session.rollback()
                failing_document = session.get(Document, document_id)
                if failing_document is None:
                    return
                failing_document.status = DocumentStatus.failed
                failing_document.error_message = str(exc)
                session.add(failing_document)
                session.commit()

    def _update_status(self, session, document: Document, status: DocumentStatus) -> None:
        document.status = status
        document.error_message = None
        session.add(document)
        session.commit()

    def _purge_existing_chunks(self, session, document_id: str) -> None:
        existing_ids = list(session.scalars(select(Chunk.chroma_id).where(Chunk.document_id == document_id)).all())
        self.vector_store.delete_ids(existing_ids)
        self.keyword_store.delete_document(document_id)
        session.execute(delete(Chunk).where(Chunk.document_id == document_id))
        session.commit()

    def _embed_chunks(self, chunks: Sequence[ChunkPayload]) -> list[list[float]]:
        embeddings: list[list[float]] = []
        batch_size = min(self.settings.embedding_batch_size, 10)
        for start in range(0, len(chunks), batch_size):
            batch = chunks[start : start + batch_size]
            embeddings.extend(self.provider.embed_texts([chunk.content for chunk in batch]))
        return embeddings

    @staticmethod
    def _chunk_metadata(chunk: ChunkPayload) -> dict:
        return {
            "chunk_id": chunk.chunk_id,
            "document_id": chunk.document_id,
            "filename": chunk.filename,
            "page_no": chunk.page_no or 0,
            "section_title": chunk.section_title or "",
            "start_offset": chunk.start_offset,
            "end_offset": chunk.end_offset,
            "section_level": chunk.section_level,
            "block_types": chunk.block_types,
            "source_order_start": chunk.source_order_start,
            "source_order_end": chunk.source_order_end,
        }


_indexing_service: IndexingService | None = None


def get_indexing_service() -> IndexingService:
    global _indexing_service
    if _indexing_service is None:
        _indexing_service = IndexingService()
    return _indexing_service
