# RevRag – Real-Time Voice Agent (LiveKit)

A real-time voice agent that joins a LiveKit room, listens to the user, and replies with **"You said: \<text\>"** — all over audio, with no overlap and automatic silence reminders.

---

## Overview

| Layer | Technology |
|---|---|
| Room / transport | [LiveKit](https://livekit.io) (WebRTC) |
| Agent framework | [livekit-agents](https://docs.livekit.io/agents/) v1.x |
| Voice Activity Detection | Silero VAD (`livekit-plugins-silero`) |
| Speech-to-Text | Azure Cognitive Services Speech (`livekit-plugins-azure`) |
| Language Model | Azure OpenAI – model-router deployment (`livekit-plugins-openai`) |
| Text-to-Speech | Azure Cognitive Services Speech – `en-US-JennyNeural` |

---

## Features

### STT → Response → TTS
1. User speaks → Azure Speech STT transcribes audio in real time.
2. Azure OpenAI echoes: **"You said: \<verbatim text\>"**.
3. Azure Speech TTS synthesises the reply and publishes it back to the room.

### No Overlap (Barge-in / Interruption)

`AgentSession` is configured with:

| Parameter | Value | Effect |
|---|---|---|
| `allow_interruptions` | `True` | Agent speech is cancelled the instant VAD detects user voice |
| `min_interruption_duration` | `0.5 s` | User must sustain voice for ≥ 0.5 s to trigger (avoids noise false-positives) |
| `min_interruption_words` | `0` | Interruption fires on VAD energy alone — no STT words needed |

**How it works:**

```
User starts speaking
        │
        ▼
  Silero VAD detects voice energy
        │
        ▼
  AgentSession cancels TTS stream immediately
        │
        ▼
  Agent waits for utterance to end (VAD silence)
        │
        ▼
  STT → LLM → TTS pipeline runs for the new utterance
```

The agent and user are **never speaking simultaneously**.

### Silence Handling

A background coroutine polls every 5 seconds. If no user speech is detected for **20 seconds**, the agent plays:

> *"I'm still here whenever you're ready to speak."*

The timer resets after each reminder — audio is never looped or continuously published.

---

## Requirements

- Python 3.10+
- [LiveKit Cloud](https://cloud.livekit.io) account (free tier)
- Azure Cognitive Services resource with **Speech** and **OpenAI** enabled

---

## Setup

### 1. Clone the repository

```bash
git clone https://github.com/YOUR_USERNAME/revrag-voice-agent.git
cd revrag-voice-agent
```

### 2. Create and activate a virtual environment

```bash
python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

```bash
cp .env.example .env
```

Edit `.env` with your credentials (see table below).

### 5. Download the Silero VAD model

```bash
python agent.py download-files
```

---

## How to Run

```bash
python agent.py start
```

The worker connects to your LiveKit server and waits for a room to be created.

### Test with LiveKit Agents Playground

Go to [https://agents-playground.livekit.io](https://agents-playground.livekit.io), enter your LiveKit URL, API key, and secret, then connect. The agent will greet you and echo everything you say.

---

## Environment Variables

| Variable | Required | Description |
|---|---|---|
| `LIVEKIT_URL` | ✅ | WebSocket URL, e.g. `wss://your-project.livekit.cloud` |
| `LIVEKIT_API_KEY` | ✅ | LiveKit project API key |
| `LIVEKIT_API_SECRET` | ✅ | LiveKit project API secret |
| `AZURE_OPENAI_ENDPOINT` | ✅ | Azure OpenAI endpoint URL |
| `AZURE_OPENAI_API_KEY` | ✅ | Azure OpenAI API key |
| `AZURE_OPENAI_DEPLOYMENT` | ✅ | Deployment name, e.g. `model-router` |
| `AZURE_OPENAI_API_VERSION` | ✅ | API version, e.g. `2025-01-01-preview` |
| `AZURE_SPEECH_KEY` | ✅ | Azure Cognitive Services key (used for STT + TTS) |
| `AZURE_SPEECH_REGION` | ✅ | Azure region, e.g. `eastus2` |

---

## Deploy to Railway (Cloud)

Railway runs the agent as a persistent background worker connected to LiveKit Cloud — no HTTP port needed.

### Steps

1. **Push your repo to GitHub** (already done if you followed the setup above).

2. Go to [railway.app](https://railway.app) and sign in with GitHub.

3. Click **New Project → Deploy from GitHub repo** → select `revrag-voice-agent`.

4. Railway detects the `Dockerfile` automatically and builds the image.
   > During the build, `python agent.py download-files` pre-fetches the Silero VAD model into the image.

5. In the service panel → **Variables** tab, add all 9 environment variables (same values as your local `.env`):

   | Variable | Value |
   |---|---|
   | `LIVEKIT_URL` | `wss://your-project.livekit.cloud` |
   | `LIVEKIT_API_KEY` | your key |
   | `LIVEKIT_API_SECRET` | your secret |
   | `AZURE_OPENAI_ENDPOINT` | your endpoint |
   | `AZURE_OPENAI_API_KEY` | your key |
   | `AZURE_OPENAI_DEPLOYMENT` | `model-router` |
   | `AZURE_OPENAI_API_VERSION` | `2025-01-01-preview` |
   | `AZURE_SPEECH_KEY` | your key |
   | `AZURE_SPEECH_REGION` | `eastus2` |

6. Click **Deploy**. Railway builds the Docker image and starts the agent.

7. Check the **Logs** tab — you should see:
   ```
   Starting worker...  connected to wss://your-project.livekit.cloud
   ```

> **Note**: Railway may warn "No port detected" — that is expected. This agent connects *outbound* to LiveKit and does not expose any HTTP port.

---

## Project Structure

```
revrag-voice-agent/
├── agent.py           # All agent logic
├── Dockerfile         # Container image for cloud deployment
├── .dockerignore
├── requirements.txt   # Python dependencies
├── .env.example       # Environment variable template
├── .gitignore
└── README.md
```

---

## SDK Used

- **[livekit-agents](https://github.com/livekit/agents)** v1.x — Python agent framework
- **[livekit-plugins-openai](https://github.com/livekit/agents/tree/main/livekit-plugins/livekit-plugins-openai)** — Azure OpenAI LLM
- **[livekit-plugins-azure](https://github.com/livekit/agents/tree/main/livekit-plugins/livekit-plugins-azure)** — Azure Speech STT + TTS
- **[livekit-plugins-silero](https://github.com/livekit/agents/tree/main/livekit-plugins/livekit-plugins-silero)** — Silero VAD

---

## External Services

| Service | Purpose | Free tier |
|---|---|---|
| [LiveKit Cloud](https://cloud.livekit.io) | Room server, audio routing | ✅ Yes |
| [Azure Cognitive Services](https://azure.microsoft.com/en-us/products/cognitive-services) | Speech STT + TTS + OpenAI LLM | Pay-per-use |

---

## Known Limitations

- **Single participant**: Targets the first participant to join; multiple participants are not independently handled.
- **Language**: STT supports many languages; the LLM echo prompt is English-only.
- **Latency**: STT → LLM → TTS round-trip takes ~1–2 s depending on network and Azure response time.
- **Silence timer precision**: Polls every 5 s, so the reminder may fire up to 5 s after the 20 s threshold.
- **No conversation history**: Each utterance is independent; the agent does not maintain context across turns.
