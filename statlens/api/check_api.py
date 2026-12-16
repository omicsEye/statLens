from .config import AGENTS, masked_key, resolve_agent
from .llm import post_chat

TEST_MESSAGE = "reply with the single word: ok"
TIMEOUT = 60
MAX_TOKENS = 2048
NO_KEY = ("No API key is saved. Save one with "
          "statlens.api.config.save_all_agents(provider, endpoint, model, api_key), "
          "or set STATLENS2_LLM_API_KEY.")


def check_api(agent="spec"):
    if agent not in AGENTS:
        agent = "spec"
    endpoint, model, key = resolve_agent(agent)

    # no key: do not call the model at all
    has_key = masked_key(agent)[0]
    if not has_key:
        return {"ok": False, "agent": agent, "endpoint": endpoint, "model": model, "error": NO_KEY}

    try:
        messages = [{"role": "user", "content": TEST_MESSAGE}]
        reply = post_chat(endpoint, messages, model, key, timeout=TIMEOUT, max_tokens=MAX_TOKENS)
        sample = (reply or "").strip()[:40] or "(empty)"
        return {"ok": True, "agent": agent, "endpoint": endpoint, "model": model, "sample": sample}
    except Exception as e:
        msg = str(e)
        if "401" in msg or "403" in msg:
            msg = "authentication failed — check the API key"
        return {"ok": False, "agent": agent, "endpoint": endpoint, "model": model, "error": msg[:200]}


if __name__ == "__main__":
    import sys

    result = check_api()
    if result["ok"]:
        print(f"✓ Connected · {result['model']} · reply: “{result['sample']}”")
        sys.exit(0)
    else:
        print(f"✗ {result['model']} at {result['endpoint']}: {result['error']}")
        sys.exit(1)
