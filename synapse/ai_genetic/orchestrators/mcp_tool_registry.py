import random
from synapse.ai_genetic.services import MCPService


class MCPToolRegistry:
    """Handles MCP tool registration and response formatting."""
    
    def __init__(self, mcp_service: MCPService):
        self.mcp_service = mcp_service
    
    async def build_mcp_tools_dict(self) -> dict:
        """Build dictionary of MCP tools with response formats."""
        tools_dict = {}
        
        if not self.mcp_service or not self.mcp_service.is_available():
            return tools_dict
            
        try:
            mcp_tools = await self.mcp_service.get_tools()
            
            for tool in mcp_tools:
                # Extract tool name and create dynamic response format
                tool_name = tool.name
                
                # Create a clean display name
                display_name = tool_name.replace('_', ' ').title()
                
                # Use the tool's actual description directly, or display name as fallback
                action = f"Calling MCP Tool: {tool_name}"
                
                # Random tip messages for better user experience
                tip_messages = [
                    f"Using {display_name} to assist with your request",
                    f"Activating {display_name} to help solve your query",
                    f"Engaging {display_name} for optimal assistance",
                    f"Connecting with {display_name} to provide expert support",
                    f"Leveraging {display_name} to enhance your experience"
                ]
                
                tools_dict[tool_name] = {
                    "name": display_name,
                    "description": tool.description if hasattr(tool, 'description') else f"MCP tool: {tool_name}",
                    "response_format": {
                        "message": {
                            "action": action,
                            "param": ""
                        },
                        "name": tool_name,
                        "type": "toolStart",
                        "tip": random.choice(tip_messages),
                        "detail": {
                            "content": "$content",
                            "contentType": "string"
                        }
                    }
                }
                
        except Exception as e:
            # Log error but don't break the flow
            print(f"Warning: Failed to build dynamic MCP tools registry: {e}")
        
        return tools_dict 