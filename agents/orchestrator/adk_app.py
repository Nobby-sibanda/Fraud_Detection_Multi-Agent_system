import asyncio
import os
import logging
import sys
import typing
import warnings

import click
import uvicorn

from google.adk.cli import fast_api
from google.adk.cli.utils import logs

warnings.filterwarnings("ignore", message=r".*\[EXPERIMENTAL\].*", category=UserWarning)
os.environ["ADK_SUPPRESS_EXPERIMENTAL_FEATURE_WARNINGS"] = "True"

sys.path.insert(0, os.path.dirname(__file__))

LOG_LEVELS = click.Choice(["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"], case_sensitive=False)


@click.command()
@click.argument("agents_dir", type=click.Path(exists=True, dir_okay=True, file_okay=False, resolve_path=True), default=os.getcwd())
@click.option("--host", type=str, default="127.0.0.1", show_default=True)
@click.option("--port", type=int, default=os.getenv("PORT", 8000), show_default=True)
@click.option("--allow_origins", multiple=True)
@click.option("--eval_storage_uri", type=str, default=None)
@click.option("-v", "--verbose", is_flag=True, default=False)
@click.option("--log_level", type=LOG_LEVELS, default="INFO")
@click.option("--trace_to_cloud", is_flag=True, default=False)
@click.option("--otel_to_cloud", is_flag=True, default=False)
@click.option("--session_service_uri", default=None)
@click.option("--artifact_service_uri", type=str, default=None)
@click.option("--memory_service_uri", type=str, default=None)
@click.option("--with_web_ui", is_flag=True, default=False)
@click.option("--url_prefix", type=str, default=None)
@click.option("--extra_plugins", multiple=True, default=None)
@click.option("--a2a", is_flag=True, default=False)
def main(
    agents_dir, host, port, allow_origins, eval_storage_uri=None, verbose=False,
    log_level="INFO", trace_to_cloud=False, otel_to_cloud=False,
    session_service_uri=None, artifact_service_uri=None, memory_service_uri=None,
    with_web_ui=None, url_prefix=None, extra_plugins=None, a2a=False
):
    if verbose:
        log_level = "DEBUG"
    logs.setup_adk_logger(getattr(logging, log_level.upper()))

    folders_to_delete = []
    files_to_delete = []

    if a2a:
        from pathlib import Path
        from a2a.types import AgentCapabilities
        from google.adk.a2a.utils.agent_card_builder import AgentCardBuilder
        from google.adk.cli.utils.agent_loader import AgentLoader
        from google.adk.apps import App

        loader = AgentLoader(agents_dir)
        agents = loader.list_agents()
        if len(agents) == 0:
            agents = ["agent"]
        for agent_name in agents:
            agent_card_dir = Path(agents_dir) / agent_name
            if not agent_card_dir.exists():
                agent_card_dir.mkdir(exist_ok=True)
                folders_to_delete.append(agent_card_dir)
            card_file = agent_card_dir / "agent.json"
            if card_file.exists():
                continue
            files_to_delete.append(card_file)
            agent = loader.load_agent(agent_name)
            if isinstance(agent, App):
                agent = agent.root_agent
            card_builder = AgentCardBuilder(
                agent=agent,
                rpc_url=f"http://127.0.0.1/a2a/{agent_name}",
                capabilities=AgentCapabilities(streaming=True),
            )
            agent_card = asyncio.run(card_builder.build())
            card_file.write_text(agent_card.model_dump_json(indent=2))

    app = fast_api.get_fast_api_app(
        agents_dir=agents_dir,
        session_service_uri=session_service_uri,
        artifact_service_uri=artifact_service_uri,
        memory_service_uri=memory_service_uri,
        eval_storage_uri=eval_storage_uri,
        allow_origins=allow_origins,
        web=with_web_ui or False,
        trace_to_cloud=trace_to_cloud,
        otel_to_cloud=otel_to_cloud,
        a2a=a2a,
        host=host,
        port=port,
        url_prefix=url_prefix,
        reload_agents=False,
        extra_plugins=extra_plugins,
    )
    if a2a:
        from starlette.middleware.base import BaseHTTPMiddleware
        from a2a_utils import a2a_card_dispatch
        app.add_middleware(BaseHTTPMiddleware, dispatch=a2a_card_dispatch)
    for fd in files_to_delete:
        fd.unlink()
    for fd in folders_to_delete:
        try:
            fd.rmdir()
        except OSError:
            pass
    config = uvicorn.Config(app=app, host=host, port=port, reload=False, log_level=log_level.lower())
    uvicorn.Server(config).run()


if __name__ == "__main__":
    main()
