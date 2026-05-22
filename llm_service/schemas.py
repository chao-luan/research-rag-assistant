from pydantic import BaseModel
from typing import List, Dict


class QuestionRequest(BaseModel):
    question: str


class SnippetInfo(BaseModel):
    source: str
    content: str


class AnswerResponse(BaseModel):
    answer: str
    processing_time: float
    sources: List[str] = []
    snippets: List[SnippetInfo] = []


class UrlInjectionRequest(BaseModel):
    urls: List[str]


class DeleteRequest(BaseModel):
    url: str


class MetadataQueryResponse(BaseModel):
    metadata_counts: Dict[str, int]


class SearchRequest(BaseModel):
    query: str
    top_k: int = 5


class SearchResponse(BaseModel):
    results: List[Dict[str, str]]
