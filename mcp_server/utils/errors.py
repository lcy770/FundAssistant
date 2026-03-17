"""
MCP 错误定义模块
"""
class MCPError(Exception):
    """MCP 工具基础异常类"""
    def __init__(self, code: str, message: str, details: dict = None):
        self.code = code
        self.message = message
        self.details = details or {}
        super().__init__(self.message)
    def to_dict(self) -> dict:
        result = {
            "code": self.code,
            "message": self.message
        }
        if self.details:
            result["details"] = self.details
        return result
    def __str__(self) -> str:
        return f"MCPError({self.code}): {self.message}"
class ValidationError(MCPError):
    """参数验证错误"""
    def __init__(self, message: str, field: str = None):
        details = {}
        if field:
            details["field"] = field
        super().__init__("VALIDATION_ERROR", message, details)

class DataNotFoundError(MCPError):
    """数据未找到错误"""
    def __init__(self, message: str, resource: str = None):
        details = {}
        if resource:
            details["resource"] = resource
        super().__init__("DATA_NOT_FOUND", message, details)

class FetchError(MCPError):
    """数据获取错误"""
    def __init__(self, message: str, source: str = None):
        details = {}
        if source:
            details["source"] = source
        super().__init__("FETCH_ERROR", message, details)