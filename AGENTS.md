# CampusCare agent instructions

This project follows GraftCode **PS11 (AI Agents & MCP)**. The Python service in `backend/` is hosted by GraftCode Gateway; its typed public static methods are the MCP tool contract.

For changes to Python backend or GraftCode integration:

- Follow the [official GraftCode Python service rules](https://github.com/grft-dev/graftcode/tree/main/rules) and [Python MCP quick start](https://docs.graftcode.com/quick-start/expose-mcp/python).
- Keep the Gateway surface in `backend/` as plain Python modules with type-annotated public methods. Do not add custom MCP wrappers; Gateway discovers the methods.
- Keep private helpers and implementation details underscored. Prefer portable primitive signatures and JSON strings or plain DTOs.
- Keep Gateway modules isolated in `backend/`; do not put the dashboard server or unrelated scripts there.
- Keep `GC_PROJECT_KEY` in the ignored `.env` file. Never print it, commit it, or ask the user to paste it into chat.
- The browser dashboard adapter in `server.py` calls the same service methods. Preserve that behavior when changing business logic.

Run the complete local stack with `docker compose up --build -d`. Dashboard: `http://localhost:8002`; MCP: `http://localhost:8080/mcp`; Vision: `http://localhost:8081/GV`.
