from pathlib import Path

from app.prompts.qa import FALLBACK_ANSWER, build_messages
from app.services.document_parser import DocumentParser


def test_markdown_parser_preserves_heading_level_and_list_items(tmp_path: Path) -> None:
    file_path = tmp_path / "demo.md"
    file_path.write_text("# Heading\n\n- item one\n\nParagraph text.", encoding="utf-8")

    sections = DocumentParser().parse(file_path, "md")

    assert sections[0].block_type == "heading"
    assert sections[0].section_level == 1
    assert any(section.block_type == "list_item" for section in sections)
    assert any(section.block_type == "paragraph" for section in sections)


def test_prompt_build_messages_includes_context_and_fallback() -> None:
    messages = build_messages(
        "What happened?",
        [
            {
                "filename": "demo.pdf",
                "page_no": 2,
                "section_title": "Summary",
                "content": "Important evidence.",
                "retrieval_note": "vector retrieval hit",
            }
        ],
    )

    assert len(messages) == 2
    assert "demo.pdf" in messages[1]["content"]
    assert FALLBACK_ANSWER in messages[1]["content"]
