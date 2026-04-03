
import json
import time
import httpx
import asyncio
import uvicorn
from typing import AsyncGenerator
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

# -------------------------------------------------
# 可擴充模型陣列，新增模型只需在此加入
# -------------------------------------------------
AVAILABLE_MODELS = [
    {
        "id": "llama3.2",
        "name": "Llama 3.2",
        "description": "Meta 最新輕量化模型，適合日常問答",
        "size": "2B",
        "tags": ["general", "fast"],
    },
    {
        "id": "llama3.1",
        "name": "Llama 3.1",
        "description": "Meta 高品質通用模型",
        "size": "8B",
        "tags": ["general", "balanced"],
    },
    {
        "id": "gemma3",
        "name": "Gemma 3",
        "description": "Google 開源高效能模型",
        "size": "4B",
        "tags": ["general", "multilingual"],
    },
    {
        "id": "mistral",
        "name": "Mistral 7B",
        "description": "法國 Mistral AI 強大通用模型",
        "size": "7B",
        "tags": ["general", "reasoning"],
    },
    {
        "id": "qwen2.5",
        "name": "Qwen 2.5",
        "description": "阿里巴巴優秀中文支援模型",
        "size": "7B",
        "tags": ["chinese", "multilingual"],
    },
    {
        "id": "deepseek-r1",
        "name": "DeepSeek R1",
        "description": "深度求索推理增強模型",
        "size": "7B",
        "tags": ["reasoning", "code"],
    },
    {
        "id": "phi4",
        "name": "Phi-4",
        "description": "微軟小型高效能模型",
        "size": "14B",
        "tags": ["reasoning", "fast"],
    },
    {
        "id": "codellama",
        "name": "Code Llama",
        "description": "Meta 專為程式碼設計的模型",
        "size": "7B",
        "tags": ["code"],
    },
]

OLLAMA_BASE_URL = "http://localhost:11434"
OLLAMA_TIMEOUT = 120.0

