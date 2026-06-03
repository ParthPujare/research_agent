from pydantic import BaseModel


class Source(BaseModel):
    url: str
    title: str
    source_name: str
    date: str


class Content(BaseModel):
    url: str
    title: str
    source_name: str
    date: str
    content: str


class Fact(BaseModel):
    statement: str
    confidence: float
    source_id: int
    topic: str


class MergedFact(BaseModel):
    fact: str
    sources: list[str]
    confidence: float


class Report(BaseModel):
    query: str
    content: str
    created_at: str
