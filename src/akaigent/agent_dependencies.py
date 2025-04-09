from dataclasses import dataclass

from httpx import AsyncClient

from akaigent.agent_tools.asana.client import AsanaClient
from akaigent.agent_tools.asana.rag import RagSystem


@dataclass
class Deps:
    client: AsyncClient
    asana_client: AsanaClient
    rag_system: RagSystem
