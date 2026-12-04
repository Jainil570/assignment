"""Load Northwind knowledge from Markdown files with simple YAML-style frontmatter."""

import re
from pathlib import Path

from app.knowledge.models import Chunk, Document

MAX_CHUNK_CHARS = 900


def _parse_frontmatter(raw: str) -> tuple[dict[str, str], str]:
    if not raw.startswith("---"):
        return {}, raw
    end = raw.find("\n---", 3)
    if end == -1:
        return {}, raw
    meta: dict[str, str] = {}
    for line in raw[3:end].strip().splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            meta[key.strip()] = value.strip()
    return meta, raw[end + 4 :].lstrip("\n")


def load_documents(directory: Path) -> list[Document]:
    if not directory.is_dir():
        raise FileNotFoundError(f"Knowledge directory not found: {directory}")
    docs: list[Document] = []
    for path in sorted(directory.glob("*.md")):
        meta, body = _parse_frontmatter(path.read_text(encoding="utf-8"))
        title_match = re.search(r"^#\s+(.+)$", body, re.MULTILINE)
        docs.append(
            Document(
                id=meta.get("id", path.stem),
                title=meta.get("title") or (title_match.group(1) if title_match else path.stem),
                category=meta.get("category", "General"),
                kind=meta.get("kind", "guidance"),
                owner=meta.get("owner"),
                summary=meta.get("summary", ""),
                last_updated=meta.get("last_updated", ""),
                status=meta.get("status", "active"),
                path=path.name,
                body=body,
            )
        )
    return docs


def chunk_document(doc: Document) -> list[Chunk]:
    """Split by '##' sections; split oversized sections on paragraph boundaries."""
    chunks: list[Chunk] = []
    sections = re.split(r"^##\s+", doc.body, flags=re.MULTILINE)
    for i, section in enumerate(sections):
        if i == 0:
            # Preamble: drop the H1 line, keep any intro text.
            heading = "Overview"
            text = re.sub(r"^#\s+.+$", "", section, count=1, flags=re.MULTILINE).strip()
        else:
            heading, _, text = section.partition("\n")
            heading, text = heading.strip(), text.strip()
        if not text:
            continue
        parts, current = [], ""
        for para in re.split(r"\n\s*\n", text):
            if current and len(current) + len(para) > MAX_CHUNK_CHARS:
                parts.append(current)
                current = para
            else:
                current = f"{current}\n\n{para}" if current else para
        if current:
            parts.append(current)
        for j, part in enumerate(parts):
            chunks.append(
                Chunk(
                    id=f"{doc.id}#{len(chunks)}",
                    doc_id=doc.id,
                    doc_title=doc.title,
                    heading=heading if j == 0 else f"{heading} (cont.)",
                    text=part.strip(),
                )
            )
    return chunks
