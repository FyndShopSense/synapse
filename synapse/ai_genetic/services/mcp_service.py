"""
MCP (Model Context Protocol) Service

This module provides a service for managing MCP connections and tools.
It handles the initialization of MCP clients and loading of tools with server information.
"""

from typing import List, Optional
from langchain_core.tools import BaseTool
from langchain_mcp_adapters.client import MultiServerMCPClient


class MCPService:
    """
    Service for managing MCP (Model Context Protocol) connections and tools.
    
    This service handles:
    - Initialization of MCP clients
    - Loading tools from MCP servers
    - Adding server information to tool descriptions
    - Error handling for MCP connections
    """
    
    def __init__(self, mcp_configs: Optional[dict] = None):
        """
        Initialize the MCP service.
        
        Args:
            mcp_configs: Configuration for MCP servers. If None, no MCP client will be initialized.
        """
        self.mcp_client = None
        if mcp_configs:
            self.mcp_client = MultiServerMCPClient(mcp_configs)
    
    def _process_tool_description(self, tool, server_name: str) -> str:
        """
        Process and format tool description with server information.
        
        Args:
            tool: The MCP tool object
            server_name: Name of the MCP server
            
        Returns:
            Properly formatted tool description
        """
        if hasattr(tool, 'description') and tool.description:
            return f"{tool.description} (from MCP server: {server_name})"
        else:
            return f"Tool from MCP server: {server_name}"

    async def get_tools(self) -> List[BaseTool]:
        """
        Get all available MCP tools with server information added to descriptions.
        
        Returns:
            List of BaseTool instances with server information in descriptions.
        """
        tools = []
        
        if not self.mcp_client:
            return tools
        
        # Get all server names from the MCP client
        server_names = list(self.mcp_client.connections.keys())
        
        # Get tools from each server individually
        for server_name in server_names:
            try:
                server_tools = await self.mcp_client.get_tools(server_name=server_name)
                
                # Process description for each tool
                for tool in server_tools:
                    tool.description = self._process_tool_description(tool, server_name)
                
                tools.extend(server_tools)
                print(f"Successfully loaded {len(server_tools)} tools from MCP server: {server_name}")
                
            except Exception as e:
                print(f"Warning: Failed to load tools from MCP server '{server_name}': {e}")
        
        return tools
    
    def get_server_names(self) -> List[str]:
        """
        Get list of available MCP server names.
        
        Returns:
            List of server names, or empty list if no MCP client is initialized.
        """
        if not self.mcp_client:
            return []
        return list(self.mcp_client.connections.keys())
    
    def is_available(self) -> bool:
        """
        Check if MCP service is available (has initialized client).
        
        Returns:
            True if MCP client is initialized, False otherwise.
        """
        return self.mcp_client is not None 