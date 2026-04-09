from app.services.retrieval import RetrievalDebug, RetrievalService, RetrievedContext


def test_retrieval_fallback_rerank_prefers_lexically_relevant_chunk() -> None:
    service = RetrievalService()
    candidates = [
        RetrievedContext(
            chunk_id="chunk-a",
            document_id="doc-1",
            filename="a.txt",
            page_no=None,
            section_title=None,
            content="dust storm transport path in north china",
            score=0.4,
            start_offset=0,
            end_offset=20,
            retrieval_note="vector retrieval hit",
            vector_score=0.4,
            keyword_score=0.9,
        ),
        RetrievedContext(
            chunk_id="chunk-b",
            document_id="doc-1",
            filename="b.txt",
            page_no=None,
            section_title=None,
            content="unrelated agriculture content",
            score=0.7,
            start_offset=0,
            end_offset=20,
            retrieval_note="vector retrieval hit",
            vector_score=0.7,
            keyword_score=0.0,
        ),
    ]

    reranked = service._fallback_rerank("dust storm path", candidates)

    assert reranked[0]["chunk_id"] == "chunk-a"


def test_retrieval_dedupes_duplicate_neighbors() -> None:
    service = RetrievalService()
    contexts = [
        RetrievedContext(
            chunk_id="chunk-a",
            document_id="doc-1",
            filename="a.txt",
            page_no=None,
            section_title=None,
            content="same content" * 30,
            score=0.8,
            start_offset=0,
            end_offset=20,
            rerank_score=0.8,
        ),
        RetrievedContext(
            chunk_id="chunk-b",
            document_id="doc-1",
            filename="a.txt",
            page_no=None,
            section_title=None,
            content="same content" * 30,
            score=0.7,
            start_offset=21,
            end_offset=40,
            rerank_score=0.7,
        ),
    ]

    deduped = service._dedupe_neighbors(contexts)

    assert len(deduped) == 1
