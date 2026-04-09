from dataclasses import dataclass
import uuid

from app.services.document_parser import ParsedSection


SENTENCE_BOUNDARIES = [
    "\n\n",
    "\n",
    "\u3002",
    "\uff01",
    "\uff1f",
    "\uff1b",
    ".",
    "!",
    "?",
    ";",
    ",",
    "\uff0c",
    " ",
]


@dataclass(slots=True)
class ChunkPayload:
    chunk_id: str
    chroma_id: str
    content: str
    document_id: str
    filename: str
    page_no: int | None
    section_title: str | None
    start_offset: int
    end_offset: int
    section_level: int
    block_types: list[str]
    source_order_start: int
    source_order_end: int


def split_sections_into_chunks(
    *,
    document_id: str,
    filename: str,
    sections: list[ParsedSection],
    chunk_size: int,
    chunk_overlap: int,
    min_chunk_size: int = 120,
    max_chunk_size: int | None = None,
) -> list[ChunkPayload]:
    ordered_sections = [section for section in sections if section.text]
    offsets = _build_section_offsets(ordered_sections)
    chunks: list[ChunkPayload] = []
    current_group: list[ParsedSection] = []
    max_chunk_size = max_chunk_size or chunk_size

    for section in ordered_sections:
        if section.block_type == "heading":
            if current_group:
                _append_group_chunks(
                    chunks=chunks,
                    group=current_group,
                    document_id=document_id,
                    filename=filename,
                    section_offsets=offsets,
                    target_chunk_size=chunk_size,
                    max_chunk_size=max_chunk_size,
                    chunk_overlap=chunk_overlap,
                )
                current_group = []
            current_group.append(section)
            continue

        candidate = current_group + [section]
        if current_group and _group_text_length(candidate) > max_chunk_size:
            _append_group_chunks(
                chunks=chunks,
                group=current_group,
                document_id=document_id,
                filename=filename,
                section_offsets=offsets,
                target_chunk_size=chunk_size,
                max_chunk_size=max_chunk_size,
                chunk_overlap=chunk_overlap,
            )
            current_group = [section]
            continue
        current_group = candidate

        if _group_text_length(current_group) >= min_chunk_size:
            _append_group_chunks(
                chunks=chunks,
                group=current_group,
                document_id=document_id,
                filename=filename,
                section_offsets=offsets,
                target_chunk_size=chunk_size,
                max_chunk_size=max_chunk_size,
                chunk_overlap=chunk_overlap,
            )
            current_group = []

    if current_group:
        _append_group_chunks(
            chunks=chunks,
            group=current_group,
            document_id=document_id,
            filename=filename,
            section_offsets=offsets,
            target_chunk_size=chunk_size,
            max_chunk_size=max_chunk_size,
            chunk_overlap=chunk_overlap,
        )
    return chunks


def _append_group_chunks(
    *,
    chunks: list[ChunkPayload],
    group: list[ParsedSection],
    document_id: str,
    filename: str,
    section_offsets: dict[int, tuple[int, int]],
    target_chunk_size: int,
    max_chunk_size: int,
    chunk_overlap: int,
) -> None:
    if not group:
        return
    combined = "\n\n".join(section.text for section in group).strip()
    if len(combined) <= max_chunk_size:
        _append_chunk(
            chunks=chunks,
            document_id=document_id,
            filename=filename,
            group=group,
            content=combined,
            start_offset=section_offsets[id(group[0])][0],
            end_offset=section_offsets[id(group[-1])][1],
        )
        return

    headings = [section for section in group if section.block_type == "heading"]
    long_sections = [section for section in group if section.block_type != "heading"]
    heading_text = "\n\n".join(section.text for section in headings).strip()
    heading_prefix = f"{heading_text}\n\n" if heading_text else ""
    available_size = max(1, target_chunk_size - len(heading_prefix))
    long_text = "\n\n".join(section.text for section in long_sections).strip()
    spans = _split_text_with_boundaries(long_text, available_size, chunk_overlap)
    long_start_offset = (
        section_offsets[id(long_sections[0])][0]
        if long_sections
        else section_offsets[id(group[0])][0]
    )
    for start, end, content in spans:
        _append_chunk(
            chunks=chunks,
            document_id=document_id,
            filename=filename,
            group=group,
            content=f"{heading_prefix}{content}".strip(),
            start_offset=long_start_offset + start,
            end_offset=long_start_offset + end,
        )


def _append_chunk(
    *,
    chunks: list[ChunkPayload],
    document_id: str,
    filename: str,
    group: list[ParsedSection],
    content: str,
    start_offset: int,
    end_offset: int,
) -> None:
    chunk_number = len(chunks) + 1
    chunk_id = f"{document_id}_{chunk_number:04d}"
    point_id = str(uuid.uuid5(uuid.NAMESPACE_URL, chunk_id))
    page_numbers = [section.page_no for section in group if section.page_no is not None]
    section_titles = [section.section_title for section in group if section.section_title]
    chunks.append(
        ChunkPayload(
            chunk_id=chunk_id,
            chroma_id=point_id,
            content=content,
            document_id=document_id,
            filename=filename,
            page_no=page_numbers[0] if page_numbers else None,
            section_title=section_titles[-1] if section_titles else None,
            start_offset=start_offset,
            end_offset=end_offset,
            section_level=min(section.section_level for section in group),
            block_types=list(dict.fromkeys(section.block_type for section in group)),
            source_order_start=min(section.source_order for section in group),
            source_order_end=max(section.source_order for section in group),
        )
    )


def _build_section_offsets(sections: list[ParsedSection]) -> dict[int, tuple[int, int]]:
    offsets: dict[int, tuple[int, int]] = {}
    current_offset = 0
    for section in sections:
        start = current_offset
        end = start + len(section.text)
        offsets[id(section)] = (start, end)
        current_offset = end + 2
    return offsets


def _group_text_length(group: list[ParsedSection]) -> int:
    return len("\n\n".join(section.text for section in group))


def _split_text_with_boundaries(text: str, chunk_size: int, chunk_overlap: int) -> list[tuple[int, int, str]]:
    normalized = text.strip()
    if not normalized:
        return []

    spans: list[tuple[int, int, str]] = []
    start = 0
    length = len(normalized)
    chunk_size = max(1, chunk_size)

    while start < length:
        end = min(start + chunk_size, length)
        if end < length:
            boundary = _find_boundary(normalized, start, end)
            if boundary > start:
                end = boundary
        chunk_text = normalized[start:end].strip()
        if chunk_text:
            spans.append((start, start + len(chunk_text), chunk_text))
        if end >= length:
            break
        start = max(end - chunk_overlap, start + 1)

    return spans


def _find_boundary(text: str, start: int, end: int) -> int:
    search_floor = start + int((end - start) * 0.6)
    best = -1
    best_sep_len = 0
    for separator in SENTENCE_BOUNDARIES:
        index = text.rfind(separator, search_floor, end)
        if index > best:
            best = index
            best_sep_len = len(separator)
    if best == -1:
        return end
    return best + best_sep_len
