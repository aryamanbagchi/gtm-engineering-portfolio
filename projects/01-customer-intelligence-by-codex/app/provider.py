"""Small Responses transport. Never log request bodies, keys, or provider error bodies."""
import json
import httpx
from .analysis import config


def request(instructions, data, schema=None, name="research", search=False, tokens=3000, reviewer=False):
    settings = config()
    if not settings["key"]:
        raise ValueError("OPENAI_API_KEY is missing. Configure .env or use local rules.")
    payload = dict(model=settings.get("review_model", settings["model"]) if reviewer else settings["model"], store=False, max_output_tokens=tokens,
                   instructions=instructions, input=data if isinstance(data, str) else json.dumps(data, ensure_ascii=False))
    if schema:
        payload["text"] = {"format": dict(type="json_schema", name=name, strict=True, schema=schema)}
    if search:
        payload.update(tools=[{"type": "web_search", "search_context_size": "low"}],
                       tool_choice="required", max_tool_calls=1,
                       include=["web_search_call.action.sources"])
    try:
        with httpx.Client(timeout=httpx.Timeout(150, connect=15), trust_env=False) as client:
            response = client.post("https://api.openai.com/v1/responses", json=payload,
                                   headers={"Authorization": "Bearer " + settings["key"]})
    except httpx.HTTPError:
        raise ValueError("Provider connection failed or timed out. No automatic retry was made.")
    if response.status_code != 200:
        raise ValueError("Provider returned HTTP %s during %s. Check model/tool access or quota; no automatic retry." % (response.status_code, name))
    body = response.json()
    if body.get("status") != "completed":
        raise ValueError("Provider response was incomplete during %s; no partial output accepted." % name)
    pieces = [p for item in body.get("output", []) for p in item.get("content", [])]
    if any(p.get("type") == "refusal" for p in pieces):
        raise ValueError("Provider declined the %s request." % name)
    output = "".join(p.get("text", "") for p in pieces if p.get("type") == "output_text")
    meta = dict(stage=name, model=payload["model"], response_id=body.get("id"), usage=body.get("usage", {}),
                search_calls=sum(i.get("type") == "web_search_call" for i in body.get("output", [])))
    if search:
        meta["search_actions"] = [i.get("action", {}) for i in body.get("output", []) if i.get("type") == "web_search_call"]
    return json.loads(output) if schema else output, meta, body
