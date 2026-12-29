import json
import os
from backend.config import settings
from backend.pipeline_config import PipelineConfig

try:
    from anthropic import Anthropic
    HAS_ANTHROPIC = True
except ImportError:
    HAS_ANTHROPIC = False


def _call_llm(client, messages: list) -> tuple:
    """Call the model. Returns (text of the answer, stop_reason). Skips thinking blocks."""
    message = client.messages.create(
        model=PipelineConfig.LLM_MODEL,
        max_tokens=PipelineConfig.LLM_MAX_TOKENS,
        extra_body={"temperature": PipelineConfig.LLM_TEMPERATURE},
        messages=messages,
    )
    text = "".join(
        block.text for block in message.content if getattr(block, "type", None) == "text"
    )
    stop_reason = getattr(message, "stop_reason", None)
    if not text:
        raise ValueError("❌ LLM response contained no text block")
    print(f"✅ LLM Response received ({len(text)} chars, stop_reason={stop_reason})")
    return text, stop_reason


def _parse_json_reply(text: str) -> dict:
    """Parse the model's reply as JSON, tolerating code fences or stray text around the object."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`").strip()
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:].strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start, end = cleaned.find("{"), cleaned.rfind("}")
        if start != -1 and end > start:
            return json.loads(cleaned[start:end + 1])
        raise


def parse_document_with_llm(document_text: str, prompt: str, csv_schema: dict = None) -> dict:
    """Parse document using Anthropic Claude API via OpenRouter.

    Raises exceptions if:
    - API key is not configured
    - Anthropic API call fails
    - Response cannot be parsed as JSON
    """
    # Get API key from environment (loaded by env_loader from .env)
    api_key = os.getenv("ANTHROPIC_AUTH_TOKEN", "")
    base_url = os.getenv("ANTHROPIC_BASE_URL", "https://openrouter.ai/api")

    if not api_key:
        raise ValueError(
            "❌ API Key Not Found\n"
            "Set ANTHROPIC_AUTH_TOKEN in .env file with your OpenRouter key (sk-or-...)"
        )

    if not HAS_ANTHROPIC:
        raise RuntimeError(
            "❌ Anthropic SDK Not Installed\n"
            "Install with: pip install anthropic\n"
            "Or: pip install -r requirements.txt"
        )

    try:
        client = Anthropic(
            api_key=api_key,
            base_url=base_url
        )
        print(f"📡 Calling Anthropic Claude API via OpenRouter...")
        print(f"   Base URL: {base_url}")
        print(f"   Model: {PipelineConfig.LLM_MODEL}")

        json_rule = (
            "\n\nOUTPUT FORMAT (MANDATORY): Your entire reply must be one valid JSON object. "
            "Start with '{' and end with '}'. No text before or after it, no markdown, no backticks, "
            "no comments. Use double quotes for all keys and strings, and no trailing commas. "
            "Keep every string value short: summarise 'extracted_terms' in under 150 words and never "
            "copy long passages from the document into the JSON."
        )
        messages = [{"role": "user", "content": f"{prompt}{json_rule}\n\n---\nDocument:\n{document_text}"}]

        response_text, stop_reason = _call_llm(client, messages)
        try:
            result = _parse_json_reply(response_text)
        except json.JSONDecodeError as first_error:
            if stop_reason == "max_tokens":
                # Cut off by the token limit: a repair request would be cut off the same way
                raise ValueError(
                    "❌ LLM reply was cut off before the JSON finished (token limit reached).\n"
                    f"Raise LLM_MAX_TOKENS in .env (current: {PipelineConfig.LLM_MAX_TOKENS}) and try again."
                )
            print(f"⚠️ Reply was not valid JSON ({first_error}); asking the LLM to repair it")
            messages.append({"role": "assistant", "content": response_text})
            messages.append({
                "role": "user",
                "content": (
                    "Your reply was not valid JSON. Return ONLY the corrected JSON object now, "
                    "starting with '{' and ending with '}'. No other text."
                ),
            })
            response_text, stop_reason = _call_llm(client, messages)
            result = _parse_json_reply(response_text)

        print(f"✅ JSON parsed successfully")
        return result

    except json.JSONDecodeError as e:
        raise ValueError(
            f"❌ LLM Response is not valid JSON\n"
            f"Error: {str(e)}\n"
            f"Response received: {response_text[:500]}..."
        )
    except Exception as e:
        error_type = type(e).__name__
        error_msg = str(e)
        raise RuntimeError(
            f"❌ LLM API Error ({error_type})\n"
            f"Message: {error_msg}\n"
            f"Check:\n"
            f"  - API key is valid (sk-or-...)\n"
            f"  - Base URL is correct (https://openrouter.ai/api)\n"
            f"  - Model name is correct (anthropic/claude-haiku-4.5)\n"
            f"  - Network connectivity\n"
            f"  - Account has sufficient credits at openrouter.ai"
        )
