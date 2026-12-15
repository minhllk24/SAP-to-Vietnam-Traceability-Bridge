"""Read-Only AI Traceability Copilot package (SAP Joule Pattern).

Provides strictly read-only, PostgreSQL-grounded SQL tools and a dual-mode
Copilot engine (Gemini REST API + zero-cost deterministic offline fallback)
with 2-layer privacy & read-only governance guardrails.
"""

from src.copilot.sql_tools import (
    SAP_DQ_REMEDIATION_MAP,
    tool_dq_triage,
    tool_integration_health,
    tool_recall_briefing,
)
from src.copilot.traceability_copilot import (
    CopilotAskRequest,
    CopilotAskResponse,
    ask_traceability_copilot,
)

__all__ = [
    "CopilotAskRequest",
    "CopilotAskResponse",
    "SAP_DQ_REMEDIATION_MAP",
    "ask_traceability_copilot",
    "tool_dq_triage",
    "tool_integration_health",
    "tool_recall_briefing",
]
