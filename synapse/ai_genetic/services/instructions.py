import json
from typing import Optional, Dict, Any


def get_priority_label(priority: int) -> str:
    """Convert priority number to label."""
    if priority == 1:
        return "Low"
    elif priority == 2:
        return "Medium"
    else:
        return "High"


async def get_instructions_call(
    user_query: str, 
    almanac_config: Optional[Dict[str, Any]] = None,
    limit: int = 20,
    min_score: float = 0.9,
    config: Optional[Dict[str, Any]] = None
) -> tuple[str, list[str]]:
    """
    Get instruction context.
    
    Args:
        user_query: The user's query to match against instructions
        almanac_config: Configuration containing almanac_base_url, org_id, user_id
        limit: Maximum number of instructions to return
        min_score: Minimum similarity score for matches
        config: Optional config containing instructions_provider
        
    Returns:
        Tuple of (formatted instruction context string, list of all matched instruction IDs)
        Returns ("", []) if no matches found
    """
    provider = (config or {}).get("instructions_provider")
    if not provider:
        return "", []
    
    try:
        matches = await provider.match_instructions(
            user_prompt=user_query,
            org_id=(almanac_config or {}).get("org_id") if almanac_config else None,
            user_id=(almanac_config or {}).get("user_id") if almanac_config else None,
            product=(almanac_config or {}).get("product", "co_pilot"),
            limit=limit,
            min_score=min_score,
        )
        if not matches:
            return "", []
        
        context = ""
        
        all_instruction_ids = []
        for instruction in matches:
            similarity = instruction.get('similarity_score', 0)
            priority = instruction.get('priority', 1)
            priority_label = get_priority_label(priority)
            instruction_id = instruction.get('instruction_id')
            
            if instruction_id:
                all_instruction_ids.append(instruction_id)

            trigger_prompt = instruction.get('trigger_prompt', '')
            context += f"**Priority:** {priority_label}\n"
            context += f"**Trigger Prompt:** {trigger_prompt}\n"
            steps = instruction.get('workflow_steps')
            if steps:
                context += f"**instruction_id: '{instruction_id}'**\n"
                context += "**Workflow Steps:**\n"
                # Render each workflow step as clear markdown with explicit step number and text labels
                for step in steps:
                    step_num = step.get('step_num')
                    step_text = step.get('step_text', '')
                    if step_num is not None:
                        context += f"- Step Number - {step_num}\n"
                        context += f"  Step Text - {step_text}\n"
                    else:
                        context += f"- Step Text - {step_text}\n"
            context += f"*Similarity: {similarity:.2f}*\n\n"
        
        return context, all_instruction_ids
        
    except Exception:
        return "", []
