import httpx
import os
import json

_API = os.environ.get("OPENROUTER_API_KEY", "")
BASE_URL = "https://openrouter.ai/api/v1/chat/completions"


async def call_llm(model, system, user):
    async with httpx.AsyncClient(timeout=120) as client:
        resp = await client.post(
            BASE_URL,
            headers={
                "Authorization": f"Bearer {_API}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://leadgen-os.vercel.app",
                "X-Title": "LeadGen OS Agent"
            },
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user}
                ],
                "temperature": 0.7
            }
        )
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"]


def parse_json_response(text):
    import re
    try:
        return json.loads(text)
    except:
        pass
    match = re.search(r"```(?:json)?\s*\n?(.*?)\n?```", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1))
        except:
            pass
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group())
        except:
            pass
    raise ValueError(f"Could not parse JSON: {text[:300]}")
