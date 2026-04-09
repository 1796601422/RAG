from dataclasses import dataclass
from pathlib import Path
import re

import fitz
from docx import Document as DocxDocument

from app.services.text_cleaner import clean_text


CHINESE_NUMERALS = "\u4e00\u4e8c\u4e09\u56db\u4e94\u516d\u4e03\u516b\u4e5d\u5341"
SECTION_PREFIX_PATTERN = rf"^(\u7b2c[{CHINESE_NUMERALS}0-9]+[\u7ae0\u8282\u90e8\u5206\u7bc7]|[0-9]+(\.[0-9]+){{0,3}})"
LIST_ITEM_PATTERN = rf"^\s*(([-*+]|[0-9]+[.)])\s+|[{CHINESE_NUMERALS}]+[\u3001.]\s*)"


@dataclass(slots=True)
class ParsedSection:
    text: str
    page_no: int | None
    section_title: str | None
    section_level: int
    block_type: str
    source_order: int


class DocumentParser:
    def parse(self, file_path: Path, file_type: str) -> list[ParsedSection]:
        if file_type == "pdf":
            return self._parse_pdf(file_path)
        if file_type == "docx":
            return self._parse_docx(file_path)
        if file_type == "md":
            return self._parse_markdown(file_path)
        if file_type == "txt":
            return self._parse_txt(file_path)
        raise ValueError(f"Unsupported file type: {file_type}")

    def _parse_pdf(self, file_path: Path) -> list[ParsedSection]:
        sections: list[ParsedSection] = []
        current_heading: str | None = None
        current_level = 1
        source_order = 0
        with fitz.open(file_path) as document:
            for page_no, page in enumerate(document, start=1):
                paragraph_buffer: list[str] = []
                blocks = [
                    block
                    for block in page.get_text("blocks")
                    if len(block) >= 5 and str(block[4]).strip()
                ]
                blocks.sort(key=lambda item: (round(float(item[1]), 1), round(float(item[0]), 1)))

                def flush_paragraph() -> None:
                    nonlocal source_order
                    if not paragraph_buffer:
                        return
                    text = clean_text("\n".join(paragraph_buffer))
                    paragraph_buffer.clear()
                    if not text:
                        return
                    source_order += 1
                    sections.append(
                        ParsedSection(
                            text=text,
                            page_no=page_no,
                            section_title=current_heading,
                            section_level=current_level,
                            block_type="paragraph",
                            source_order=source_order,
                        )
                    )

                for block in blocks:
                    raw = str(block[4]).strip()
                    for segment in raw.split("\n\n"):
                        text = clean_text(segment)
                        if not text:
                            continue
                        if self._looks_like_heading(text):
                            flush_paragraph()
                            current_heading = text
                            current_level = self._infer_heading_level(text)
                            source_order += 1
                            sections.append(
                                ParsedSection(
                                    text=text,
                                    page_no=page_no,
                                    section_title=current_heading,
                                    section_level=current_level,
                                    block_type="heading",
                                    source_order=source_order,
                                )
                            )
                            continue
                        if self._looks_like_list_item(text):
                            flush_paragraph()
                            source_order += 1
                            sections.append(
                                ParsedSection(
                                    text=text,
                                    page_no=page_no,
                                    section_title=current_heading,
                                    section_level=current_level,
                                    block_type="list_item",
                                    source_order=source_order,
                                )
                            )
                            continue
                        paragraph_buffer.append(text)
                flush_paragraph()
        return sections

    def _parse_docx(self, file_path: Path) -> list[ParsedSection]:
        sections: list[ParsedSection] = []
        document = DocxDocument(file_path)
        current_heading: str | None = None
        current_level = 1
        source_order = 0
        buffer: list[str] = []

        def flush_buffer() -> None:
            nonlocal source_order
            if not buffer:
                return
            text = clean_text("\n".join(buffer))
            buffer.clear()
            if not text:
                return
            source_order += 1
            sections.append(
                ParsedSection(
                    text=text,
                    page_no=None,
                    section_title=current_heading,
                    section_level=current_level,
                    block_type="paragraph",
                    source_order=source_order,
                )
            )

        for paragraph in document.paragraphs:
            content = paragraph.text.strip()
            if not content:
                flush_buffer()
                continue
            style_name = paragraph.style.name.lower() if paragraph.style and paragraph.style.name else ""
            if style_name.startswith("heading"):
                flush_buffer()
                current_heading = content
                current_level = self._extract_heading_level(style_name)
                source_order += 1
                sections.append(
                    ParsedSection(
                        text=content,
                        page_no=None,
                        section_title=current_heading,
                        section_level=current_level,
                        block_type="heading",
                        source_order=source_order,
                    )
                )
                continue
            if self._looks_like_list_style(style_name) or self._looks_like_list_item(content):
                flush_buffer()
                source_order += 1
                sections.append(
                    ParsedSection(
                        text=content,
                        page_no=None,
                        section_title=current_heading,
                        section_level=current_level,
                        block_type="list_item",
                        source_order=source_order,
                    )
                )
                continue
            buffer.append(content)

        flush_buffer()
        return sections

    def _parse_markdown(self, file_path: Path) -> list[ParsedSection]:
        raw_text = file_path.read_text(encoding="utf-8")
        sections: list[ParsedSection] = []
        current_heading: str | None = None
        current_level = 1
        source_order = 0
        buffer: list[str] = []

        def flush_buffer() -> None:
            nonlocal source_order
            if not buffer:
                return
            text = clean_text("\n".join(buffer))
            buffer.clear()
            if not text:
                return
            source_order += 1
            sections.append(
                ParsedSection(
                    text=text,
                    page_no=None,
                    section_title=current_heading,
                    section_level=current_level,
                    block_type="paragraph",
                    source_order=source_order,
                )
            )

        for line in raw_text.splitlines():
            stripped = line.strip()
            if not stripped:
                flush_buffer()
                continue
            if stripped.startswith("#"):
                flush_buffer()
                current_heading = stripped.lstrip("#").strip() or current_heading
                current_level = max(1, len(stripped) - len(stripped.lstrip("#")))
                source_order += 1
                sections.append(
                    ParsedSection(
                        text=current_heading or "",
                        page_no=None,
                        section_title=current_heading,
                        section_level=current_level,
                        block_type="heading",
                        source_order=source_order,
                    )
                )
                continue
            if self._looks_like_list_item(stripped):
                flush_buffer()
                source_order += 1
                sections.append(
                    ParsedSection(
                        text=clean_text(stripped),
                        page_no=None,
                        section_title=current_heading,
                        section_level=current_level,
                        block_type="list_item",
                        source_order=source_order,
                    )
                )
                continue
            buffer.append(stripped)

        flush_buffer()
        return sections

    def _parse_txt(self, file_path: Path) -> list[ParsedSection]:
        text = clean_text(file_path.read_text(encoding="utf-8"))
        sections: list[ParsedSection] = []
        for index, segment in enumerate(text.split("\n\n"), start=1):
            normalized = segment.strip()
            if not normalized:
                continue
            sections.append(
                ParsedSection(
                    text=normalized,
                    page_no=None,
                    section_title=None,
                    section_level=1,
                    block_type="paragraph",
                    source_order=index,
                )
            )
        return sections

    @staticmethod
    def _looks_like_heading(text: str) -> bool:
        if len(text) > 80 or "\n" in text:
            return False
        if text.endswith((":", "\uff1a")):
            return True
        return bool(re.match(SECTION_PREFIX_PATTERN, text))

    @staticmethod
    def _infer_heading_level(text: str) -> int:
        match = re.match(r"^([0-9]+(?:\.[0-9]+){0,3})", text)
        if match:
            return match.group(1).count(".") + 1
        if re.match(rf"^\u7b2c[{CHINESE_NUMERALS}0-9]+\u7ae0", text):
            return 1
        if re.match(rf"^\u7b2c[{CHINESE_NUMERALS}0-9]+\u8282", text):
            return 2
        return 1

    @staticmethod
    def _extract_heading_level(style_name: str) -> int:
        match = re.search(r"(\d+)", style_name)
        return max(1, int(match.group(1))) if match else 1

    @staticmethod
    def _looks_like_list_style(style_name: str) -> bool:
        return "list" in style_name or "bullet" in style_name

    @staticmethod
    def _looks_like_list_item(text: str) -> bool:
        return bool(re.match(LIST_ITEM_PATTERN, text))
