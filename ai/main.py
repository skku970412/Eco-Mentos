import os
import sys
from functools import lru_cache
from pathlib import Path
from typing import Dict, Literal, Optional, Tuple

import requests
import uvicorn
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.append(str(PROJECT_ROOT))

try:
    from RAG.pipeline import RAGPipeline  # type: ignore
except Exception:  # pragma: no cover - optional dependency
    RAGPipeline = None  # type: ignore

OPENAI_BASE_URL = os.environ.get("OPENAI_BASE_URL", "http://localhost:8000/v1")
MODEL_ID = os.environ.get("MODEL_ID", "rbln-Llama-3-8B-Instruct")
DEFAULT_TEMP = float(os.environ.get("TEMP", "0.2"))
DEFAULT_MAX_TOKENS = int(os.environ.get("MAX_NEW", "512"))
API_KEY = os.environ.get("OPENAI_API_KEY")
MODEL_TARGETS = os.environ.get("MODEL_TARGETS")
RAG_TOP_K = int(os.environ.get("RAG_TOP_K", "4"))

app = FastAPI()


class ChatMessage(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str


class ChatIn(BaseModel):
    messages: list[ChatMessage] = Field(default_factory=list)
    max_tokens: int = DEFAULT_MAX_TOKENS
    temperature: float = DEFAULT_TEMP
    model: Optional[str] = None  # model alias or explicit model id


def _build_headers() -> dict[str, str]:
    headers = {"Content-Type": "application/json"}
    if API_KEY:
        headers["Authorization"] = f"Bearer {API_KEY}"
    return headers


@lru_cache(maxsize=1)
def _parse_model_targets() -> Dict[str, Tuple[str, str]]:
    """
    Parse MODEL_TARGETS env into mapping:
      alias -> (model_name, base_url)
    Format: alias:model_name@http://host:port[/v1]
    Example: eco:rbln-Llama3@http://localhost:8000/v1,firm:rbln-Llama3.1@http://localhost:8001
    """
    mapping: Dict[str, Tuple[str, str]] = {}
    if not MODEL_TARGETS:
        return mapping
    for item in MODEL_TARGETS.split(","):
        item = item.strip()
        if not item:
            continue
        if ":" not in item:
            continue
        alias, rest = item.split(":", 1)
        alias = alias.strip()
        rest = rest.strip()
        if not alias or not rest:
            continue
        if "@" in rest:
            model_name, base = rest.split("@", 1)
        else:
            model_name, base = rest, ""
        model_name = (model_name or MODEL_ID).strip()
        base = base.strip() or OPENAI_BASE_URL
        if not base.endswith("/v1"):
            base = base.rstrip("/") + "/v1"
        mapping[alias] = (model_name, base)
    return mapping


def _resolve_target(alias: Optional[str]) -> Tuple[str, str]:
    targets = _parse_model_targets()
    if alias and alias in targets:
        return targets[alias]
    if alias and "/" in alias:
        model_name = alias
    else:
        model_name = MODEL_ID
    base = OPENAI_BASE_URL
    if not base.endswith("/v1"):
        base = base.rstrip("/") + "/v1"
    return model_name, base


def _post_chat(payload: dict, base_url: str) -> dict:
    url = base_url.rstrip("/") + "/chat/completions"
    try:
        response = requests.post(url, json=payload, headers=_build_headers(), timeout=120)
    except requests.RequestException as exc:
        raise HTTPException(status_code=502, detail=f"Failed to reach OpenAI-compatible server: {exc}") from exc
    if not response.ok:
        raise HTTPException(status_code=response.status_code, detail=response.text)
    try:
        return response.json()
    except ValueError as exc:
        raise HTTPException(status_code=502, detail="Invalid JSON returned from OpenAI-compatible server") from exc


@app.post("/chat")
def chat(inp: ChatIn):
    model_name, base_url = _resolve_target(inp.model)
    payload = {
        "model": model_name,
        "messages": [msg.model_dump() for msg in inp.messages],
        "max_tokens": inp.max_tokens,
        "temperature": inp.temperature,
        "stream": False,
    }
    data = _post_chat(payload, base_url)
    try:
        content = data["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError, AttributeError) as exc:
        raise HTTPException(status_code=502, detail="OpenAI-compatible response missing assistant message") from exc
    return {
        "content": content,
        "usage": data.get("usage"),
        "model": data.get("model"),
        "upstream_model": model_name,
        "upstream_base": base_url,
    }


class RagSearchIn(BaseModel):
    query: str
    roles: list[str] = Field(default_factory=lambda: ["eco"])
    top_k: int = RAG_TOP_K


class RagSearchOut(BaseModel):
    hits: list[dict]


_rag_pipeline: Optional["RAGPipeline"] = None


def _get_rag_pipeline() -> "RAGPipeline":
    global _rag_pipeline
    if RAGPipeline is None:
        raise HTTPException(status_code=503, detail="RAG pipeline not available")
    if _rag_pipeline is None:
        _rag_pipeline = RAGPipeline()
    return _rag_pipeline


ROLE_TO_NS = {"eco": "macro", "firm": "firm", "house": "household"}

FIRM_HINTS = {
    "firm",
    "company",
    "equity",
    "stock",
    "corp",
    "industry",
    "reits",
    "per",
    "roe",
    "wise",
    "report",
    "business",
    "revenue",
}

HOUSE_HINTS = {
    "house",
    "household",
    "family",
    "debt",
    "loan",
    "mortgage",
    "residential",
    "consumer",
    "dsr",
    "personal",
    "budget",
}



def _infer_ns(text: str, meta: Dict[str, object]) -> str:
    dataset = str(meta.get("dataset", "") or "").lower()
    source = str(meta.get("source", "") or meta.get("source_file", "") or "").lower()
    blob = " ".join([dataset, source, text.lower()])

    if any(h in blob for h in FIRM_HINTS):
        return "firm"
    if any(h in blob for h in HOUSE_HINTS):
        return "household"
    return "macro"


@app.post("/rag/search", response_model=RagSearchOut)
def rag_search(inp: RagSearchIn):
    pipeline = _get_rag_pipeline()
    desired = [ROLE_TO_NS.get(role, "macro") for role in inp.roles] or ["macro"]
    candidate_k = max(1, inp.top_k) * max(1, len(desired)) * 3
    contexts = pipeline.retriever.retrieve(inp.query, top_k=candidate_k)

    hits_by_ns: Dict[str, list] = {ns: [] for ns in desired}
    fallback: list = []

    for ctx in contexts:
        text = ctx.get("text", "")
        score = float(ctx.get("score", 0.0))
        meta = {k: v for k, v in ctx.items() if k not in {"text", "score"}}
        ns = _infer_ns(str(text), meta)
        hit = {"ns": ns, "text": text, "score": score, "meta": meta}
        if ns in hits_by_ns and len(hits_by_ns[ns]) < inp.top_k:
            hits_by_ns[ns].append(hit)
        else:
            fallback.append(hit)

    for ns in desired:
        while len(hits_by_ns[ns]) < inp.top_k and fallback:
            hits_by_ns[ns].append(fallback.pop(0))

    ordered_hits = []
    for ns in desired:
        ordered_hits.extend(hits_by_ns[ns][: inp.top_k])

    return RagSearchOut(hits=ordered_hits)


if __name__ == "__main__":
    uvicorn.run(app, host=os.environ.get("AI_HOST", "0.0.0.0"), port=int(os.environ.get("PORT", "8008")))
