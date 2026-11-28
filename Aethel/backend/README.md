# TONLab Project Aethel v2.0.0 — Backend Service

The high-performance, zero-dependency multi-modal AI Assistant Engine and Autonomous Workspace daemon for **Project Aethel**, powering intelligent agentic automation for LibreOffice Writer and Calc.

---

## Architecture Overview

**TONLab Project Aethel v2.0.0** is built from the ground up to be **100% pure Python 3 Standard Library**:
- **Zero Third-Party `pip` Dependencies:** No FastAPI, Uvicorn, `httpx`, or `pydantic`. Runs natively inside any standard Python 3.8+ environment or embedded LibreOffice Python runtime across Windows, Linux, and macOS.
- **Multi-Threaded HTTP Engine:** Uses standard library `http.server.ThreadingHTTPServer` and `http.server.BaseHTTPRequestHandler` for non-blocking concurrent request handling.
- **Dual-Backend Model Routing:** Dynamically probes and routes requests across local LLM inference engines:
  - **Ollama:** `/api/tags`, `/api/chat`, `/api/generate`, `/api/show`
  - **OpenAI / `llama.cpp` (`llama-server`):** `/v1/models`, `/v1/chat/completions`
- **Vision-Safety Model Verification:** Pre-validates vision support via model capabilities and metadata before sending images, preventing text-only models from silently ignoring visual layout inputs and hallucinating content.
- **Daemon Lifecycle Management:** Auto-spawned and health-monitored silently by LibreOffice via `daemon_manager.py`, or launched manually as a standalone service.

---

## Workspace Structure

```
Aethel/backend/
├── actions.py           # Universal Action Registry for Writer & Calc document manipulation
├── client_bridge.py     # Zero-dependency light-client bridge for LibreOffice UNO and scripts
├── config.py            # Global configuration parameters, port defaults, and timeouts
├── daemon_manager.py    # Cross-platform background daemon launcher & health-check supervisor
├── dna_personas.py      # Native DNA Persona profiles (Creative, Technical, Executive, Legal, etc.)
├── memory.py            # DNA Long-Term memory engine & rolling context queue
├── rag.py               # Keyword RAG segmentation & document chunking engine
├── requirements.txt     # Standard library documentation (zero pip dependencies required)
├── run_server.py        # Standalone server launcher CLI script
├── server.py            # Core ThreadingHTTPServer daemon & endpoint dispatcher
└── test_suite.py        # Comprehensive test suite covering actions, routing, and endpoints
```

---

## Server Execution

### 1. Automatic Silent Launch (LibreOffice Integration)
When opening a document or activating the Aethel Sidebar in LibreOffice, `daemon_manager.py` automatically checks for a running instance on `127.0.0.1:8000`. If offline, it spawns the daemon silently in the background and verifies readiness via `/api/v2/health`.

### 2. Manual Standalone Launch
You can run the backend service directly from any terminal:

```bash
python run_server.py
```

Optional flags:
```bash
python run_server.py --host 127.0.0.1 --port 8000
```

---

## API Endpoints

### Core Service Endpoints

- **`POST /api/v2/chat`**
  - Unified multi-modal generation endpoint supporting text instructions, document text buffers, and base64 screenshots.
  - Automatically handles persona grounding, keyword RAG extraction, and tool action parsing.

- **`POST /api/clone_layout` (or `/api/v2/clone_layout`)**
  - Vision-to-document layout deconstruction engine.
  - Extracts visible structure, multi-column tables, colors, and formatting from an image or screenshot into executable LibreOffice Writer/Calc tool actions.
  - Enforces vision-model safety checks (`/api/show`, `capabilities`, `model_info`) to block text-only models before execution.

- **`POST /api/v2/vision/parse`**
  - Converts visual layout elements into structured Markdown representation.

- **`POST /api/v2/telemetry`**
  - Ingests client execution metrics, action latency, and success/failure signals.

### Diagnostic & Inspection Endpoints

- **`GET /api/v2/health`**
  - Returns daemon status, process uptime, active port, memory metrics, and model backend connectivity.

- **`GET /api/v2/models`**
  - Enumerates all locally discovered LLM models with detected vision support flags and active backend flavor (`ollama` or `openai`).

- **`GET /api/v2/personas`**
  - Lists registered DNA Persona profiles, descriptions, and system prompts.

- **`GET /api/v2/memory/{session_id}`**
  - Inspects active rolling conversational context and persistent checkpoints for a session.

- **`DELETE /api/v2/memory/{session_id}`**
  - Clears conversational context and resets session memory ("Clear Brain").