app = FastAPI(
    title="地端 LLM 問答系統",
    description="基於 Ollama 的本地 LLM 問答 API",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# -------------------------------------------------
# Pydantic models
# -------------------------------------------------
class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    model: str
    messages: list[ChatMessage]
    stream: bool = True
    system_prompt: str = "你是一個有幫助的 AI 助手，請用繁體中文回答問題。"
    temperature: float = 0.7


class QuickAskRequest(BaseModel):
    model: str
    question: str
    system_prompt: str = "你是一個有幫助的 AI 助手，請用繁體中文回答問題。"


# -------------------------------------------------
# Helpers
# -------------------------------------------------
_installed_model_map: dict[str, str] = {}  # {base_name: full_name_with_tag}


def normalize_model(model: str) -> str:
    """回傳 Ollama 認識的完整模型名稱（含 tag）"""
    if model in _installed_model_map:
        return _installed_model_map[model]
    return model if ":" in model else f"{model}:latest"


def build_prompt(messages: list[dict], system_prompt: str) -> str:
    """將多輪對話轉成單一 prompt 字串，供 /api/generate 使用"""
    parts = []
    if system_prompt:
        parts.append(f"[系統]: {system_prompt}")
    for m in messages:
        role = "用戶" if m["role"] == "user" else "助手"
        parts.append(f"[{role}]: {m['content']}")
    parts.append("[助手]: ")
    return "\n\n".join(parts)


async def check_ollama_running() -> bool:
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get(f"{OLLAMA_BASE_URL}/api/tags")
            return resp.status_code == 200
    except Exception:
        return False


async def get_installed_models() -> dict[str, str]:
    """回傳 {base_name: full_name} 例如 {'llama3.2': 'llama3.2:latest'}"""
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(f"{OLLAMA_BASE_URL}/api/tags")
            data = resp.json()
            result = {}
            for m in data.get("models", []):
                full = m["name"]
                base = full.split(":")[0]
                result[base] = full
            return result
    except Exception:
        return {}


async def stream_ollama_response(
    model: str, messages: list[dict], system_prompt: str, temperature: float
) -> AsyncGenerator[str, None]:
    """使用 /api/generate 串流（相容所有 Ollama 版本，避免 404）"""
    full_model = normalize_model(model)
    prompt = build_prompt(messages, system_prompt)

    payload = {
        "model": full_model,
        "prompt": prompt,
        "stream": True,
        "options": {
            "temperature": temperature,
            "num_predict": 2048,
        },
    }

    print(f"[Ollama] model={full_model}")

    try:
        async with httpx.AsyncClient(timeout=OLLAMA_TIMEOUT) as client:
            async with client.stream(
                "POST",
                f"{OLLAMA_BASE_URL}/api/generate",
                json=payload,
            ) as response:
                if response.status_code != 200:
                    body = await response.aread()
                    err_msg = body.decode(errors="replace")[:300]
                    print(f"[Ollama] HTTP {response.status_code}: {err_msg}")
                    yield f"data: {json.dumps({'error': f'Ollama 錯誤 {response.status_code}: {err_msg}'})}\n\n"
                    return

                async for line in response.aiter_lines():
                    if not line.strip():
                        continue
                    try:
                        chunk = json.loads(line)
                        token = chunk.get("response", "")
                        if token:
                            yield f"data: {json.dumps({'content': token, 'done': False})}\n\n"
                        if chunk.get("done"):
                            yield f"data: {json.dumps({'content': '', 'done': True})}\n\n"
                    except json.JSONDecodeError:
                        continue

    except httpx.ConnectError:
        yield f"data: {json.dumps({'error': '無法連接 Ollama，請確認服務正在運行 (http://localhost:11434)'})}\n\n"
    except Exception as e:
        yield f"data: {json.dumps({'error': str(e)})}\n\n"


# -------------------------------------------------
# Routes
# -------------------------------------------------
@app.get("/")
async def root():
    return {"message": "地端 LLM 問答系統 API", "version": "1.0.0", "docs": "/docs"}


@app.get("/api/health")
async def health_check():
    ollama_ok = await check_ollama_running()
    return {
        "status": "ok" if ollama_ok else "degraded",
        "ollama": ollama_ok,
        "timestamp": time.time(),
    }


@app.get("/api/models")
async def list_models():
    global _installed_model_map
    _installed_model_map = await get_installed_models()
    models_with_status = [
        {**m, "installed": m["id"] in _installed_model_map}
        for m in AVAILABLE_MODELS
    ]
    return {"models": models_with_status, "total": len(models_with_status)}


@app.post("/api/chat/stream")
async def chat_stream(request: ChatRequest):
    global _installed_model_map
    if not _installed_model_map:
        _installed_model_map = await get_installed_models()

    if not any(m["id"] == request.model for m in AVAILABLE_MODELS):
        raise HTTPException(status_code=400, detail=f"不支援的模型: {request.model}")

    messages = [{"role": m.role, "content": m.content} for m in request.messages]

    return StreamingResponse(
        stream_ollama_response(
            request.model, messages, request.system_prompt, request.temperature
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@app.post("/api/ask")
async def quick_ask(request: QuickAskRequest):
    if not any(m["id"] == request.model for m in AVAILABLE_MODELS):
        raise HTTPException(status_code=400, detail=f"不支援的模型: {request.model}")

    full_model = normalize_model(request.model)
    prompt = build_prompt(
        [{"role": "user", "content": request.question}],
        request.system_prompt,
    )
    payload = {
        "model": full_model,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0.7, "num_predict": 2048},
    }

    start_time = time.time()
    try:
        async with httpx.AsyncClient(timeout=OLLAMA_TIMEOUT) as client:
            resp = await client.post(f"{OLLAMA_BASE_URL}/api/generate", json=payload)
            data = resp.json()
            elapsed = time.time() - start_time
            return {
                "answer": data.get("response", ""),
                "model": request.model,
                "elapsed_seconds": round(elapsed, 2),
            }
    except httpx.ConnectError:
        raise HTTPException(status_code=503, detail="無法連接 Ollama 服務")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/models/{model_id}/pull-command")
async def get_pull_command(model_id: str):
    if not any(m["id"] == model_id for m in AVAILABLE_MODELS):
        raise HTTPException(status_code=404, detail="找不到該模型")
    return {"command": f"ollama pull {model_id}"}


if __name__ == "__main__":
    print("API 文件: http://localhost:8001/docs")
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8001,
        reload=False,
        workers=1,
        log_level="info",
        access_log=True,
    )