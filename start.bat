@echo off
chcp 65001 >nul
echo ========================================
echo 启动基金投研Agent系统
echo ========================================
echo.
echo [1/2] 启动MCP服务器...
start "MCP Server" cmd /k "python -m mcp_server.server --transport http --port 3333"
timeout /t 3 /nobreak >nul
echo [2/2] MCP服务器已启动（端口3333）
echo.
echo 提示：MCP服务器窗口已打开，请保持运行
echo 现在可以使用以下方式使用Agent：
echo   1. python agent/llm_agent.py
echo   2. python run_agent_example.py
echo   3. python interactive_agent.py
echo.
pause

