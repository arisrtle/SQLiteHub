# SQLiteHub — A lightweight local data layer that enables the agent to query structured data and serve as a simple RAG-style data source via controlled script-based access.

## Task Document

Implement a minimal Python agent runtime to learn agent loop and skills mechanisms, following the [agentskills.io](https://agentskills.io) open standard. Read through the entire document first, then implement in your own order.

**Priority**: Correctness > Minimal > Elegance > Features. If adding features compromises minimalism, create a GitHub branch task first.

---

## 1. Project Background

- **User Identity**: PM, familiar with product design and engineering concepts, Python beginner-intermediate level
- **Learning Goals**: Understand agent loop, tool use, and plug-and-play skills mechanisms
- **Practical Goals**: Future enterprise scenarios (hospital inpatient metrics, bid procurement, invoice parsing, etc.), one skill per scenario
- **Final Delivery**: MVP runs locally, extensible to WeChat ClawBot integration

---

## 2. Core Design Principles (Non-negotiable)

1. **Few but precise tools**: Only 4 built-in tools (read / write / bash / activate_skill)
2. **Skills are plug-and-play**: File system discovery, put in skills/ directory -> restart -> active
3. **Short system prompt**: Core system prompt < 1000 tokens, skill body loaded on demand
4. **Core stateless, WebUI session stateful**: `Agent.run()` stays stateless; CLI mode each request independent; WebUI mode saves history in memory on server side and passes to agent each round, but no cross-restart persistence
5. **Single responsibility**: Core engine only handles LLM dispatch + tool execution + skill loading, all business capabilities (DB, OCR, HTTP) sink to skill layer
6. **agentskills.io standard**: Strictly follow SKILL.md YAML frontmatter specification
7. **Security first**: Dangerous operations like shutdown, restart, format disk, wipe disk must be directly rejected; file deletion requires user confirmation first

---

## 3. Technology Choices (Confirmed, do not change)

| Dimension | Decision |
|------|------|
| Language | Python 3.10+ |
| LLM SDK | `openai` (all 4 providers compatible with OpenAI protocol) |
| Supported LLMs | Kimi / Qwen / DeepSeek / ChatGPT, switchable at runtime |
| Default LLM | Kimi (kimi-k2.5, multimodal) |
| Web Framework | FastAPI |
| Frontend | Single HTML file + Tailwind CDN + vanilla JS (**no build tools**) |
| Config | `.env` (secrets) + `config.yaml` (structured config) |
| Logging | Python stdlib `logging`, file + stdout |
| Async | **Not implemented**. All synchronous sequential execution |
| Database | **Not built-in**. Through skill Python scripts + bash calls |

---

## 4. Final Directory Structure

```
mini-agent/
├── core/
│   ├── __init__.py
│   ├── agent.py              # Agent main loop
│   ├── llm.py                # LLM abstraction (Kimi/Qwen/DeepSeek/ChatGPT)
│   ├── skills.py             # Skill scan + load
│   └── tools.py              # Tool registry
│
├── tools_builtin/
│   ├── __init__.py
│   ├── file_ops.py           # read, write
│   ├── shell.py              # bash
│   └── skill_ops.py          # activate_skill
│
├── skills/                   # ⭐ Pluggable skills directory
│   ├── hello-world/          # Verify skill mechanism
│   │   ├── SKILL.md
│   │   └── scripts/
│   │       └── hello.py
│   └── sqlite-sample/        # Verify DB-as-skill mode
│       ├── SKILL.md
│       ├── scripts/
│       │   └── query.py
│       └── references/
│           └── schema.md
│
├── adapters/
│   ├── __init__.py
│   ├── cli.py                # CLI entry point
│   └── server.py             # FastAPI (WebUI + reserved ClawBot HTTP)
│
├── webui/
│   └── index.html            # Single file UI
│
├── workspace/                # User writable workspace (only location write tool can write to)
├── uploads/                  # Runtime upload file directory (.gitignore content, users cannot write directly)
├── logs/                     # Log directory (.gitignore content)
├── data/
│   └── sample.db             # Sample SQLite
│
├── .env.example              # Secrets template
├── .gitignore
├── config.yaml               # Main config
├── requirements.txt
├── README.md                 # User documentation
└── main.py                   # Entry point: python main.py cli/webui
```

---

## 5. Module Interface Contracts

### 5.1 `core/llm.py`

```python
# Responsibility: Encapsulate 4 OpenAI-compatible providers, expose unified interface

from typing import Literal, Optional
from openai import OpenAI

ProviderName = Literal["kimi", "qwen", "deepseek", "chatgpt"]

PROVIDERS = {
    "kimi": {
        "base_url": "https://api.moonshot.cn/v1",
        "default_model": "kimi-k2.5",
        "supports_vision": True,
        "env_key": "MOONSHOT_API_KEY",
    },
    "qwen": {
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "default_model": "qwen-vl-max",
        "supports_vision": True,
        "env_key": "DASHSCOPE_API_KEY",
    },
    "deepseek": {
        "base_url": "https://api.deepseek.com/v1",
        "default_model": "deepseek-chat",
        "supports_vision": False,
        "env_key": "DEEPSEEK_API_KEY",
    },
    "chatgpt": {
        "base_url": "https://api.openai.com/v1",
        "default_model": "gpt-4o-mini",
        "supports_vision": True,
        "env_key": "OPENAI_API_KEY",
    },
}

class LLM:
    def __init__(self, provider: ProviderName, api_key: str, model: Optional[str] = None):
        """Initialize OpenAI client based on provider name"""

    @property
    def supports_vision(self) -> bool: ...

    def complete(self, system: str, messages: list, tools: list) -> "LLMResponse":
        """
        Call chat.completions.create
        Return structured message (with .content and .tool_calls)
        """
```

**Notes**:
- If provider is deepseek and messages contain images -> log warning, treat image path as text
- If provider is chatgpt -> use OpenAI official `https://api.openai.com/v1`
- tools parameter format strictly follows OpenAI function calling specification

### 5.2 `core/skills.py`

```python
from pathlib import Path
from dataclasses import dataclass
from typing import Optional
import yaml

@dataclass
class SkillMeta:
    name: str
    description: str
    path: Path
    # Optional fields: license, compatibility, metadata(dict)

class SkillLoader:
    def __init__(self, skills_dir: Path, enabled: Optional[list[str]] = None):
        """
        skills_dir: skills/ directory
        enabled: Enabled skill name list (None means all enabled)
        """
        self.skills_dir = skills_dir
        self.enabled = enabled
        self.catalog: dict[str, SkillMeta] = {}

    def scan(self) -> None:
        """
        Scan directory, if subdirectory has SKILL.md read frontmatter.
        Follow agentskills.io specification to verify:
        - name required, only lowercase letters/numbers/hyphen, <=64 characters
        - description required, <=1024 characters, no angle brackets
        """

    def get_catalog_text(self) -> str:
        """
        Return catalog description to LLM (lightweight metadata).
        Format example:
          Available skills (use activate_skill to load details):
          - hello-world: Greet the user...
          - sqlite-sample: Query a sample SQLite database...
        """

    def load_body(self, name: str) -> str:
        """
        Read specified skill SKILL.md, remove frontmatter and return body.
        Throw KeyError if not found.
        """
```

### 5.3 `core/tools.py`

```python
from typing import Callable

class ToolRegistry:
    def __init__(self):
        self.tools: dict[str, dict] = {}  # name -> {schema, handler}

    def register(self, name: str, description: str, parameters: dict, handler: Callable):
        """Register a tool"""

    def get_openai_schemas(self) -> list[dict]:
        """Return tools list in OpenAI function calling format"""

    def execute(self, name: str, arguments: dict) -> str:
        """
        Execute tool.
        - Non-existent tool returns error string (not exception, let LLM self-correct)
        - All return values converted to string
        """
```

### 5.4 `core/agent.py`

```python
from pathlib import Path
from typing import Optional

class Agent:
    def __init__(
        self,
        llm: "LLM",
        skill_loader: "SkillLoader",
        tool_registry: "ToolRegistry",
        max_iterations: int = 15,
    ):
        ...

    def run(
        self,
        user_text: str,
        image_paths: Optional[list[str]] = None,
        history: Optional[list[dict]] = None,  # WebUI passed history messages, CLI defaults to None
        on_step: Optional[Callable] = None,  # Per-loop callback, used by WebUI
    ) -> str:
        """
        Execute a complete agent loop.
        Agent instance itself is stateless; if caller passes history, only used as context reference in this request.

        Process:
        1. Construct messages based on history + current input (including images)
        2. Loop:
           a. Call llm.complete(system, messages, tools)
           b. If response has tool_calls:
              - Execute each tool_call via tool_registry.execute(...)
              - Append result to messages
              - continue
           c. Otherwise: return response.content
        3. Return error if max_iterations exceeded
        """

    def _build_system_prompt(self) -> str:
        """
        Core system prompt structure:
        ----
        You are a task execution agent that uses tools and skills to help users.

        You have 4 built-in tools: read, write, bash, activate_skill.

        IMPORTANT: Before executing any specialized task, check if there's a 
        relevant skill in the catalog below. If yes, use activate_skill(name) 
        to load its full instructions. Don't guess — skills contain the exact 
        commands and schemas you need.

        {skill_catalog}

        Rules:
        - Always use activate_skill BEFORE bash-ing into a skill's scripts
        - After activating a skill, follow its SKILL.md instructions exactly
        - Keep responses concise unless user asks for detail
        ----
        """
```

---

## 6. Built-in Tool Specification

### 6.1 `read`

```json
{
  "name": "read",
  "description": "Read the content of a text file. Returns up to 10,000 characters.",
  "parameters": {
    "type": "object",
    "properties": {
      "path": {"type": "string", "description": "File path (relative or absolute)"}
    },
    "required": ["path"]
  }
}
```

Implementation: Read file, truncate if > 10000 characters and warn. Binary files return error.

### 6.2 `write`

```json
{
  "name": "write",
  "description": "Write text content to a file. Creates parent directories if needed. Overwrites existing file.",
  "parameters": {
    "type": "object",
    "properties": {
      "path": {"type": "string"},
      "content": {"type": "string"}
    },
    "required": ["path", "content"]
  }
}
```

**Security restriction**: `write` can only write to `workspace/` directory, cannot write to project source, cannot write to `uploads/`, `logs/`, `data/`, etc.

### 6.3 `bash`

```json
{
  "name": "bash",
  "description": "Execute a shell command. Use this to run skill scripts, curl APIs, install packages, or any command-line operation. Returns stdout+stderr, truncated to 10,000 chars.",
  "parameters": {
    "type": "object",
    "properties": {
      "command": {"type": "string"},
      "timeout": {"type": "integer", "default": 60, "description": "Seconds"}
    },
    "required": ["command"]
  }
}
```

Implementation:
- `subprocess.run(command, shell=True, capture_output=True, timeout=...)`
- Return format: `[exit_code=N]\nSTDOUT:\n...\nSTDERR:\n...`
- Timeout returns error string
- **MVP does not do command whitelist**, but logs must record each call
- Must have built-in dangerous command interception: like shutdown, restart, format, wipe, etc. directly reject
- Commands involving file/directory deletion only allowed after user confirmation in current request

### 6.4 `activate_skill`

```json
{
  "name": "activate_skill",
  "description": "Load the full instructions of a specific skill. Use this BEFORE running any skill-related command. The returned text is the skill's complete SKILL.md body.",
  "parameters": {
    "type": "object",
    "properties": {
      "name": {"type": "string", "description": "Exact skill name from the catalog"}
    },
    "required": ["name"]
  }
}
```

Implementation: Call `skill_loader.load_body(name)`, return body. If not found return `"Error: skill '{name}' not found. Available: ..."`.

---

## 7. Sample Skills (Must Include)

### 7.1 `skills/sqlite-sample/SKILL.md`

Contains a sample SQLite database query scenario. Database uses `data/sample.db`, contains two tables:

- `employees`：Employee info (id, name, department, salary, hire_date), pre-filled with 10 sample records
- `orders`：Product sales orders (id, product_name, category, order_date, quantity, sold_by, unit_price, total_amount, customer, region), pre-filled with 20 sample records

`SKILL.md` must contain:
- Table structure explanation (reference `references/schema.md`)
- How to call `scripts/query.py` via bash
- Query examples (avg salary by department, find specific employee, sales performance ranking, etc.)
- Security note: only SELECT allowed

`scripts/query.py` implementation:
- Accept `--sql "SELECT ..."` parameter
- Validate SQL starts with `select` (case-insensitive) at startup
- Execute query, output results as JSON
- Default LIMIT 100 (if query has no LIMIT clause)

`data/seed_sample_db.py` script:
- Create `employees` and `orders` tables
- Pre-fill sample data
- Called by main.py on first run (`python main.py setup`)

---

## 8. WebUI Specification

### 8.1 Visual Requirements

- Minimal but not ugly
- Tailwind CSS (CDN), reference Vercel / Linear / Anthropic websites for "restrained modern feel"
- Color scheme: light theme, neutral gray + one accent color (recommend indigo-600 or neutral)
- Font: system font stack (`-apple-system, ...`)
- No emojis, fancy animations, gradients, or shadow stacking

### 8.2 Layout

```
┌────────────────────────────────────────────────────┐
│ SQLiteHub by David ZHANG  [New Chat]  [Model: Kimi ▾]    │  ← Header
├────────────────────────────────────────────────────┤
│                                                     │
│  [Conversation/event flow area, scrollable]       │
│                                                     │
│  ┌─ User ────────────────────────┐                 │
│  │ Parse this invoice                   │                 │
│  │ [🖼 invoice.jpg]               │                 │
│  └───────────────────────────────┘                 │
│                                                     │
│  ┌─ Agent ───────────────────────┐                 │
│  │ 🔧 activate_skill(parse-      │                 │
│  │    invoice)                   │                 │
│  │ 🔧 bash: python ...           │                 │
│  │ ✓ Recognized, invoice number: INV-001       │                 │
│  └───────────────────────────────┘                 │
│                                                     │
├────────────────────────────────────────────────────┤
│  [📎]  [ Type your message...            ]  [  Send  ]      │  ← Footer input area
└────────────────────────────────────────────────────┘
```

### 8.3 Features

- **Text input**: multi-line textarea, Enter to send, Shift+Enter for newline  
- **File upload**:  
  - Click button to select files  
  - Support drag and drop into input area  
  - Support multiple files  
  - Upload images/files first via POST to `/api/upload`, return path, then attach when sending message  
- **New Chat**:  
  - Add "New Chat" button at the top right, to the left of the model selector  
  - Click to immediately clear the current conversation flow, history messages, pending attachments, and current session context  
  - New Chat does not retain any history from the previous round  
- **Model switching**: top-right dropdown, changes take effect immediately (frontend stores selection in localStorage)  
- **Delete confirmation**:  
  - If user requests file deletion, frontend must show a confirmation dialog  
  - Dialog must clearly display the directory and filename of files to be deleted  
  - Continue request only after user confirmation  
  - If user cancels, deletion request is terminated for this round  
  - After user confirmation, backend should directly execute deletion, rather than only passing “confirmed” back to the model for it to decide  
- **Conversation flow display**:  
  - User messages: right-aligned bubbles  
  - Agent responses: left-aligned  
  - Tool calls: displayed as compact lines like `🔧 tool_name(args_summary)`, parameters collapsed by default, expandable on click  
  - Errors: red text  
- **Streaming output**:  
  - WebUI uses SSE or equivalent HTTP streaming to progressively display agent output  
  - Final text response must be streamed at character level, i.e. “character by character output”, not sentence or paragraph blocks  
  - Must at least support streaming tool call events, incremental text, and final completion events  
- **Conversation history**:  
  - WebUI keeps conversation history within a single session  
  - Each Send request must include full session history as context to the backend  
  - History is stored only in server process memory; no database or disk persistence in this project  

---

### 8.4 Backend APIs

The WebUI chat API is changed to streaming responses. A non-streaming version can still be kept for debugging.

```json
POST /api/chat
Body:
{
  "text": "user message",
  "image_paths": ["/uploads/xxx.jpg"],
  "provider": "kimi",
  "confirmed_delete": false,
  "delete_targets": [],
  "history": [
    {"role": "user", "content": "..."},
    {"role": "assistant", "content": "..."}
  ]
}
Response:
{
  "reply": "final text response",
  "steps": [
    {"type": "tool_call", "name": "activate_skill", "args": {...}, "result": "..."},
    {"type": "tool_call", "name": "bash", "args": {...}, "result": "..."}
  ]
}

POST /api/chat/stream
Body:
{
  "text": "user message",
  "image_paths": ["/uploads/xxx.jpg"],
  "provider": "kimi",
  "confirmed_delete": false,
  "delete_targets": [],
  "history": [
    {"role": "user", "content": "..."},
    {"role": "assistant", "content": "..."}
  ]
}
Response: text/event-stream

Event examples:
event: tool_call  
data: {"name":"activate_skill","args":{...}}

event: tool_result  
data: {"name":"activate_skill","result":"..."}

event: message_delta  
data: {"text":"ana"}

event: message_delta  
data: {"text":"ly"}

event: message_delta  
data: {"text":"zing"}

event: done  
data: {"reply":"final text response"}

event: confirm_required  
data: {"message":"Please confirm deletion of the following files:","targets":["workspace/demo.txt"]}

POST /api/upload  
Body: multipart/form-data  
Response: {"path": "/uploads/xxx.jpg"}

GET /api/providers  
Response: [{"name": "kimi", "supports_vision": true, "configured": true}, ...]  
- configured indicates whether the corresponding environment variable key exists

Additional constraints:

/api/chat/stream is the default WebUI interface
WebUI “New Chat” only clears the current in-memory session and does not affect configuration or uploaded files
The server must provide a way to clear current session history, either via a dedicated endpoint or by frontend resetting local state and not sending old history anymore

---

## 9. Configuration Files

### 9.1 `.env.example`

```
# At least one must be filled, corresponding to active_provider in config.yaml
MOONSHOT_API_KEY=
DASHSCOPE_API_KEY=
DEEPSEEK_API_KEY=
OPENAI_API_KEY=
```

### 9.2 `config.yaml`

```yaml
# Currently active LLM
active_provider: kimi

# Provider model overrides (if not set, default model will be used)
providers:
  kimi:
    model: kimi-k2.5
  qwen:
    model: qwen-vl-max
  deepseek:
    model: deepseek-chat
  chatgpt:
    model: gpt-4o-mini

# Skills configuration
skills:
  dir: ./skills
  enabled: null  # null = enable all, or provide whitelist array

# Agent configuration
agent:
  max_iterations: 15

# WebUI configuration
webui:
  host: 127.0.0.1
  port: 8000
  stream: true
  keep_history_in_memory: true
```

### 9.3 `requirements.txt`

```
openai>=1.50.0
pyyaml>=6.0
python-dotenv>=1.0.0
pydantic>=2.0
fastapi>=0.110.0
uvicorn[standard]>=0.27.0
python-multipart>=0.0.9
rich>=13.0.0
```

---

## 10. Unified Entry Point `main.py`

```python
# Supported subcommands:
#   python main.py cli "message"                 # single run and exit
#   python main.py cli --interactive             # interactive REPL
#   python main.py webui                         # start WebUI (default)
#   python main.py setup                         # initialize sample data (sample.db)
#
# Use argparse with clean and readable help output
```

---

## 11. Logging Specification

- Location: `logs/agent-YYYY-MM-DD.log`  
- Format: `[time] [level] [module] content`  

- Log levels:
  - INFO: each request received, each LLM call, each tool execution  
  - DEBUG: full `messages` and `tool_calls` payload  
  - ERROR: exception stack trace  

- Output:
  - stdout (colored, using `rich`)  
  - file (plain text)

---

## 12. Error Handling Philosophy

- **Tool execution failure** → return error string to LLM (`"[error] XXX"`), allowing the LLM to decide whether to retry or take another approach  
- **LLM call failure** (network/authentication) → immediately raise exception to caller, do not retry inside the loop  
- **Skill not found** → `activate_skill` returns error string + list of available skills  
- **Exceed max_iterations** → return `"Task could not be completed within 15 iterations, aborted. Last progress was:..."`  
- **Dangerous operation request** → do not call LLM; directly reject and return a safety message  
- **File deletion not confirmed** → do not execute deletion; first return a confirmation event or response  
- **File deletion confirmed** → backend directly deletes the specified files and returns deletion result  
- **Streaming text output** → must send `message_delta` at character level to improve perceived responsiveness

---

```md id="phase_plan_en"
## 13. Implementation Roadmap (Suggested Order, can be adjusted)

### Phase 1 — Core Runnable (CLI)

Goal: Command-line can successfully run a hello-world test.

1. Create project structure + `requirements.txt` + `.env.example` + `.gitignore`  
2. `core/llm.py` (implement Kimi only first; reserve structure for multi-provider and ChatGPT support)  
3. `core/tools.py`  
4. `core/skills.py`  
5. `tools_builtin/*.py` (4 built-in tools)  
6. `core/agent.py`  
7. `skills/hello-world/`  
8. `adapters/cli.py`  
9. `main.py cli` entry point  
10. **Acceptance criteria**: `python main.py cli "Hello, my name is Xiaoming"` → returns hello-world skill greeting  

---

### Phase 2 — Multi-LLM + Database Skill

1. Extend `core/llm.py` to support Qwen / DeepSeek / ChatGPT  
2. `skills/sqlite-sample/` + `data/seed_sample_db.py`  
3. `python main.py setup` auto-initializes database  
4. **Acceptance criteria**: `python main.py cli "Find top 3 employees by salary"` → correctly triggers sqlite-sample skill  

---

### Phase 3 — WebUI

1. `adapters/server.py` (FastAPI, including streaming API and session memory management)  
2. `webui/index.html`  
3. `main.py webui` entry point  

4. **Acceptance criteria**: open `http://127.0.0.1:8000` in browser  
   - Text messages work bidirectionally  
   - Responses stream progressively  
   - File upload works  
   - Conversation history persists within session and is used in next turns  
   - “New Chat” clears current history and starts fresh  
   - Model switching works  
   - Tool calls are visible in UI  

---

### Phase 4 (Optional, may not be implemented)

- HTTP endpoint adaptation for ClawBot  
- Additional real-world skills
```


---

````md id="appendix_en"
## Appendix A: agentskills.io SKILL.md Specification Summary

- File name must be `SKILL.md` (case-sensitive)  
- YAML frontmatter must include `name` and `description`  
- `name`:
  - Maximum 64 characters  
  - Only lowercase letters, numbers, and hyphens  
  - Cannot start or end with a hyphen  
  - Cannot contain consecutive hyphens  
- `description`:
  - Maximum 1024 characters  
  - Must describe what the skill does and when to use it  
  - Must NOT contain angle brackets (`<` or `>`)  
- Optional fields:
  - `license`
  - `compatibility`
  - `metadata` (dictionary)  
- Official spec: https://agentskills.io/specification  

---

## Appendix B: Quick API Reference for Four LLM Providers

| | Kimi | Qwen | DeepSeek | ChatGPT |
|---|---|---|---|---|
| base_url | https://api.moonshot.cn/v1 | https://dashscope.aliyuncs.com/compatible-mode/v1 | https://api.deepseek.com/v1 | https://api.openai.com/v1 |
| default model | kimi-k2.5 | qwen-vl-max | deepseek-chat | gpt-4o-mini |
| Vision | ✅ | ✅ | ❌ | ✅ |
| Tool use | ✅ | ✅ | ✅ | ✅ |
| SDK | openai | openai | openai | openai |

---

### Image Input Format (Unified OpenAI-style for all providers)

```python
{
  "role": "user",
  "content": [
    {
      "type": "image_url",
      "image_url": {
        "url": f"data:image/jpeg;base64,{base64}"
      }
    },
    {
      "type": "text",
      "text": "Describe this image"
    }
  ]
}
````

```
```

---

**End of Document**
