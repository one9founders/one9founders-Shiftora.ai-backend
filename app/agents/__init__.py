from app.agents.base_agent import BaseAgent
from app.agents.crm_hygiene_agent import CRMHygieneAgent
from app.agents.inbox_agent import InboxAgent
from app.agents.sdr_agent import SDRAgent

AGENT_REGISTRY = {
    "sdr": SDRAgent,
    "inbox_zero": InboxAgent,
    "crm_hygiene": CRMHygieneAgent,
}


def get_agent_class(agent_type_id: str):
    agent_class = AGENT_REGISTRY.get(agent_type_id)
    if not agent_class:
        raise ValueError(f"Unknown agent type: {agent_type_id}")
    return agent_class


__all__ = [
    "BaseAgent",
    "SDRAgent",
    "InboxAgent",
    "CRMHygieneAgent",
    "get_agent_class",
    "AGENT_REGISTRY",
]
