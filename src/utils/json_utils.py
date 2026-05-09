import json
import re
from typing import Any


def _try_parse_json(text: str) -> Any:
    return json.loads(text.strip())


def _extract_fenced_json(text: str) -> str | None:
    """Return JSON-like content inside Markdown code fences if present."""
    json_block = re.search(r"```json\s*(.*?)```", text, re.DOTALL | re.IGNORECASE)
    if json_block:
        return json_block.group(1).strip()

    generic_block = re.search(r"```\s*(.*?)```", text, re.DOTALL)
    if generic_block:
        return generic_block.group(1).strip()

    return None


def _extract_balanced_json(text: str) -> str | None:
    """Extract the first balanced JSON object or array from mixed text."""
    start_positions = [position for position in (text.find("["), text.find("{")) if position != -1]
    if not start_positions:
        return None

    start = min(start_positions)
    opening = text[start]
    closing = "]" if opening == "[" else "}"
    depth = 0
    in_string = False
    escaped = False

    for index in range(start, len(text)):
        char = text[index]

        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue

        if char == '"':
            in_string = True
        elif char == opening:
            depth += 1
        elif char == closing:
            depth -= 1
            if depth == 0:
                return text[start : index + 1].strip()

    return None


def loads_llm_json(raw_text: str) -> Any:
    """Parse JSON from LLM output, including common Markdown-wrapped responses."""
    cleaned_text = raw_text.strip()

    try:
        return _try_parse_json(cleaned_text)
    except json.JSONDecodeError:
        pass

    fenced_text = _extract_fenced_json(cleaned_text)
    if fenced_text is not None:
        try:
            return _try_parse_json(fenced_text)
        except json.JSONDecodeError:
            pass

    balanced_text = _extract_balanced_json(cleaned_text)
    if balanced_text is not None:
        return _try_parse_json(balanced_text)

    raise json.JSONDecodeError("Unable to extract JSON from LLM output", cleaned_text, 0)
