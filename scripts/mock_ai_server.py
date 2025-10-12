#!/usr/bin/env python3
"""
Lightweight mock AI service so the frontend/backend can run without heavy models.
Provides /chat and /rag/search endpoints that return canned data.
"""
from __future__ import annotations

import random
from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel
import uvicorn

app = FastAPI(title="Mock AI Service")


class ChatMessage(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    messages: list[ChatMessage]
    max_tokens: int | None = None
    temperature: float | None = None
    model: str | None = None


@app.post("/chat")
def chat(req: ChatRequest):
    user_msg = next((m.content for m in reversed(req.messages) if m.role == "user"), "")
    canned = [
        "현재는 모의 응답입니다. 실 모델이 없어도 프론트/백엔드를 확인할 수 있어요.",
        "AI 코어 없이도 동작하도록 구성된 Mock 서버의 답변입니다.",
        "이 메시지는 개발용 가짜 모델이 생성한 것입니다.",
    ]
    text = random.choice(canned)
    return {
        "content": f"{text}\n\n요청 요약: {user_msg[:120]}",
        "usage": {"prompt_tokens": 64, "completion_tokens": 32},
        "model": req.model or "mock-model",
    }


class RagHit(BaseModel):
    ns: str
    text: str
    meta: dict[str, str] | None = None
    score: float | None = None


class RagRequest(BaseModel):
    query: str
    roles: list[str]
    top_k: int = 3


@app.post("/rag/search")
def rag_search(req: RagRequest):
    hits: list[RagHit] = []
    base_meta = {"source": "mock", "date": "2025-01-01"}
    namespaces = req.roles or ["eco"]
    for ns in namespaces:
        for idx in range(req.top_k):
            hits.append(
                RagHit(
                    ns="macro" if ns == "eco" else ("firm" if ns == "firm" else "household"),
                    text=f"[모의 근거] {req.query} 관련 샘플 문장 {idx + 1}",
                    meta=base_meta | {"ns": ns},
                    score=0.75 - idx * 0.05,
                )
            )
    return {"hits": [hit.model_dump() for hit in hits]}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8100)
