# 🧠 地端 LLM 問答系統

> 基於 **Ollama + FastAPI** 的本地 LLM 問答系統  
> 所有推理完全在本機執行，不依賴任何雲端服務

---

## 📋 目錄

- [系統需求](#-系統需求)
- [快速開始](#-快速開始)
- [專案結構](#-專案結構)
- [新增模型](#-新增模型)
- [API 文件](#-api-文件)
- [常見問題](#-常見問題)

---

## 💻 系統需求

| 項目 | 最低需求 |
|------|----------|
| OS | macOS 12+ / Windows 10+ / Linux |
| RAM | 8 GB（執行 7B 模型建議 16 GB） |
| Python | 3.10+ |
| Ollama | 最新版本 |

---

## 🚀 快速開始

### 1. 安裝 Ollama

前往 [https://ollama.com](https://ollama.com) 下載並安裝 Ollama。

安裝完成後啟動 Ollama 服務（macOS/Windows 開啟應用程式即可）：

```bash
# Linux 手動啟動
ollama serve
```

### 2. 下載至少一個模型

```bash
# 推薦（繁體中文友好、速度快）
ollama pull llama3.2

# 中文支援更好
ollama pull qwen2.5
```



### 3. 安裝後端依賴

```bash
cd backend
pip install -r requirements.txt
```

### 4. 啟動後端

> ⚡ 後端直接執行 Python 檔案，不需透過終端機額外指令

```bash
cd backend
python main.py
```

啟動後會看到：
```
🚀 啟動地端 LLM 問答系統後端...
📖 API 文件: http://localhost:8000/docs
🔗 前端介面: 請開啟 frontend/index.html
INFO: Uvicorn running on http://0.0.0.0:8000
```

### 5. 開啟前端

直接用瀏覽器開啟 `frontend/index.html`，或：

```bash
# macOS
open frontend/index.html

# Windows
start frontend/index.html

# Linux
xdg-open frontend/index.html
```

---

## 📁 專案結構

```
llm-qa-system/
├── backend/
│   ├── main.py            # FastAPI 主程式（直接執行）
│   └── requirements.txt   # Python 依賴
├── frontend/
│   └── index.html         # 前端介面（單檔案，直接開啟）
└── README.md
```

---

## ➕ 新增模型

只需編輯 `backend/main.py` 中的 `AVAILABLE_MODELS` 陣列：

```python
AVAILABLE_MODELS = [
    # ... 現有模型 ...

    # ✅ 新增你的模型
    {
        "id": "your-model-name",      # ollama pull 時的名稱
        "name": "顯示名稱",
        "description": "模型說明",
        "size": "7B",                  # 模型大小
        "tags": ["general", "fast"],   # 標籤：general/fast/chinese/code/reasoning/multilingual
    },
]
```

可用標籤：

| 標籤 | 說明 |
|------|------|
| `general` | 通用對話 |
| `fast` | 速度快 |
| `chinese` | 中文支援佳 |
| `code` | 程式碼生成 |
| `reasoning` | 推理能力強 |
| `multilingual` | 多語言支援 |

修改後重新啟動 `python main.py` 即可生效。

---

## 📖 API 文件

後端啟動後訪問：`http://localhost:8001/docs`

### 主要端點

| 方法 | 路徑 | 說明 |
|------|------|------|
| `GET` | `/api/health` | 系統健康檢查 |
| `GET` | `/api/models` | 取得可用模型清單（含安裝狀態） |
| `POST` | `/api/chat/stream` | 串流多輪對話（SSE） |
| `POST` | `/api/ask` | 單次問答（非串流） |

### 串流對話範例（curl）

```bash
curl -X POST http://localhost:8001/api/chat/stream \
  -H "Content-Type: application/json" \
  -d '{
    "model": "llama3.2",
    "messages": [{"role": "user", "content": "你好！"}],
    "temperature": 0.7
  }'
```

### 單次問答範例（curl）

```bash
curl -X POST http://localhost:8001/api/ask \
  -H "Content-Type: application/json" \
  -d '{
    "model": "llama3.2",
    "question": "台灣的首都是哪裡？"
  }'
```

---

## 🔧 效能調整

### 加快回復速度

1. **使用較小模型**：`llama3.2`（2B）比 `llama3.1`（8B）快約 3-4 倍
2. **調低溫度**：Temperature 設為 `0.1~0.3` 可加快收斂
3. **GPU 加速**：Ollama 會自動偵測並使用 NVIDIA / Apple Silicon GPU

### Ollama 環境變數

```bash
# 增加可同時處理的 token 數量（預設 2048）
OLLAMA_NUM_PARALLEL=2 ollama serve

# 自訂 Ollama 位置（若不在預設 port）
# 修改 main.py 中的 OLLAMA_BASE_URL
```

---

## ❓ 常見問題

**Q: 後端啟動後顯示「Ollama 未啟動」**  
A: 確認 Ollama 已安裝並開啟，執行 `ollama list` 測試是否正常。

**Q: 模型回應很慢**  
A: 改用較小的模型（如 `llama3.2` 2B 版），或確認電腦有 GPU 支援。

**Q: 如何修改系統提示詞（System Prompt）？**  
A: 在前端對話框送出請求時，API 接受 `system_prompt` 參數。後端預設為繁體中文助理。

**Q: 如何讓後端監聽不同的 port？**  
A: 修改 `main.py` 最後一行：`uvicorn.run(..., port=你的port)`

---

## 📝 授權

本專案為範例程式碼，可自由使用與修改。
