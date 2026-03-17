"""直接使用FastMCP Python API的客户端（备用方案）"""
from typing import Dict, Any, Optional, List
import logging

mcp_logger = logging.getLogger("mcp_client_direct")

class DirectMCPClient:
    """直接导入FastMCP服务器并调用工具（不通过HTTP）"""
    
    def __init__(self):
        self._tools = {}
        self._initialized = False
    
    def _ensure_initialized(self):
        """确保已初始化"""
        if self._initialized:
            return
        
        try:
            # 直接导入MCP服务器模块
            import sys
            import os
            project_root = os.getcwd()
            sys.path.insert(0, project_root)
            
            from mcp_server.server import mcp, _get_tools
            
            # 初始化工具
            _get_tools()
            
            # 获取工具列表
            if hasattr(mcp, '_tools'):
                self._tools = mcp._tools
            elif hasattr(mcp, 'tools'):
                # 如果是其他格式，转换
                tools_dict = {}
                for tool in mcp.tools:
                    if hasattr(tool, 'name'):
                        tools_dict[tool.name] = tool
                self._tools = tools_dict
            
            self._mcp = mcp
            self._initialized = True
            mcp_logger.info(f"直接模式初始化成功，发现 {len(self._tools)} 个工具")
        except Exception as e:
            mcp_logger.error(f"直接模式初始化失败: {e}")
            raise
    
    async def list_tools(self) -> List[Dict[str, Any]]:
        """获取工具列表"""
        self._ensure_initialized()
        
        tools_list = []
        for name, tool in self._tools.items():
            # 构建工具描述
            tool_info = {
                "name": name,
                "description": getattr(tool, 'description', '') or getattr(tool, '__doc__', ''),
            }
            
            # 获取参数信息
            if hasattr(tool, 'parameters'):
                tool_info["parameters"] = tool.parameters
            elif hasattr(tool, '__annotations__'):
                tool_info["parameters"] = tool.__annotations__
            
            tools_list.append(tool_info)
        
        return tools_list
    
    async def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """调用工具"""
        self._ensure_initialized()
        
        if tool_name not in self._tools:
            return {
                "success": False,
                "error": {
                    "code": "TOOL_NOT_FOUND",
                    "message": f"工具 {tool_name} 不存在"
                }
            }
        
        tool = self._tools[tool_name]
        
        try:
            # 调用工具
            if hasattr(tool, '__call__'):
                import inspect
                if inspect.iscoroutinefunction(tool):
                    result = await tool(**arguments)
                else:
                    result = tool(**arguments)
            else:
                result = tool(**arguments)
            
            # 如果结果是字符串（JSON），解析它
            if isinstance(result, str):
                import json
                try:
                    result = json.loads(result)
                except:
                    pass
            
            return {
                "success": True,
                "data": result
            }
        except Exception as e:
            return {
                "success": False,
                "error": {
                    "code": "CALL_ERROR",
                    "message": str(e)
                }
            }

