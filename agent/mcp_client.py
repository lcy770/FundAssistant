"""MCP客户端"""
from __future__ import annotations
import json
import asyncio
import logging
from datetime import datetime
from typing import Dict, Any, Optional, List
import httpx
from agent.cache import get_cached_result, set_cached_result
#配置日志
mcp_logger = logging.getLogger("mcp_client")
mcp_logger.setLevel(logging.DEBUG)  # 临时启用DEBUG以查看详细信息
if not mcp_logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(
        logging.Formatter(
            '[%(asctime)s] [MCP工具调用] %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
    )
    mcp_logger.addHandler(handler)
class MCPClient:
    """
    MCP客户端，支持HTTP传输方式，动态发现和调用MCP服务器上的工具。
    """
    def __init__(
        self,
        server_url: str = "http://localhost:3333/mcp",
        timeout: int = 30,
    ):
        """初始化MCP客户端。
        Args:
            server_url: MCP服务器URL
            timeout: 请求超时时间
        """
        self.server_url = server_url
        self.timeout = timeout
        self._tools_cache: Optional[List[Dict[str, Any]]] = None
        self._client: Optional[httpx.AsyncClient] = None
    async def _ensure_client(self):
        """确保HTTP客户端已初始化"""
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=self.timeout)
    async def close(self):
        """关闭客户端连接"""
        if self._client:
            await self._client.aclose()
            self._client = None
    async def list_tools(self, force_refresh: bool = False) -> List[Dict[str, Any]]:
        """动态发现MCP服务器上的可用工具。
        Args:
            force_refresh: 是否强制刷新工具列表缓存
        Returns:
            工具列表，包含name、description、parameters
        """
        if self._tools_cache is not None and not force_refresh:
            return self._tools_cache
        await self._ensure_client()
        try:
            # 记录动态发现工具的日志
            mcp_logger.info(f"开始动态发现MCP服务器工具: {self.server_url}")
            
            tools = []
            # FastMCP HTTP模式使用SSE (Server-Sent Events) 或特定的协议
            # 尝试多种端点和协议格式
            endpoints_to_try = [
                # 方式1: FastMCP可能使用 /mcp 作为基础路径，需要特定的Accept头
                {
                    "url": self.server_url,
                    "method": "POST",
                    "json": {
                        "jsonrpc": "2.0",
                        "id": 1,
                        "method": "tools/list",
                        "params": {}
                    },
                    "headers": {
                        "Content-Type": "application/json",
                        "Accept": "application/json"
                    }
                },
                # 方式2: 尝试不同的端点路径
                {
                    "url": f"{self.server_url.rstrip('/mcp')}/mcp",
                    "method": "POST",
                    "json": {
                        "jsonrpc": "2.0",
                        "id": 1,
                        "method": "tools/list",
                        "params": {}
                    },
                    "headers": {
                        "Content-Type": "application/json",
                        "Accept": "application/json"
                    }
                },
                # 方式3: REST API风格
                {
                    "url": f"{self.server_url}/tools/list",
                    "method": "POST",
                    "json": {},
                    "headers": {"Content-Type": "application/json"}
                },
                # 方式4: 尝试GET请求
                {
                    "url": f"{self.server_url}/tools",
                    "method": "GET",
                    "headers": {"Accept": "application/json"}
                },
            ]
            
            for attempt in endpoints_to_try:
                try:
                    url = attempt["url"]
                    method = attempt.get("method", "POST")
                    headers = attempt.get("headers", {})
                    payload = attempt.get("json")
                    
                    if method == "POST":
                        response = await self._client.post(url, json=payload, headers=headers, timeout=5)
                    else:
                        response = await self._client.get(url, headers=headers, timeout=5)
                    
                    # 检查状态码
                    if response.status_code not in [200, 201]:
                        mcp_logger.debug(f"端点 {url} 返回状态码 {response.status_code}")
                        continue
                    
                    # 尝试解析JSON
                    try:
                        result = response.json()
                    except Exception:
                        # 如果不是JSON，尝试解析文本
                        text = response.text
                        mcp_logger.debug(f"端点 {url} 返回非JSON: {text[:200]}")
                        continue
                    
                    # 解析响应
                    if isinstance(result, dict):
                        if "result" in result:
                            tools_data = result["result"]
                            if isinstance(tools_data, str):
                                try:
                                    tools_data = json.loads(tools_data)
                                except:
                                    pass
                            if isinstance(tools_data, list):
                                tools = tools_data
                            elif isinstance(tools_data, dict) and "tools" in tools_data:
                                tools = tools_data["tools"]
                        elif "tools" in result:
                            tools = result["tools"]
                        elif "data" in result and isinstance(result["data"], list):
                            tools = result["data"]
                    elif isinstance(result, list):
                        tools = result
                    
                    if tools:
                        mcp_logger.info(f"成功从端点 {url} 发现工具")
                        break
                except Exception as e:
                    mcp_logger.debug(f"尝试端点 {attempt.get('url', 'unknown')} 失败: {e}")
                    continue
            if tools:
                mcp_logger.info(f"成功发现 {len(tools)} 个工具: {[t.get('name', 'unknown') for t in tools]}")
                self._tools_cache = tools
            else:
                mcp_logger.warning("未发现任何工具，返回空列表")
            return tools
        except Exception as e:
            mcp_logger.error(f"动态发现工具失败: {e}")
            return []
    async def call_tool(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
        use_cache: bool = True,
    ) -> Dict[str, Any]:
        """调用MCP服务器上的工具
        Args:
            tool_name: 工具名称
            arguments: 工具参数
            use_cache: 是否使用缓存，默认True
        Returns:
            工具调用结果
        """
        if use_cache:
            cache_key_params = {"tool_name": tool_name, **arguments}
            cached = get_cached_result(tool_name, cache_key_params)
            if cached:
                result = cached.copy()
                result["from_cache"] = True
                return result
        await self._ensure_client()
        #记录工具调用日志
        call_id = f"{tool_name}_{datetime.now().strftime('%Y%m%d%H%M%S%f')}"
        mcp_logger.info(f"[{call_id}] 调用工具: {tool_name}, 参数: {json.dumps(arguments, ensure_ascii=False)}")
        start_time = datetime.now()
        try:
            # FastMCP使用JSON-RPC协议
            result = None
            try:
                # 尝试JSON-RPC格式
                jsonrpc_payload = {
                    "jsonrpc": "2.0",
                    "id": call_id,
                    "method": "tools/call",
                    "params": {
                        "name": tool_name,
                        "arguments": arguments
                    }
                }
                response = await self._client.post(
                    self.server_url,
                    json=jsonrpc_payload,
                    headers={"Content-Type": "application/json"}
                )
                response.raise_for_status()
                result = response.json()
                
                # 解析JSON-RPC响应
                if isinstance(result, dict) and "result" in result:
                    result = result["result"]
            except Exception as e:
                mcp_logger.debug(f"JSON-RPC调用失败，尝试REST API: {e}")
                # 回退到REST API方式
                endpoints_to_try = [
                    (f"{self.server_url}/tools/call", {"name": tool_name, "arguments": arguments}),
                    (f"{self.server_url}/call_tool", {"tool": tool_name, "params": arguments}),
                ]
                for endpoint, payload in endpoints_to_try:
                    try:
                        response = await self._client.post(endpoint, json=payload)
                        response.raise_for_status()
                        result = response.json()
                        if result:
                            break
                    except Exception:
                        continue
            if result is None:
                raise Exception("所有端点调用失败")
            if isinstance(result, dict):
                if "content" in result:
                    content = result["content"]
                    if isinstance(content, list) and len(content) > 0:
                        text = content[0].get("text", "")
                        if text:
                            try:
                                result = json.loads(text)
                            except json.JSONDecodeError:
                                result = {"success": True, "data": text}
                elif "result" in result:
                    result_text = result["result"]
                    if isinstance(result_text, str):
                        try:
                            result = json.loads(result_text)
                        except json.JSONDecodeError:
                            result = {"success": True, "data": result_text}
            else:
                result = {"success": True, "data": result}
            if "success" not in result:
                result["success"] = True
            if use_cache and result.get("success"):
                cache_key_params = {"tool_name": tool_name, **arguments}
                set_cached_result(tool_name, cache_key_params, result)
                result["from_cache"] = False
            elapsed = (datetime.now() - start_time).total_seconds()
            mcp_logger.info(
                f"[{call_id}] 工具调用成功, 耗时: {elapsed:.2f}秒, "
                f"结果: success={result.get('success', False)}, "
                f"缓存: {result.get('from_cache', False)}"
            )
            return result
        except httpx.HTTPError as e:
            elapsed = (datetime.now() - start_time).total_seconds()
            error_msg = f"HTTP错误: {str(e)}"
            mcp_logger.error(f"[{call_id}] 工具调用失败, 耗时: {elapsed:.2f}秒, {error_msg}")
            return {
                "success": False,
                "error": {
                    "code": "HTTP_ERROR",
                    "message": f"Failed to call tool {tool_name}: {str(e)}",
                },
            }
        except Exception as e:
            elapsed = (datetime.now() - start_time).total_seconds()
            error_msg = f"调用错误: {str(e)}"
            mcp_logger.error(f"[{call_id}] 工具调用失败, 耗时: {elapsed:.2f}秒, {error_msg}")
            return {
                "success": False,
                "error": {
                    "code": "CALL_ERROR",
                    "message": f"Error calling tool {tool_name}: {str(e)}",
                },
            }
    async def call_tools_parallel(
        self,
        tool_calls: List[Dict[str, Any]],
        use_cache: bool = True,
    ) -> List[Dict[str, Any]]:
        """并行调用多个工具
        Args:
            tool_calls: 工具调用列表
            use_cache: 是否使用缓存
        Returns:
            工具调用结果列表
        """
        tasks = [
            self.call_tool(
                tool_call["name"],
                tool_call.get("arguments", {}),
                use_cache=use_cache,
            )
            for tool_call in tool_calls
        ]
        return await asyncio.gather(*tasks)
