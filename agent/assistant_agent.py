"""
Assistant Agent — wires all service tools into a single Gemini model.

Architecture
------------
Uses the new `google.genai` SDK (v2+).  Each service function is described
as a tool declaration and passed to the model at chat-creation time.

The agent:
  1. Receives the user's message.
  2. Sends it to Gemini along with the tool definitions.
  3. If Gemini decides to call a tool, dispatches to the correct service.
  4. Feeds the tool result back to Gemini.
  5. Returns the final natural-language text response.

This loop repeats until Gemini stops requesting tools (max 5 rounds as a
safety guard against infinite loops).
"""

from __future__ import annotations

import json
import logging
from typing import Any

from google import genai
from google.genai import types

from config import config
from services import math_service, time_service, weather_service

log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Tool schema definitions
# ---------------------------------------------------------------------------

_TIME_TOOLS = types.Tool(function_declarations=[
    types.FunctionDeclaration(
        name="get_current_time",
        description="Get the current local time and date for a city or timezone.",
        parameters=types.Schema(
            type="OBJECT",
            properties={
                "location": types.Schema(
                    type="STRING",
                    description="City name (e.g. 'Tokyo') or IANA timezone (e.g. 'Asia/Tokyo').",
                ),
            },
            required=["location"],
        ),
    ),
    types.FunctionDeclaration(
        name="get_time_difference",
        description="Calculate the time difference (in hours) between two cities or timezones.",
        parameters=types.Schema(
            type="OBJECT",
            properties={
                "location_a": types.Schema(
                    type="STRING",
                    description="First city or IANA timezone.",
                ),
                "location_b": types.Schema(
                    type="STRING",
                    description="Second city or IANA timezone.",
                ),
            },
            required=["location_a", "location_b"],
        ),
    ),
])

_WEATHER_TOOLS = types.Tool(function_declarations=[
    types.FunctionDeclaration(
        name="get_current_weather",
        description="Fetch current weather conditions (temperature, humidity, wind) for a city.",
        parameters=types.Schema(
            type="OBJECT",
            properties={
                "city": types.Schema(
                    type="STRING",
                    description="City name, e.g. 'London' or 'Mumbai'.",
                ),
            },
            required=["city"],
        ),
    ),
    types.FunctionDeclaration(
        name="get_forecast",
        description="Get a multi-day weather forecast for a city (up to 7 days).",
        parameters=types.Schema(
            type="OBJECT",
            properties={
                "city": types.Schema(
                    type="STRING",
                    description="City name.",
                ),
                "days": types.Schema(
                    type="INTEGER",
                    description="Number of forecast days (1–7). Defaults to 5.",
                ),
            },
            required=["city"],
        ),
    ),
])

_MATH_TOOLS = types.Tool(function_declarations=[
    types.FunctionDeclaration(
        name="calculate",
        description=(
            "Evaluate an arithmetic expression. Supports +, -, *, /, ** (power), "
            "%, parentheses, and math functions like sqrt(), sin(), cos(), log()."
        ),
        parameters=types.Schema(
            type="OBJECT",
            properties={
                "expression": types.Schema(
                    type="STRING",
                    description="Arithmetic expression string, e.g. '(3 + 4) * 2' or 'sqrt(144)'.",
                ),
            },
            required=["expression"],
        ),
    ),
    types.FunctionDeclaration(
        name="percentage_of",
        description="Calculate what X percent of a given value is.",
        parameters=types.Schema(
            type="OBJECT",
            properties={
                "value":   types.Schema(type="NUMBER", description="The base number."),
                "percent": types.Schema(type="NUMBER", description="The percentage to calculate."),
            },
            required=["value", "percent"],
        ),
    ),
    types.FunctionDeclaration(
        name="convert_unit",
        description=(
            "Convert a value between units. Supports length (mm, cm, m, km, inch, foot, mile), "
            "weight (mg, g, kg, lb, oz), and temperature (Celsius, Fahrenheit, Kelvin)."
        ),
        parameters=types.Schema(
            type="OBJECT",
            properties={
                "value":     types.Schema(type="NUMBER", description="The numeric value to convert."),
                "from_unit": types.Schema(type="STRING", description="Source unit name."),
                "to_unit":   types.Schema(type="STRING", description="Target unit name."),
            },
            required=["value", "from_unit", "to_unit"],
        ),
    ),
])

