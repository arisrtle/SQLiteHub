A minimal Python Agent Runtime:

- agent loop  
- tool use  
- plug-and-play skills  
- WebUI with streaming interaction  

## Get Started in 5 Minutes

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python main.py setup
python main.py webui

Open `http://127.0.0.1:8000`。

## CLI

```bash
python main.py cli "Hello, my name is Xiaoming"
python main.py cli --interactive
```

## Add New Skill

1. Create a directory under `skills/`  
2. Add a `SKILL.md` that follows the agentskills.io specification  
3. Place scripts into `scripts/`  
4. Restart the program  

## Directory Overview

```md id="dir_overview_en"
- `core/`: agent, llm, skills, tools  
- `tools_builtin/`: 4 built-in tools  
- `skills/`: pluggable skills directory  
- `adapters/`: CLI and FastAPI entry points  
- `webui/`: single-file frontend  
- `workspace/`: user-writable workspace  
- `uploads/`: uploaded files directory  
- `logs/`: log directory  
```
