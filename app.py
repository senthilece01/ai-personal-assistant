"""
Flask web application — entry point.

Routes
------
GET  /               → Chat UI (index.html)
POST /api/chat       → Send a message; returns JSON {reply, error}
POST /api/reset      → Clear the current session's conversation history
GET  /api/health     → Simple liveness probe
"""

from __future__ import annotations

import logging

from flask import Flask, jsonify, render_template, request, session

from agent.assistant_agent import AssistantAgent
from config import config

logging.basicConfig(
    level=logging.DEBUG if config.DEBUG else logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
)
log = logging.getLogger(__name__)

app = Flask(__name__)
app.secret_key = config.FLASK_SECRET_KEY

# Agents are stored in a server-side dict keyed by session ID.
# The Flask session only stores the string session ID (JSON-serializable).
_agents: dict[str, AssistantAgent] = {}
_SESSION_KEY = "session_id"


def _get_agent() -> AssistantAgent:
    """Return (or lazily create) the AssistantAgent for the current session."""
    import uuid
    if _SESSION_KEY not in session:
        session[_SESSION_KEY] = str(uuid.uuid4())
    sid = session[_SESSION_KEY]
    if sid not in _agents:
        _agents[sid] = AssistantAgent()
    return _agents[sid]


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/")
def index():
    return render_template("index.html")


@app.post("/api/chat")
def chat():
    payload = request.get_json(silent=True) or {}
    user_message: str = (payload.get("message") or "").strip()

    if not user_message:
        return jsonify({"error": "Message cannot be empty."}), 400

    try:
        agent = _get_agent()
        reply = agent.send_message(user_message)
        return jsonify({"reply": reply})
    except Exception as exc:
        log.exception("Error processing message")
        return jsonify({"error": f"Something went wrong: {exc}"}), 500


@app.post("/api/reset")
def reset():
    sid = session.get(_SESSION_KEY)
    if sid and sid in _agents:
        _agents[sid].reset()
    return jsonify({"status": "ok", "message": "Conversation reset."})


@app.get("/api/health")
def health():
    return jsonify({"status": "ok"})


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    app.run(debug=config.DEBUG, host="0.0.0.0", port=8080)