#全局MCP客户端实例
_global_client: Optional[MCPClient] = None
def get_mcp_client(
    server_url: Optional[str] = None,
    timeout: int = 30,
) -> MCPClient:
    """
    获取全局MCP客户端实例
    Args:
        server_url: MCP服务器URL
        timeout: 请求超时时间
    Returns:
        MCP客户端实例
    """
    global _global_client
    if _global_client is None:
        _global_client = MCPClient(
            server_url=server_url or "http://localhost:3333/mcp",
            timeout=timeout,
        )
    elif server_url and _global_client.server_url != server_url:
        _global_client = MCPClient(server_url=server_url, timeout=timeout)
    return _global_client
async def close_mcp_client():
    """关闭全局MCP客户端连接"""
    global _global_client
    if _global_client:
        await _global_client.close()
        _global_client = None
class ToolRegistry:
    """
    工具注册表：管理动态发现的工具，提供工具验证和查找功能
    """
    def __init__(self, mcp_client: MCPClient):
        self.mcp_client = mcp_client
        self._tools: Dict[str, Dict[str, Any]] = {}
        self._discovered = False
    async def discover_tools(self, force_refresh: bool = False) -> Dict[str, Dict[str, Any]]:
        """动态发现工具并构建工具注册表
        Args:
            force_refresh: 是否强制刷新
        Returns:
            工具字典，key为工具名称，value为工具信息
        """
        if self._discovered and not force_refresh:
            return self._tools
        tools_list = await self.mcp_client.list_tools(force_refresh=force_refresh)
        #构建工具字典
        self._tools = {}
        for tool in tools_list:
            tool_name = tool.get("name", "")
            if tool_name:
                self._tools[tool_name] = tool
        self._discovered = True
        return self._tools
    def get_tool(self, tool_name: str) -> Optional[Dict[str, Any]]:
        """获取工具信息"""
        return self._tools.get(tool_name)
    def has_tool(self, tool_name: str) -> bool:
        """检查工具是否存在"""
        return tool_name in self._tools
    def get_all_tool_names(self) -> List[str]:
        """获取所有工具名称列表"""
        return list(self._tools.keys())
    def find_tool_by_keyword(self, keyword: str) -> List[str]:
        """根据关键词查找工具
        Args:
            keyword: 关键词，如 "health", "overview", "news"
        Returns:
            匹配的工具名称列表
        """
        keyword_lower = keyword.lower()
        matches = []
        for tool_name, tool_info in self._tools.items():
            name_lower = tool_name.lower()
            desc = (tool_info.get("description", "") or tool_info.get("desc", "")).lower()
            
            if keyword_lower in name_lower or keyword_lower in desc:
                matches.append(tool_name)
        return matches
#全局工具注册表实例
_global_registry: Optional[ToolRegistry] = None
def get_tool_registry(mcp_client: Optional[MCPClient] = None) -> ToolRegistry:
    """
    获取全局工具注册表实例
    Args:
        mcp_client: MCP客户端实例
    Returns:
        工具注册表实例
    """
    global _global_registry
    if _global_registry is None:
        if mcp_client is None:
            mcp_client = get_mcp_client()
        _global_registry = ToolRegistry(mcp_client)
    return _global_registry

