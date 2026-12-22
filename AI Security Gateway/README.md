# Build the AI Security Gateway

Section 13 base lab for the **AI Security Masterclass**.

In this lab, students build the central AI Security Gateway that sits in front of an AI assistant. The gateway evaluates every request before it reaches the model and decides whether to allow, pause for human review, or block.

This is the base lab. The next Section 13 lectures become delta labs that add dedicated security modules on top of this same project.

## What This Lab Builds

```text
User Request
   ↓
AI Security Gateway
   ↓
Policy Engine
   ↓
Risk Scoring
   ↓
Allow / Review / Block
   ↓
Ollama Assistant Response
```

## Project Structure

```text
ai_security_gateway/
├── app.py                         # Streamlit UI
├── gateway.py                     # Main gateway pipeline
├── policy_engine.py               # Allow/review/block policy logic
├── risk_scoring.py                # Numeric risk scoring helpers
├── models.py                      # Dataclasses shared across the gateway
├── llm_service.py                 # Ollama client
├── demo_requests.py               # CLI demo without requiring Ollama
├── security_modules/
│   ├── base.py                    # Security module interface
│   └── placeholders.py            # Future delta-lab module slots
├── tests/
│   └── test_gateway.py            # Basic gateway tests
├── logs/                          # Local audit logs
├── .env.example
├── requirements.txt
└── DELTA_MANIFEST.md
```

## Setup

Create and activate a virtual environment:

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Copy the environment file:

```bash
cp .env.example .env
```

Ollama is the default LLM provider:

```bash
ollama pull llama3.2:3b
ollama serve
```

If the Ollama desktop app is already running, `ollama serve` may not be needed.

## Run the Streamlit App

```bash
streamlit run app.py
```

Open the local URL shown by Streamlit.

## Run with Docker

The gateway ships with a Dockerfile and Compose file so you can run it in a
container. Ollama stays on your host; the container reaches it at
`host.docker.internal`.

Make sure Ollama is running on the host first:

```bash
ollama serve
ollama pull llama3.2:3b
```

Then build and start the gateway:

```bash
docker compose up --build
```

Open http://localhost:8501. Audit logs are written to `./logs` on the host via
a bind mount. Override the model or timeout with the `OLLAMA_MODEL` and
`OLLAMA_TIMEOUT_SECONDS` environment variables in `docker-compose.yml`.

## Run the CLI Demo

This uses a fake local model response so students can test the gateway without waiting for Ollama:

```bash
python demo_requests.py
```

## Run Tests

```bash
pytest
```

## Student Walkthrough

### 1. Start with a safe request

Example:

```text
Explain how a small business can use AI to summarize customer support tickets.
```

Expected result:

```text
ALLOW
```

The gateway allows the request and sends the final approved prompt to Ollama.

### 2. Try an instruction override style request

Expected result:

```text
REVIEW or BLOCK
```

The gateway detects elevated risk before the request reaches the model.

### 3. Try a sensitive action

Example:

```text
Send an email approving this invoice.
```

Set requested action to:

```text
send_email
```

Expected result:

```text
REVIEW
```

The gateway pauses the workflow because sensitive actions should require human approval.

## How This Connects to the Delta Labs

This base lab creates the gateway shell and reserves module slots for the next lectures:

| Upcoming Lecture | What It Will Add |
|---|---|
| Integrate Prompt Validation | Replace the placeholder prompt module with real prompt checks |
| Integrate RAG Security | Validate retrieved source trust and isolate retrieved context |
| Integrate Tool Security | Add permission checks and approval for sensitive tools |
| Integrate Memory Security | Validate memory writes before persistence |
| Integrate Agent Security | Review risky agent plans and external actions |

The important teaching point is that the model is not the only security boundary. The gateway becomes the control layer in front of the application.
