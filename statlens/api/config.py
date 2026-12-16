import json
import os
from pathlib import Path

# the two agent names of the settings file; both always hold the same backend
AGENTS = ("extract", "spec")
CONFIG_VERSION = 1

# the backends that can be chosen, all OpenAI-compatible
PROVIDERS = {
    "deepseek": {"label": "DeepSeek", "selectable": True,
                 "default_endpoint": "https://api.deepseek.com/v1",
                 "default_model": "deepseek-v4-flash"},
    "openai": {"label": "ChatGPT (OpenAI)", "selectable": True,
               "default_endpoint": "https://api.openai.com/v1",
               "default_model": "gpt-4o-mini"},
    "qwen": {"label": "Qwen", "selectable": True,
             "default_endpoint": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1",
             "default_model": "qwen-plus"},
    # self-hosted statLens (e.g. vLLM): no default endpoint, the user gives the address of the server
    "statlens-8b": {"label": "statLens 8B", "selectable": True,
                    "default_endpoint": "",
                    "default_model": "statlens-8b"},
    "statlens-32b": {"label": "statLens 32B", "selectable": True,
                     "default_endpoint": "",
                     "default_model": "statlens-32b"},
}
SELECTABLE_PROVIDERS = [name for name, preset in PROVIDERS.items() if preset["selectable"]]
_DEFAULT_PROVIDER = "deepseek"


def config_path():
    root = os.environ.get("STATLENS2_CONFIG_DIR")
    if root:
        base = Path(root).expanduser()
    else:
        base = Path.home() / ".config" / "statlens2"
    return base / "config.json"


def _default_agent():
    preset = PROVIDERS[_DEFAULT_PROVIDER]
    return {"provider": _DEFAULT_PROVIDER,
            "endpoint": preset["default_endpoint"],
            "model": preset["default_model"],
            "api_key": ""}


def _infer_provider(endpoint):
    address = (endpoint or "").lower()
    if "openai.com" in address:
        return "openai"
    if "dashscope" in address or "aliyun" in address:
        return "qwen"
    return "deepseek"


def _norm_agent(raw):
    out = _default_agent()
    if isinstance(raw, dict):
        for key in ("provider", "endpoint", "model", "api_key"):
            if raw.get(key) is not None:
                out[key] = raw[key]
        if out["provider"] not in PROVIDERS:
            out["provider"] = _infer_provider(out.get("endpoint", ""))
    return out


def load_config():
    path = config_path()
    data = None
    if path.exists():
        try:
            data = json.loads(path.read_text())
        except Exception:
            data = None

    raw_agents = None
    if isinstance(data, dict):
        raw_agents = data.get("agents")
    if not isinstance(raw_agents, dict):
        raw_agents = {}

    agents = {}
    for agent in AGENTS:
        agents[agent] = _norm_agent(raw_agents.get(agent))
    return {"version": CONFIG_VERSION, "agents": agents}


def _write(cfg):
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cfg, indent=2))
    try:
        os.chmod(path, 0o600)
    except Exception:
        pass


def save_all_agents(provider, endpoint, model, api_key):
    if provider not in SELECTABLE_PROVIDERS:
        raise ValueError(f"provider {provider!r} is not selectable")
    preset = PROVIDERS[provider]
    resolved_endpoint = (endpoint or preset["default_endpoint"]).strip()
    if not resolved_endpoint:
        raise ValueError(f"provider {provider!r} has no default endpoint — "
                         f"paste the address of your own server")

    cfg = load_config()
    shared = api_key
    if not shared:
        shared = ""
        for agent in ("spec", "extract"):
            saved_key = cfg["agents"].get(agent, {}).get("api_key")
            if saved_key:
                shared = saved_key
                break

    entry = {"provider": provider,
             "endpoint": resolved_endpoint,
             "model": (model or preset["default_model"]).strip(),
             "api_key": shared}
    for agent in AGENTS:
        cfg["agents"][agent] = dict(entry)
    cfg["version"] = CONFIG_VERSION
    _write(cfg)


def backend_summary():
    cfg = load_config()["agents"]
    ref = cfg.get("spec") or cfg.get("extract")

    consistent = True
    for agent in AGENTS:
        for name in ("provider", "endpoint", "model"):
            if cfg[agent].get(name) != ref.get(name):
                consistent = False
        if (cfg[agent].get("api_key") or "") != (ref.get("api_key") or ""):
            consistent = False

    has_key, hint = masked_key("spec")
    return {"provider": ref.get("provider"), "endpoint": ref.get("endpoint"),
            "model": ref.get("model"), "has_key": has_key, "key_hint": hint,
            "consistent_across_stages": consistent}


def resolve_agent(agent):
    if agent not in AGENTS:
        agent = "extract"
    saved = load_config()["agents"][agent]
    up = agent.upper()
    endpoint = (os.environ.get(f"STATLENS2_{up}_ENDPOINT")
                or os.environ.get("STATLENS2_LLM_ENDPOINT")
                or saved["endpoint"])
    model = (os.environ.get(f"STATLENS2_{up}_MODEL")
             or os.environ.get("STATLENS2_LLM_MODEL")
             or saved["model"])
    # no key is built in; the STATLENS2_* variables are an optional override
    api_key = (os.environ.get(f"STATLENS2_{up}_API_KEY")
               or os.environ.get("STATLENS2_LLM_API_KEY")
               or saved.get("api_key")
               or "dummy")
    return endpoint, model, api_key


def masked_key(agent="extract"):
    key = resolve_agent(agent)[2]
    if not key or key == "dummy":
        return False, ""
    if len(key) >= 4:
        tail = key[-4:]
    else:
        tail = key
    return True, f"••••••••{tail}"


def provider_options():
    options = []
    for name, preset in PROVIDERS.items():
        options.append({"id": name, "label": preset["label"], "selectable": preset["selectable"],
                        "default_endpoint": preset["default_endpoint"],
                        "default_model": preset["default_model"]})
    return options
