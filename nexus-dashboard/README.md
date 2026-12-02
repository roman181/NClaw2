# NEXUS AI Command Center

Mobile-first local AI dashboard for the NClaw2 project. Black/neon-green cyberpunk interface, designed for Android + Termux and desktop browsers.

## Current modules

- **Local models:** Connects to Ollama, lists installed models, and requests model downloads. Ollama models commonly use GGUF internally. For direct .gguf file loading, install a compatible llama.cpp runtime/server separately.
- **NEXUS chat:** Sends prompts to a selected local Ollama model.
- **Agent task planning:** Sends a task to the local model and returns a proposed plan. The planner does not automatically make system changes or execute a plan.
- **File intake:** Uploads text-based files into the local uploads/ folder. Supported text formats are copied into knowledge/ for basic keyword search.
- **Knowledge search:** Searches indexed text line-by-line. This is a lightweight local index, not embedding/vector RAG yet.
- **Termux terminal:** Runs a small set of non-shell workspace operations (pwd, ls, cat, mkdir, echo, date, whoami, uname). Python, pip, arbitrary git commands and shell execution are not exposed. Paths are resolved and confined to workspace/.
- **API/provider settings:** Stores local provider keys in nexus.local.json with file permissions restricted to the current Termux user. Empty key fields preserve saved keys. Ollama URL is restricted to loopback.
- **Update check:** Queries the latest commit for the checked-out Git branch (or NEXUS_UPDATE_BRANCH). It does not silently overwrite local changes.
- **Install menu / scripts:** Termux setup and local start scripts.

## Install on Android (Termux)

Clone the repository (or download it) and enter the dashboard folder:

    pkg update -y
    pkg install git python -y
    git clone https://github.com/roman181/NClaw2.git
    cd NClaw2/nexus-dashboard
    chmod +x install_termux.sh start_termux.sh update_termux.sh
    ./install_termux.sh
    ./start_termux.sh

Open these local addresses in your Android browser:

- Dashboard: http://127.0.0.1:8080
- Local bridge: http://127.0.0.1:8765/api/health

The start script launches the dashboard and local bridge. Stop with Ctrl+C. To update safely, run ./update_termux.sh; it refuses to pull when tracked local changes are present and uses a fast-forward-only update.

## Ollama

Install and start Ollama separately, then make sure it listens on 127.0.0.1:11434. The bridge calls Ollama server-side, so the browser does not need direct cross-origin access to Ollama.

Example model pull in Ollama:

    ollama pull qwen2.5:3b

Use the dashboard's Model page to list and pull additional models. Large models can consume substantial storage, memory, battery and data. Check model requirements before downloading.

## Terminal safety

The bridge binds to loopback only (127.0.0.1). Its terminal accepts only an explicit allowlist of commands and runs them in the dashboard's workspace/ directory. This is a practical local development terminal, not a full unrestricted shell. Never change the bind address to 0.0.0.0 or expose port 8765 to the internet without adding authentication and stronger isolation.

Allowed workspace operations are pwd, ls, cat (relative workspace files only, max 100 KB), mkdir, echo, date, whoami, and uname. There is no arbitrary shell, Python, pip, or Git command execution. The bridge still runs as the Termux user, so keep the device's Termux environment protected.

## API endpoints

The local bridge exposes:

- GET /api/health
- GET /api/models
- GET /api/config (API-key values are masked)
- GET /api/knowledge
- GET /api/update
- POST /api/config
- POST /api/model/pull
- POST /api/chat
- POST /api/agent/task
- POST /api/upload
- POST /api/knowledge/search
- POST /api/terminal

## Scope and next integration points

This is a working local dashboard/bridge foundation, not a finished autonomous operating system. Full task execution with approval gates, embedding-based RAG, direct llama.cpp GGUF management, provider-specific cloud adapters, background service supervision, and authenticated remote access are separate integrations. Agent task planning is intentionally read-only at this stage.

## Security notes

- Do not commit nexus.local.json, provider API keys, private files, or model weights.
- Do not expose Ollama or the bridge publicly.
- Local API keys are stored in a device-local config file. Anyone with access to your unlocked Termux account can potentially read them.
- Uploads and indexed documents remain in the local dashboard folders unless you manually sync them.


## Model institution directory

The dashboard now loads `model_institutions.json`, a searchable directory of model families and their attributed institutions. Each entry contains:

- model family / common model-name prefixes
- institution or research organization
- country or collaboration scope
- headquarters / organization location (where applicable)
- official organization website

Installed Ollama models are matched against family prefixes and display the institution and official website. A model that cannot be confidently matched is labelled "Institution nicht automatisch erkannt" rather than assigned a guessed creator. Community fine-tunes may have a different publisher than their base model; inspect the original model card for exact lineage.

The catalog is a maintained starter directory, not an exhaustive registry of every checkpoint or fine-tune. It intentionally distinguishes model creators from serving/distribution platforms such as Ollama, Hugging Face, LM Studio, and API gateways.

Background model-family reference: [LLM model families](https://llminfo.org/families). Institution names and links in the catalog point to official organization/model sites where available, including OpenAI, Anthropic, Google DeepMind, Meta AI, Alibaba Qwen, DeepSeek, Mistral AI, Microsoft AI, NVIDIA, IBM, Cohere, TII, Z.ai, Moonshot AI, Tencent, Baidu, ByteDance, MiniMax, Xiaomi, AI21, AllenAI, EleutherAI, Hugging Face, Stability AI, Black Forest Labs, OpenBMB, Apple Machine Learning Research, Databricks, BigScience, RWKV, Nous Research, Shanghai AI Laboratory, EuroLLM, and xAI.
