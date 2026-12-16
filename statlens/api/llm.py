import httpx


class LLMError(RuntimeError):
    pass


class LLMLengthError(LLMError):
    pass


def _post(endpoint, messages, model, api_key, timeout, max_tokens):
    # `endpoint` is the API base (.../v1); the route is added here
    url = endpoint.rstrip("/") + "/chat/completions"
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    body = {"model": model, "messages": messages, "temperature": 0.0, "max_tokens": max_tokens}
    with httpx.Client(timeout=timeout) as client:
        response = client.post(url, json=body, headers=headers)
        response.raise_for_status()
        return response.json()


def post_chat(endpoint, messages, model, api_key, timeout, max_tokens):
    data = _post(endpoint, messages, model, api_key, timeout, max_tokens)
    return data["choices"][0]["message"]["content"]


def chat_reply(endpoint, messages, model, api_key, timeout, max_tokens):
    try:
        data = _post(endpoint, messages, model, api_key, timeout, max_tokens)
    except httpx.TimeoutException:
        raise LLMError(f"the API timed out after {timeout:.0f}s") from None
    except httpx.HTTPStatusError as e:
        code = e.response.status_code
        # the body of an auth error may echo part of the key
        if code in (401, 403):
            raise LLMError("authentication failed — check the API key") from None
        raise LLMError(f"the API returned HTTP {code}: {e.response.text[:200]}") from None
    except Exception as e:
        raise LLMError(f"the API is unreachable: {type(e).__name__}") from None

    choices = data.get("choices") or [{}]
    choice = choices[0]
    if choice.get("finish_reason") == "length":
        raise LLMLengthError(f"the reply was cut off at the max_tokens limit ({max_tokens})")
    message = choice.get("message") or {}
    return message.get("content") or ""
