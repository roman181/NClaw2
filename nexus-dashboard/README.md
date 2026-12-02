# NEXUS AI Command Center

Mobile-first cyberpunk AI dashboard for the NClaw2 project.

## Dashboard

Open `index.html` in a browser or serve this folder locally:

```bash
python -m http.server 8080
```

Then visit `http://127.0.0.1:8080`.

## Features

- Neon green / black responsive dashboard
- Model and agent launcher tiles
- Ollama connection and model-list integration (requires a running Ollama server and compatible CORS settings)
- Workspace/project list saved in browser localStorage
- Notes saved locally in browser localStorage
- File selection preview
- Safe demo terminal (does not execute OS shell commands)
- System information page

## Scope

This is a web UI prototype. Provider tiles are launch placeholders until integrations and credentials are configured. Native GGUF runtime management, shell execution, RAG indexing, and full agent orchestration require backend/native services.

## Safety

Do not expose an unauthenticated Ollama server to the public internet. Configure firewall and access controls before enabling network access.