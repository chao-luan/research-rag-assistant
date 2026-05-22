from fastapi import FastAPI, HTTPException, BackgroundTasks, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager

from schemas import (
    QuestionRequest, AnswerResponse, UrlInjectionRequest,
    MetadataQueryResponse, DeleteRequest, SearchRequest, SearchResponse,
    SnippetInfo,
)
from vectordb import (
    add_urls_to_vectorstore, add_files_to_vectorstore,
    get_metadata_counts, delete_by_metadata,
    get_qdrant_client, search_similar,
)
from config import settings

import os
import re
import time
import logging

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
logging.basicConfig(
    level=LOG_LEVEL,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("rag_api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting RAG API...")
    yield
    logger.info("Shutting down RAG API.")


app = FastAPI(title="科研知识库 RAG 问答助手", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


RAG_SYSTEM_PROMPT = """你是一个面向科研、机器学习、强化学习和论文阅读场景的文档问答助手。你的任务是严格根据提供的文档片段回答用户问题。

核心规则：
1. 你只能基于以下检索到的文档片段回答。严禁脱离文档内容自由发挥或编造信息。
2. 所有术语（如 reward hacking、reward shaping、overfitting 等）必须在文档所描述的科研/机器学习/强化学习语境下解释，不得泛化为日常用语或游戏作弊等无关含义。
3. 如果文档片段中没有足够依据回答问题，你必须明确回复："当前知识库中没有检索到足够相关的内容，无法基于已有文档可靠回答该问题。"
4. 默认使用中文回答。如果用户明确要求英文，则用英文回答。
5. 回答要结构清晰、逻辑连贯，可以使用分点列举。
6. 不要在回答中提及"根据检索到的片段"、"根据文档"等元描述，直接给出回答内容。"""

RAG_USER_PROMPT = """请基于以下文档片段回答问题。注意：所有概念请在科研/机器学习/强化学习语境下解释。

检索到的文档片段：
{context}

用户问题：{question}

请直接给出回答。如果依据不足，请明确说明。"""


def _clean_snippet(text: str) -> str:
    text = re.sub(r'[{}\[\]]', ' ', text)
    text = re.sub(r'"[^"]*":\s*', '', text)
    text = re.sub(r'\\[nrt]', ' ', text)
    text = re.sub(r'\s+', ' ', text).strip()
    return text


def _build_rag_response(question: str, docs: list) -> tuple[str, list[str], list[dict]]:
    context_parts = []
    sources = []
    snippets = []

    for i, doc in enumerate(docs, 1):
        content = doc.page_content.strip()
        if not content:
            continue
        context_parts.append(f"[片段{i}] {content}")
        source = (
            doc.metadata.get("source")
            or doc.metadata.get("url")
            or doc.metadata.get("file_name")
            or "未知来源"
        )
        sources.append(source)
        cleaned = _clean_snippet(content)
        snippet_text = cleaned[:200] + ("..." if len(cleaned) > 200 else "")
        snippets.append({"source": source, "content": snippet_text})

    seen = set()
    unique_sources = []
    for s in sources:
        if s not in seen:
            seen.add(s)
            unique_sources.append(s)

    context = "\n\n".join(context_parts)
    prompt = RAG_USER_PROMPT.format(context=context, question=question)
    return prompt, unique_sources, snippets


def _call_ollama(system_prompt: str, user_prompt: str) -> str:
    from langchain_ollama import ChatOllama

    llm = ChatOllama(temperature=0, model=settings.LLM_MODEL)
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]
    response = llm.invoke(messages)
    return response.content


@app.post("/ask", response_model=AnswerResponse)
async def ask_question(request: QuestionRequest):
    start = time.perf_counter()
    try:
        docs = search_similar(request.question, k=5)

        if not docs:
            return AnswerResponse(
                answer="当前知识库中没有检索到足够相关的内容，无法基于已有文档可靠回答该问题。",
                processing_time=f"{time.perf_counter() - start:.2f}",
                sources=[],
                snippets=[],
            )

        user_prompt, sources, snippets = _build_rag_response(request.question, docs)

        has_relevant = any(len(d.page_content.strip()) > 20 for d in docs)
        if not has_relevant:
            return AnswerResponse(
                answer="当前知识库中没有检索到足够相关的内容，无法基于已有文档可靠回答该问题。",
                processing_time=f"{time.perf_counter() - start:.2f}",
                sources=[],
                snippets=[],
            )

        raw_answer = _call_ollama(RAG_SYSTEM_PROMPT, user_prompt)

        elapsed = time.perf_counter() - start
        return AnswerResponse(
            answer=raw_answer,
            processing_time=f"{elapsed:.2f}",
            sources=sources,
            snippets=[SnippetInfo(**s) for s in snippets],
        )

    except Exception as e:
        logger.exception("Error in /ask: %s", e)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.post("/search", response_model=SearchResponse)
async def search_knowledge_base(request: SearchRequest):
    try:
        docs = search_similar(request.query, k=request.top_k)
        results = []
        for doc in docs:
            source = (
                doc.metadata.get("source")
                or doc.metadata.get("url")
                or doc.metadata.get("file_name")
                or "未知来源"
            )
            results.append({
                "content": doc.page_content,
                "source": source,
            })
        return SearchResponse(results=results)
    except Exception as e:
        logger.exception("Error in /search: %s", e)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.post("/inject")
async def inject_urls(request: UrlInjectionRequest, background_tasks: BackgroundTasks):
    try:
        if not request.urls:
            raise HTTPException(status_code=400, detail="No URLs provided")

        added_count, errors = add_urls_to_vectorstore(request.urls)

        if errors:
            return {
                "message": f"Added {added_count} chunks with {len(errors)} errors",
                "errors": errors,
                "status": "partial_success",
                "added_count": added_count,
            }

        return {
            "message": f"Successfully added {added_count} chunks",
            "status": "success",
            "added_count": added_count,
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Unexpected error in /inject: %s", e)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.post("/upload")
async def upload_files(files: list[UploadFile] = File(...)):
    file_infos = []
    for f in files:
        ext = os.path.splitext(f.filename)[1].lower()
        if ext not in (".txt", ".md"):
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported file type: {ext}. Only .txt and .md are supported.",
            )
        raw = await f.read()
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            text = raw.decode("gbk", errors="ignore")
        file_infos.append({"filename": f.filename, "content": text})

    try:
        added_count, errors = add_files_to_vectorstore(file_infos)
        if errors:
            return {
                "message": f"Added {added_count} chunks with {len(errors)} errors",
                "errors": errors,
                "status": "partial_success",
                "added_count": added_count,
            }
        return {
            "message": f"Successfully added {added_count} chunks",
            "status": "success",
            "added_count": added_count,
        }
    except Exception as e:
        logger.exception("Error in /upload: %s", e)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.post("/delete_by_metadata")
async def delete_by_metadata_endpoint(request: DeleteRequest, background_tasks: BackgroundTasks):
    try:
        if not request.url:
            raise HTTPException(status_code=400, detail="Missing 'url' in request")

        deleted_count = delete_by_metadata(request.url)

        if deleted_count > 0:
            return {
                "message": f"Successfully deleted {deleted_count} chunks with metadata '{request.url}'",
                "deleted_count": deleted_count,
                "status": "success",
            }
        else:
            return {
                "message": f"No chunks found with metadata '{request.url}'",
                "deleted_count": 0,
                "status": "no_match",
            }
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error in /delete_by_metadata: %s", e)
        raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/metadata/counts", response_model=MetadataQueryResponse)
async def get_metadata_counts_endpoint():
    try:
        counts = get_metadata_counts()
        return MetadataQueryResponse(metadata_counts=counts)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/config")
async def get_config():
    ss = settings.EMBEDDINGS_MODEL
    return {
        "llm_model": settings.LLM_MODEL,
        "embeddings_model": ss.rsplit("/", 1)[-1],
    }


@app.get("/api/status")
async def get_status():
    qdrant_ok = False
    ollama_ok = False

    try:
        client = get_qdrant_client()
        client.get_collections()
        qdrant_ok = True
    except Exception:
        pass

    try:
        import urllib.request
        req = urllib.request.Request(f"{settings.OLLAMA_HOST}/api/tags")
        resp = urllib.request.urlopen(req, timeout=3.0)
        ollama_ok = resp.status == 200
    except Exception:
        pass

    return {
        "qdrant": qdrant_ok,
        "ollama": ollama_ok,
    }


app.mount("/", StaticFiles(directory="dist", html=True), name="static")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
