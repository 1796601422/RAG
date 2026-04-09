import uuid

from app.services.chunking import split_sections_into_chunks
from app.services.document_parser import ParsedSection


def test_split_sections_into_chunks_merges_heading_with_body() -> None:
    sections = [
        ParsedSection(
            text="1. Background",
            page_no=3,
            section_title="1. Background",
            section_level=1,
            block_type="heading",
            source_order=1,
        ),
        ParsedSection(
            text="First paragraph. " * 20,
            page_no=3,
            section_title="1. Background",
            section_level=1,
            block_type="paragraph",
            source_order=2,
        ),
    ]

    chunks = split_sections_into_chunks(
        document_id="doc-1",
        filename="demo.pdf",
        sections=sections,
        chunk_size=160,
        chunk_overlap=20,
        min_chunk_size=40,
        max_chunk_size=260,
    )

    assert len(chunks) >= 1
    assert chunks[0].section_title == "1. Background"
    assert "Background" in chunks[0].content
    assert "heading" in chunks[0].block_types
    assert chunks[0].start_offset == 0
    for chunk in chunks:
        assert str(uuid.UUID(chunk.chroma_id)) == chunk.chroma_id


def test_split_sections_into_chunks_splits_long_sections_with_overlap() -> None:
    sections = [
        ParsedSection(
            text="Sentence one. Sentence two. Sentence three. " * 20,
            page_no=1,
            section_title="Overview",
            section_level=1,
            block_type="paragraph",
            source_order=1,
        )
    ]

    chunks = split_sections_into_chunks(
        document_id="doc-2",
        filename="demo.txt",
        sections=sections,
        chunk_size=120,
        chunk_overlap=25,
        min_chunk_size=60,
        max_chunk_size=120,
    )

    assert len(chunks) > 1
    assert all(chunk.section_level == 1 for chunk in chunks)
    assert chunks[1].start_offset < chunks[0].end_offset
