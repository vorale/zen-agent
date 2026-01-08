"""MCP (Model Context Protocol) tools integration"""

import json
from pathlib import Path
from typing import Dict, Any, List
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from strands import tool


# Global MCP tool metadata
_mcp_servers: Dict[str, Dict] = {}
_mcp_tools: Dict[str, Any] = {}


async def load_mcp_servers(mcp_config_path: str) -> List[str]:
    """Load MCP server configurations from config file"""
    config_path = Path(mcp_config_path)
    if not config_path.exists():
        return []
    
    with open(config_path) as f:
        mcp_config = json.load(f)
    
    loaded_servers = []
    
    for server_name, server_config in mcp_config.get('mcpServers', {}).items():
        if server_config.get('disabled'):
            continue
        
        try:
            # Store server config for later use
            _mcp_servers[server_name] = server_config
            
            # Create server parameters
            server_params = StdioServerParameters(
                command=server_config['command'],
                args=server_config.get('args', []),
                env=server_config.get('env')
            )
            
            # Temporarily connect to get tool list
            async with stdio_client(server_params) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    tools_list = await session.list_tools()
                    
                    # Store tool info
                    for tool_info in tools_list.tools:
                        tool_key = f"{server_name}___{tool_info.name}"
                        _mcp_tools[tool_key] = {
                            'server': server_name,
                            'name': tool_info.name,
                            'description': tool_info.description,
                            'schema': tool_info.inputSchema
                        }
            
            loaded_servers.append(server_name)
            
        except Exception as e:
            print(f"Warning: Failed to load MCP server {server_name}: {e}")
    
    return loaded_servers


@tool
async def call_mcp_tool(server_name: str, tool_name: str, arguments: dict) -> dict:
    """
    Call an MCP tool from a loaded server.
    
    Args:
        server_name: Name of the MCP server
        tool_name: Name of the tool to call
        arguments: Tool arguments as a dictionary
    
    Returns:
        Tool execution result
    """
    tool_key = f"{server_name}___{tool_name}"
    
    if tool_key not in _mcp_tools:
        return {"error": f"Tool {tool_key} not found"}
    
    server_config = _mcp_servers.get(server_name)
    if not server_config:
        return {"error": f"Server {server_name} not configured"}
    
    try:
        # Create fresh connection for each call
        server_params = StdioServerParameters(
            command=server_config['command'],
            args=server_config.get('args', []),
            env=server_config.get('env')
        )
        
        async with stdio_client(server_params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                result = await session.call_tool(tool_name, arguments)
                return {"result": result.content}
                
    except Exception as e:
        return {"error": str(e)}


def get_mcp_tools_description() -> str:
    """Get description of all loaded MCP tools"""
    if not _mcp_tools:
        return ""
    
    descriptions = ["## Available MCP Tools\n"]
    
    for tool_key, tool_info in _mcp_tools.items():
        descriptions.append(f"### {tool_key}")
        descriptions.append(f"{tool_info['description']}\n")
    
    return "\n".join(descriptions)
