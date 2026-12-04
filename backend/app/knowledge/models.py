from pydantic import BaseModel


class Document(BaseModel):
    id: str
    title: str
    category: str
    kind: str  # policy | guidance
    owner: str | None = None
    summary: str
    last_updated: str
    status: str
    path: str
    body: str


class Chunk(BaseModel):
    id: str
    doc_id: str
    doc_title: str
    heading: str
    text: str


class RetrievedChunk(BaseModel):
    chunk: Chunk
    score: float
