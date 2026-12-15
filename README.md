# CampusCare — AI Campus Helpdesk

CampusCare is a small, runnable campus support desk built for **Build with GraftCode, PS11 (AI Agents & MCP)**. Students can open and follow support tickets in the web dashboard. The same service methods are discoverable as MCP tools when hosted with GraftCode Gateway, so an MCP-compatible assistant can search the help articles, create tickets, and check or update their status.

## What you can do

- Create a ticket for IT, facilities, academics, billing, or student life.
- Search and filter the ticket inbox, then open a ticket to see its conversation.
- Add a reply and update ticket status.
- Search the built-in campus help articles.
- Connect an MCP client to the Gateway endpoint and ask it to perform those same actions.

## Run the dashboard

Requires Python 3.10 or newer. No third-party Python packages are needed.

```bash
python3 server.py
```

Open [http://localhost:8000](http://localhost:8000). Tickets are stored in `data/campuscare.sqlite3` and remain available after restarting the server.

## Run the GraftCode MCP Gateway

The `gg` Gateway binary is included in this project folder. On Fedora, install the Python embedding development files once with `sudo dnf install python3-devel`; on Debian/Ubuntu, install `libpython3-dev`. Then, from the project root, run:

```bash
./gg --modules ./backend/ --port 8080 --httpPort 8081
```

The Gateway scans the `backend/` Python module. With those custom ports, connect an MCP client to `http://localhost:8080/mcp`; Graftcode Vision is available at `http://localhost:8081/GV`. Check the Gateway startup output and `./gg --help` if your release uses different port defaults. The defaults are ports 80 and 81; the custom ports avoid needing permission to bind privileged port 80.

Alternatively, with Docker and Docker Compose installed, start both the dashboard and Gateway together:

```bash
cp .env.example .env
docker compose up --build
```

The dashboard is at `http://localhost:8002`, MCP is at `http://localhost:8080/mcp`, and Graftcode Vision is at `http://localhost:8081/GV`. The two containers share a persistent database volume, so tickets created in the dashboard are visible to MCP tools and vice versa. Docker downloads the Gateway package during its first build.

For a project registered in the GraftCode portal, place the generated key in `.env` (see `.env.example`) and load it before starting the Gateway:

```bash
set -a
. ./.env
set +a
./gg --modules ./backend/ --port 8080 --httpPort 8081 --projectKey "$GC_PROJECT_KEY"
```

Never commit `.env` or share your project key. A local Gateway can be explored without a project key; the key is for stable project registration and publication.

## Connect an MCP client

Point an MCP-compatible client at the Gateway's HTTP MCP endpoint. For example, Cursor can use this project-local configuration in `.cursor/mcp.json`:

```json
{
  "mcpServers": {
    "campuscare": {
      "url": "http://localhost:8080/mcp"
    }
  }
}
```

### Example MCP agent prompts

Once connected, prompt your AI agent or MCP client with tasks such as:

- *"Search campus help articles for Wi-Fi connection issues."* (`search_help_articles`)
- *"List all In progress tickets and summarize them."* (`list_tickets`)
- *"Create an IT support ticket for Jordan Davis about CampusSecure dropping in Hall 3, then show the updated dashboard summary."* (`create_ticket`, `get_dashboard_summary`)
- *"Move ticket CC-8F21A4 to In progress and add a reply from Campus IT."* (`update_ticket_status`, `add_reply`)

The service exposes these methods as MCP tools through Gateway introspection; there are no hand-written MCP tool definitions or MCP wrapper functions:

| Tool | Purpose |
| --- | --- |
| `create_ticket` | Submit a campus support request |
| `list_tickets` | List tickets, optionally filtered by status |
| `get_ticket` | Read a ticket and its replies |
| `add_reply` | Add a student or staff reply |
| `update_ticket_status` | Change a ticket to Open, In progress, or Resolved |
| `search_help_articles` | Find relevant help articles |
| `get_dashboard_summary` | Get ticket counts by status and category |

The tools return JSON as strings to keep the public Graft/MCP contract simple and portable. Ticket validation, SQLite persistence, and business rules live in `backend/helpdesk_service.py`; the web server calls these same methods.

## Project layout

```text
backend/
  pyproject.toml
  helpdesk_service.py   # Typed business methods discovered by GraftCode Gateway
web/
  index.html            # Dashboard UI
  styles.css
  app.js
data/                   # Created automatically for the local SQLite database
server.py               # Small standard-library web server and browser adapter
.env.example
```

## Notes

- This is a hackathon/demo app. It has no login or per-user authorization; do not expose it publicly with real student data without adding authentication and access controls.
- MCP tools can create or change support tickets. Connect only an MCP client you trust.
- GraftCode project keys identify/register a Gateway; they do not authorize each business action. Add application-level authentication before using this with real users.
