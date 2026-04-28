import logging
import os
import json
from typing import Any, AsyncGenerator, Dict, List, Optional

import httpx
from httpx_sse import aconnect_sse

from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from google.genai import types as genai_types
from opentelemetry import trace
from opentelemetry.exporter.cloud_trace import CloudTraceSpanExporter
from opentelemetry.sdk.trace import TracerProvider, export
from pydantic import BaseModel

from authenticated_httpx import create_authenticated_client

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

provider = TracerProvider()
processor = export.BatchSpanProcessor(CloudTraceSpanExporter())
provider.add_span_processor(processor)
trace.set_tracer_provider(provider)

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

agent_name = os.getenv("AGENT_NAME", None)
agent_server_url = os.getenv("AGENT_SERVER_URL")
if not agent_server_url:
    raise ValueError("AGENT_SERVER_URL environment variable not set")
else:
    agent_server_url = agent_server_url.rstrip("/")

clients: Dict[str, httpx.AsyncClient] = {}


async def get_client(origin: str) -> httpx.AsyncClient:
    global clients
    if origin not in clients:
        clients[origin] = create_authenticated_client(origin)
    return clients[origin]


async def create_session(origin: str, name: str, user_id: str) -> Dict[str, Any]:
    client = await get_client(origin)
    resp = await client.post(
        f"{origin}/apps/{name}/users/{user_id}/sessions",
        headers=[("Content-Type", "application/json")],
    )
    resp.raise_for_status()
    return resp.json()


async def get_session(origin: str, name: str, user_id: str, session_id: str) -> Optional[Dict[str, Any]]:
    client = await get_client(origin)
    resp = await client.get(
        f"{origin}/apps/{name}/users/{user_id}/sessions/{session_id}",
        headers=[("Content-Type", "application/json")],
    )
    if resp.status_code == 404:
        return None
    resp.raise_for_status()
    return resp.json()


async def list_agents(origin: str) -> List[str]:
    client = await get_client(origin)
    resp = await client.get(f"{origin}/list-apps", headers=[("Content-Type", "application/json")])
    resp.raise_for_status()
    result = resp.json()
    return result if result else ["agent"]


async def query_adk_server(
    origin: str, name: str, user_id: str, message: str, session_id: str
) -> AsyncGenerator[Dict[str, Any], None]:
    client = await get_client(origin)
    request = {
        "appName": name,
        "userId": user_id,
        "sessionId": session_id,
        "newMessage": {"role": "user", "parts": [{"text": message}]},
        "streaming": False,
    }
    async with aconnect_sse(client, "POST", f"{origin}/run_sse", json=request) as event_source:
        if event_source.response.is_error:
            yield {"author": name, "content": {"parts": [{"text": f"Error: {event_source.response.text}"}]}}
        else:
            async for server_event in event_source.aiter_sse():
                yield server_event.json()


class AnalyzeRequest(BaseModel):
    message: str
    user_id: str = "analyst_user"
    session_id: Optional[str] = None


@app.post("/api/analyze_stream")
async def analyze_stream(request: AnalyzeRequest):
    global agent_name, agent_server_url
    if not agent_name:
        agent_name = (await list_agents(agent_server_url))[0]

    session = None
    if request.session_id:
        session = await get_session(agent_server_url, agent_name, request.user_id, request.session_id)
    if session is None:
        session = await create_session(agent_server_url, agent_name, request.user_id)

    events = query_adk_server(agent_server_url, agent_name, request.user_id, request.message, session["id"])

    async def event_generator():
        final_text = ""
        async for event in events:
            author = event.get("author", "")
            if author == "transaction_analyzer":
                yield json.dumps({"type": "progress", "text": "Analyzing transaction signals..."}) + "\n"
            elif author == "risk_scorer":
                yield json.dumps({"type": "progress", "text": "Scoring fraud risk..."}) + "\n"
            elif author == "alert_generator":
                yield json.dumps({"type": "progress", "text": "Generating fraud alert report..."}) + "\n"
            if "content" in event and event["content"]:
                content = genai_types.Content.model_validate(event["content"])
                for part in content.parts:
                    if part.text:
                        final_text += part.text
        yield json.dumps({"type": "result", "text": final_text.strip()}) + "\n"

    return StreamingResponse(event_generator(), media_type="application/x-ndjson")


frontend_path = os.path.join(os.path.dirname(__file__), "frontend")
if os.path.exists(frontend_path):
    app.mount("/", StaticFiles(directory=frontend_path, html=True), name="frontend")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", 8000)))
