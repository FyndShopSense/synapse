from typing import Annotated
from langchain.tools import tool
from langchain_core.messages import ToolMessage
from langchain_core.tools import InjectedToolCallId

@tool
def next_questions_tool(
    next_questions: list,
    tool_call_id: Annotated[str, InjectedToolCallId]
) -> ToolMessage:
    """
    next_questions: list of strings
    return: ToolMessage with artifact containing the questions
    description: This tool is used to get the next questions that the USER might ask, written from the USER's perspective.
    Questions should be phrased as if the user is directly asking them.
    DO NOT write questions from the answering agent's perspective.
    examples:
    [
        "What is the overall OTIF% trend for the last 6 months across all clusters?",
        "What are the top reasons for OTIF failures by cluster or vendor?",
        "Show me a bar chart of OTIF% by delivery partner for the last 3 months.",
        "How does the AWB generation OT% for Oct-2025 compare to the previous month (Sep-2025) for the top 10 vendors?",
        "Provide a breakdown of AWB generation OT% by cluster or region for Oct-2025."
    ]
    """
    # Return ToolMessage with empty content (so LLM doesn't see the questions)
    # and artifact containing the questions (accessible to response handler)
    return ToolMessage(
        content="",  # Empty content so questions aren't passed to LLM
        artifact=next_questions,  # Questions stored in artifact for response handler
        tool_call_id=tool_call_id  # Use the injected tool_call_id
    )