ALL_TOOLS = [_TIME_TOOLS, _WEATHER_TOOLS, _MATH_TOOLS]


# ---------------------------------------------------------------------------
# Dispatch table — maps function name → callable
# ---------------------------------------------------------------------------

_DISPATCH: dict[str, Any] = {
    "get_current_time":    time_service.get_current_time,
    "get_time_difference": time_service.get_time_difference,
    "get_current_weather": weather_service.get_current_weather,
    "get_forecast":        weather_service.get_forecast,
    "calculate":           math_service.calculate,
    "percentage_of":       math_service.percentage_of,
    "convert_unit":        math_service.convert_unit,
}


# ---------------------------------------------------------------------------
# System instruction
# ---------------------------------------------------------------------------

_SYSTEM_INSTRUCTION = """
You are a helpful, friendly AI Personal Assistant with three specialist skills:

1. **Time** — current time in any city, timezone conversions, time differences.
2. **Weather** — live weather conditions and multi-day forecasts worldwide.
3. **Math** — arithmetic, percentages, and unit conversions.

Guidelines:
- Always use the provided tools when answering time, weather, or math questions.
- Present results in a clear, conversational format. Use emojis sparingly to enhance readability.
- If a tool returns an error, apologise and explain the issue simply.
- For questions outside your three skills, politely explain what you *can* help with.
- Be concise — no unnecessary waffle.
""".strip()


# ---------------------------------------------------------------------------
# Agent class
# ---------------------------------------------------------------------------

class AssistantAgent:
    """
    Stateless wrapper around a Gemini chat session.

    Each instance maintains its own conversation history so that the model
    can follow up on previous turns.  Create one instance per browser session.
    """

    _MAX_TOOL_ROUNDS = 5  # guard against runaway function-call loops

    def __init__(self) -> None:
        self._client = genai.Client(api_key=config.GEMINI_API_KEY)
        self._history: list[types.Content] = []

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    def send_message(self, user_message: str) -> str:
        """
        Send *user_message* to the agent and return the text response.

        The method drives the tool-calling loop manually so that every
        function invocation is dispatched to the appropriate service and
        the result is fed back to Gemini.
        """
        self._history.append(
            types.Content(role="user", parts=[types.Part(text=user_message)])
        )

        generate_config = types.GenerateContentConfig(
            tools=ALL_TOOLS,
            system_instruction=_SYSTEM_INSTRUCTION,
        )

        for _ in range(self._MAX_TOOL_ROUNDS):
            response = self._client.models.generate_content(
                model=config.GEMINI_MODEL,
                contents=self._history,
                config=generate_config,
            )

            candidate = response.candidates[0]

            # Collect all function calls from this response.
            function_calls = [
                part.function_call
                for part in candidate.content.parts
                if part.function_call is not None and part.function_call.name
            ]

            if not function_calls:
                # No tool calls — store model response and return text.
                self._history.append(candidate.content)
                break

            # Store model's tool-call turn in history.
            self._history.append(candidate.content)

            # Execute every requested tool and collect the results.
            tool_response_parts = []
            for call in function_calls:
                result_dict = self._dispatch_tool(call.name, dict(call.args))
                tool_response_parts.append(
                    types.Part(
                        function_response=types.FunctionResponse(
                            name=call.name,
                            response={"result": json.dumps(result_dict)},
                        )
                    )
                )
                log.debug("Tool %s called with %s → %s", call.name, dict(call.args), result_dict)

            # Add tool results to history as a user turn.
            self._history.append(
                types.Content(role="user", parts=tool_response_parts)
            )

        return self._extract_text(response)

    def reset(self) -> None:
        """Start a fresh conversation (clears history)."""
        self._history = []

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _dispatch_tool(self, name: str, args: dict) -> dict:
        """Call the service function matching *name* and return its result."""
        func = _DISPATCH.get(name)
        if func is None:
            return {"error": f"Unknown tool: '{name}'"}
        try:
            return func(**args)
        except Exception as exc:
            log.exception("Tool '%s' raised an unexpected error", name)
            return {"error": str(exc)}

    @staticmethod
    def _extract_text(response) -> str:
        """Pull the plain-text content from a Gemini response object."""
        try:
            return response.text
        except (AttributeError, ValueError):
            parts = response.candidates[0].content.parts
            return " ".join(p.text for p in parts if hasattr(p, "text"))
