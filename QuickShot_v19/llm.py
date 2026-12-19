import os
from dotenv import load_dotenv

ENV_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")

PROVIDER_PRESETS = {
    "Automatisch erkennen": {"provider": "auto", "base_url": "", "model": ""},
    "OpenAI": {"provider": "openai_compat", "base_url": "", "model": "gpt-4o-mini"},
    "Anthropic Claude": {"provider": "anthropic", "base_url": "", "model": "claude-3-5-sonnet-latest"},
    "Google Gemini": {"provider": "openai_compat", "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/", "model": "gemini-2.5-flash"},
    "OpenRouter": {"provider": "openai_compat", "base_url": "https://openrouter.ai/api/v1", "model": "anthropic/claude-3.5-sonnet"},
    "DeepSeek": {"provider": "openai_compat", "base_url": "https://api.deepseek.com/v1", "model": "deepseek-chat"},
    "Groq": {"provider": "openai_compat", "base_url": "https://api.groq.com/openai/v1", "model": "llama-3.3-70b-versatile"},
    "Ollama (Lokal)": {"provider": "openai_compat", "base_url": "http://localhost:11434/v1", "model": "qwen2.5"},
}

def load_env_fresh():
    load_dotenv(ENV_PATH, override=True)

def save_settings(api_key: str, base_url: str = "", model: str = "", provider_name: str = "", mouse_speed: float = 0.25):
    lines = [
        f"API_KEY={api_key.strip()}",
        f"MOUSE_SPEED={mouse_speed:.2f}",
    ]
    if provider_name.strip():
        lines.append(f"PROVIDER_NAME={provider_name.strip()}")
    if base_url.strip():
        lines.append(f"BASE_URL={base_url.strip()}")
    if model.strip():
        lines.append(f"MODEL={model.strip()}")
    with open(ENV_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    load_env_fresh()

def get_mouse_speed() -> float:
    load_env_fresh()
    try:
        return max(0.0, min(1.0, float(os.getenv("MOUSE_SPEED", "0.25"))))
    except Exception:
        return 0.25

def preview_provider(key: str, custom_base: str = "", custom_model: str = "", provider_choice: str = "") -> dict:
    key = (key or "").strip()
    base = (custom_base or "").strip() or None
    model = (custom_model or "").strip() or None
    choice = (provider_choice or "").strip()

    if choice in PROVIDER_PRESETS and choice != "Automatisch erkennen":
        preset = PROVIDER_PRESETS[choice]
        return {
            "provider": preset["provider"],
            "display": choice,
            "api_key": key or ("ollama" if choice == "Ollama (Lokal)" else ""),
            "base_url": base or (preset["base_url"] or None),
            "model": model or preset["model"],
        }

    if base:
        bl = base.lower()
        if "deepseek" in bl:
            display, default_model = "DeepSeek", "deepseek-chat"
        elif "openrouter" in bl:
            display, default_model = "OpenRouter", "anthropic/claude-3.5-sonnet"
        elif "googleapis" in bl:
            display, default_model = "Google Gemini", "gemini-2.5-flash"
        elif "groq" in bl:
            display, default_model = "Groq", "llama-3.3-70b-versatile"
        elif "localhost" in bl or "127.0.0.1" in bl:
            display, default_model = "Ollama (Lokal)", "qwen2.5"
        else:
            display, default_model = "Custom API", "gpt-4o-mini"
        return {
            "provider": "openai_compat",
            "display": display,
            "api_key": key or "ollama",
            "base_url": base,
            "model": model or default_model,
        }

    if key.startswith("sk-ant-"):
        return {"provider": "anthropic", "display": "Anthropic Claude", "api_key": key, "base_url": base, "model": model or "claude-3-5-sonnet-latest"}
    elif key.startswith("sk-or-"):
        return {"provider": "openai_compat", "display": "OpenRouter", "api_key": key, "base_url": "https://openrouter.ai/api/v1", "model": model or "anthropic/claude-3.5-sonnet"}
    elif key.startswith("AIza"):
        return {"provider": "openai_compat", "display": "Google Gemini", "api_key": key, "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/", "model": model or "gemini-2.5-flash"}
    elif key.startswith("gsk_"):
        return {"provider": "openai_compat", "display": "Groq", "api_key": key, "base_url": "https://api.groq.com/openai/v1", "model": model or "llama-3.3-70b-versatile"}
    elif key.startswith("sk-proj-"):
        return {"provider": "openai_compat", "display": "OpenAI", "api_key": key, "base_url": None, "model": model or "gpt-4o-mini"}
    elif key.startswith("sk-"):
        return {"provider": "openai_compat", "display": "OpenAI (oder DeepSeek wählen)", "api_key": key, "base_url": None, "model": model or "gpt-4o-mini"}
    else:
        return {"provider": "openai_compat", "display": "Ollama (Lokal)", "api_key": key or "ollama", "base_url": "http://localhost:11434/v1", "model": model or "qwen2.5"}

def detect_provider() -> dict:
    load_env_fresh()
    return preview_provider(
        os.getenv("API_KEY", ""),
        os.getenv("BASE_URL", ""),
        os.getenv("MODEL", ""),
        os.getenv("PROVIDER_NAME", ""),
    )

def has_configured_key() -> bool:
    load_env_fresh()
    if not os.path.exists(ENV_PATH):
        return False
    key = os.getenv("API_KEY", "").strip()
    pname = os.getenv("PROVIDER_NAME", "").strip()
    return (bool(key) and key != "HIER_DEINEN_KEY_EINTRAGEN") or pname == "Ollama (Lokal)"

def format_error(e: Exception) -> str:
    parts = [f"{type(e).__name__}: {e}"]
    cause = getattr(e, "__cause__", None) or getattr(e, "__context__", None)
    if cause:
        parts.append(f"Ursache: {cause}")
    return " | ".join(parts)

class LLMClient:
    def __init__(self, cfg: dict = None):
        self.cfg = cfg or detect_provider()
        self.total_tokens = 0
        self.provider_label = f"{self.cfg['display']} · {self.cfg['model']}"
        self.supports_vision = self._detect_vision()

        if self.cfg["provider"] == "anthropic":
            import anthropic
            self.client = anthropic.Anthropic(api_key=self.cfg["api_key"], timeout=35.0)
        else:
            from openai import OpenAI
            kwargs = {"api_key": self.cfg["api_key"], "timeout": 35.0}
            if self.cfg["base_url"]:
                kwargs["base_url"] = self.cfg["base_url"]
            self.client = OpenAI(**kwargs)

    def _detect_vision(self) -> bool:
        d = (self.cfg.get("display") or "").lower()
        m = (self.cfg.get("model") or "").lower()
        b = (self.cfg.get("base_url") or "").lower()
        if "deepseek" in d or "deepseek" in m or "deepseek" in b:
            return False
        if "groq" in d or "ollama" in d:
            return False
        return True

    def chat(self, system_prompt: str, messages: list, image_b64: str = None) -> str:
        last_user_idx = -1
        for idx in range(len(messages) - 1, -1, -1):
            if messages[idx]["role"] == "user":
                last_user_idx = idx
                break

        if self.cfg["provider"] == "anthropic":
            formatted_msgs = []
            for i, msg in enumerate(messages):
                if image_b64 and i == last_user_idx:
                    formatted_msgs.append({
                        "role": "user",
                        "content": [
                            {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": image_b64}},
                            {"type": "text", "text": msg["content"]},
                        ],
                    })
                else:
                    formatted_msgs.append(msg)
            resp = self.client.messages.create(
                model=self.cfg["model"],
                max_tokens=1600,
                system=system_prompt,
                messages=formatted_msgs,
            )
            if hasattr(resp, "usage") and resp.usage:
                self.total_tokens += resp.usage.input_tokens + resp.usage.output_tokens
            return resp.content[0].text
        else:
            full_msgs = [{"role": "system", "content": system_prompt}]
            for i, msg in enumerate(messages):
                if image_b64 and self.supports_vision and i == last_user_idx:
                    full_msgs.append({
                        "role": "user",
                        "content": [
                            {"type": "text", "text": msg["content"]},
                            {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image_b64}"}},
                        ],
                    })
                else:
                    full_msgs.append(msg)
            resp = self.client.chat.completions.create(
                model=self.cfg["model"],
                messages=full_msgs,
                temperature=0.05,
            )
            if hasattr(resp, "usage") and resp.usage:
                self.total_tokens += resp.usage.total_tokens or 0
            return resp.choices[0].message.content or ""

    def test_connection(self) -> tuple:
        try:
            reply = self.chat("Antworte nur mit OK.", [{"role": "user", "content": "Ping"}])
            v_info = "Live-Video aktiv" if self.supports_vision else "Text-Modus"
            return True, f"Verbunden ({reply.strip()[:20]} · {v_info})"
        except Exception as e:
            return False, format_error(e)
