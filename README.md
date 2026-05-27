# AI Personal Assistant — Python Web App

A conversational AI assistant built with **Python**, **Flask**, and **Google Gemini 2.5 Flash**.  
It rebuilt as a web application using the Google Generative AI Python SDK's native function-calling support.

---

## Screenshots

|                       Welcome Screen                       |                   Thinking State                   |                        Response                         |
| :--------------------------------------------------------: | :------------------------------------------------: | :-----------------------------------------------------: |
| ![Welcome screen with capability cards](screenshots/1.png) | ![Assistant thinking indicator](screenshots/2.png) | ![Assistant response for Tokyo time](screenshots/3.png) |

---

## Features

| Skill          | What it can do                                                                                    |
| -------------- | ------------------------------------------------------------------------------------------------- |
| ⏰ **Time**    | Current time in any city or timezone · Time difference between two locations                      |
| 🌤️ **Weather** | Live conditions (temperature, humidity, wind) · 5-day forecasts via Open-Meteo                    |
| 🧮 **Math**    | Arithmetic expressions · Percentage calculations · Unit conversions (length, weight, temperature) |

**No weather API key required** — the app uses the free [Open-Meteo API](https://open-meteo.com/).  
Only a **Gemini API key** (free from Google AI Studio) is needed.

---

## Project Structure

```
ai-personal-assistant/
│
├── app.py                      # Flask entry point — routes & session management
├── config.py                   # Configuration — reads from .env
├── requirements.txt            # Python dependencies
├── .env.example                # Environment variable template
├── .gitignore
│
├── agent/
│   ├── __init__.py
│   └── assistant_agent.py      # AssistantAgent — Gemini model + tool-calling loop
│
├── services/
│   ├── __init__.py
│   ├── time_service.py         # get_current_time(), get_time_difference()
│   ├── weather_service.py      # get_current_weather(), get_forecast()
│   └── math_service.py         # calculate(), percentage_of(), convert_unit()
│
└── templates/
    └── index.html              # Chat UI — single-page, no framework required
```

Each skill lives in its own `services/` file. Adding a new skill means creating a new service file, defining a `FunctionDeclaration` in `agent/assistant_agent.py`, and adding the function to the dispatch table — nothing else needs to change.

---

## Architecture

```
Browser (index.html)
       │  POST /api/chat  { message }
       ▼
   app.py  (Flask)
       │  agent.send_message(text)
       ▼
AssistantAgent  (agent/assistant_agent.py)
       │  1. Send message + tool schemas to Gemini
       │  2. Gemini returns a function_call
       │  3. Dispatch to service function
       │  4. Send tool result back to Gemini
       │  5. Repeat until Gemini returns plain text
       ▼
  time_service  /  weather_service  /  math_service
       │
       ▼ (weather only)
  Open-Meteo API  (free, no key)
```

The agent drives the tool-calling loop **manually** — no automatic function calling — so every invocation is logged and fully observable. Up to 5 tool rounds per message guard against infinite loops.

---

## Quick Start

### 1. Clone & create a virtual environment

```bash
git clone <your-repo-url>
cd ai-personal-assistant

python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure environment variables

```bash
cp .env.example .env
```

Open `.env` and fill in your values:

```env
GEMINI_API_KEY=your_gemini_api_key_here
FLASK_SECRET_KEY=some_long_random_string
FLASK_DEBUG=false
```

Get a free Gemini API key at [aistudio.google.com/app/apikey](https://aistudio.google.com/app/apikey).

### 4. Run the app

```bash
python3 app.py
```

Open your browser at `http://localhost:5000`.

---

## Example Queries

| Category | Query                                         |
| -------- | --------------------------------------------- |
| Time     | `What time is it in Tokyo?`                   |
| Time     | `Time difference between New York and London` |
| Weather  | `What's the weather in Mumbai?`               |
| Weather  | `Give me a 5-day forecast for Sydney`         |
| Math     | `What is 15% of 240?`                         |
| Math     | `Convert 10 km to miles`                      |
| Math     | `sqrt(144) + 3^2`                             |

---

## Configuration Reference

| Variable           | Required | Default        | Description                                    |
| ------------------ | -------- | -------------- | ---------------------------------------------- |
| `GEMINI_API_KEY`   | Yes      | —              | Google Generative AI API key                   |
| `FLASK_SECRET_KEY` | No       | `dev-secret-…` | Session signing key — **change in production** |
| `FLASK_DEBUG`      | No       | `false`        | Enable Flask debug mode                        |

---

## API Endpoints

| Method | Path          | Description                                           |
| ------ | ------------- | ----------------------------------------------------- |
| `GET`  | `/`           | Chat UI                                               |
| `POST` | `/api/chat`   | Send `{ "message": "…" }`, returns `{ "reply": "…" }` |
| `POST` | `/api/reset`  | Clear the current session's conversation history      |
| `GET`  | `/api/health` | Liveness probe — returns `{ "status": "ok" }`         |

---

## Dependencies

| Package               | Purpose                             |
| --------------------- | ----------------------------------- |
| `flask`               | Web framework                       |
| `google-generativeai` | Gemini model + function-calling SDK |
| `python-dotenv`       | Load `.env` into environment        |
| `requests`            | HTTP calls to Open-Meteo            |
| `pytz`                | Timezone utilities                  |

---

## Credits

- Weather data by [Open-Meteo](https://open-meteo.com/) (free, no API key)
- LLM by [Google Gemini](https://deepmind.google/technologies/gemini/)
