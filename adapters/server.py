from __future__ import annotations

import json
import uuid
from pathlib import Path

from fastapi import FastAPI, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from core import build_agent, ensure_directories, load_config, provider_status, setup_logging
from safety import (
    extract_delete_targets,
    is_dangerous_request,
    is_delete_request,
    reset_request_policy,
    resolve_delete_targets,
    set_request_policy,
)


class ChatRequest(BaseModel):
    text: str
    image_paths: list[str] = Field(default_factory=list)
    provider: str | None = None
    history: list[dict] | None = None
    confirmed_delete: bool = False
    delete_targets: list[str] = Field(default_factory=list)


def create_app(root: Path) -> FastAPI:
    ensure_directories(root)
    config = load_config(root)
    logger = setup_logging(root)
    app = FastAPI(title="Mini Agent")
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
    app.state.history = []

    def normalize_history(body_history: list[dict] | None) -> list[dict]:
        return list(body_history) if body_history is not None else list(app.state.history)

    def summarize_user_message(text: str, image_paths: list[str]) -> str:
        if not image_paths:
            return text
        return f"{text}\n" + "\n".join(f"[file] {item}" for item in image_paths)

    def delete_request_info(body: ChatRequest) -> tuple[list[Path], list[str], list[str]]:
        raw_targets = body.delete_targets or extract_delete_targets(body.text)
        resolved, errors = resolve_delete_targets(root, raw_targets)
        display = [str(item.relative_to(root.resolve())) for item in resolved]
        return resolved, errors, display

    def delete_files(paths: list[Path]) -> str:
        removed = []
        for path in paths:
            path.unlink()
            removed.append(str(path.relative_to(root.resolve())))
        return "Deleted files:\n" + "\n".join(removed)

    @app.get("/")
    def index():
        return FileResponse(root / "webui" / "index.html")

    @app.get("/api/providers")
    def providers():
        return provider_status()

    @app.post("/api/upload")
    async def upload(files: list[UploadFile] = File(...)):
        paths = []
        for item in files:
            suffix = Path(item.filename or "").suffix
            name = f"{uuid.uuid4().hex}{suffix}"
            target = root / "uploads" / name
            target.write_bytes(await item.read())
            paths.append(f"/uploads/{name}")
        if len(paths) == 1:
            return {"path": paths[0]}
        return {"paths": paths}

    @app.get("/uploads/{filename}")
    def uploaded_file(filename: str):
        return FileResponse(root / "uploads" / filename)

    @app.post("/api/session/reset")
    def reset_session():
        app.state.history = []
        return {"ok": True}

    @app.post("/api/chat")
    def chat(body: ChatRequest):
        logger.info("WebUI chat request received")
        if is_dangerous_request(body.text):
            return JSONResponse({"reply": "Dangerous operation request rejected.", "steps": []}, status_code=200)
        if is_delete_request(body.text):
            targets, errors, display = delete_request_info(body)
            if errors:
                return JSONResponse({"reply": "\n".join(errors), "steps": []}, status_code=200)
            if not targets:
                return JSONResponse({"reply": "No files identified for deletion. Please specify the file path and name in your request.", "steps": []}, status_code=200)
            if not body.confirmed_delete:
                return JSONResponse(
                    {
                        "requires_confirmation": True,
                        "message": "File deletion request detected. Please confirm whether to delete the following files:",
                        "targets": display,
                    },
                    status_code=200,
                )
            reply = delete_files(targets)
            app.state.history = normalize_history(body.history) + [
                {"role": "user", "content": summarize_user_message(body.text, body.image_paths)},
                {"role": "assistant", "content": reply},
            ]
            return JSONResponse({"reply": reply, "steps": []}, status_code=200)
        try:
            agent, _ = build_agent(root, body.provider)
        except Exception as exc:  # noqa: BLE001
            return JSONResponse({"error": str(exc)}, status_code=400)
        steps: list[dict] = []
        token = set_request_policy(body.confirmed_delete)
        try:
            reply = agent.run(body.text, image_paths=resolve_image_paths(root, body.image_paths), history=normalize_history(body.history), on_step=steps.append)
        finally:
            reset_request_policy(token)
        app.state.history = normalize_history(body.history) + [
            {"role": "user", "content": summarize_user_message(body.text, body.image_paths)},
            {"role": "assistant", "content": reply},
        ]
        return JSONResponse({"reply": reply, "steps": merge_steps(steps)})

    @app.post("/api/chat/stream")
    def chat_stream(body: ChatRequest):
        logger.info("WebUI stream request received")

        def event_stream():
            try:
                if is_dangerous_request(body.text):
                    final_reply = "Dangerous operation request rejected."
                    for chunk in iter_text_chars(final_reply):
                        yield sse("message_delta", {"text": chunk})
                    yield sse("done", {"reply": final_reply})
                    return
                if is_delete_request(body.text):
                    targets, errors, display = delete_request_info(body)
                    if errors:
                        final_reply = "\n".join(errors)
                        for chunk in iter_text_chars(final_reply):
                            yield sse("message_delta", {"text": chunk})
                        yield sse("done", {"reply": final_reply})
                        return
                    if not targets:
                        final_reply = "No files identified for deletion. Please specify the file path and name in your request."
                        for chunk in iter_text_chars(final_reply):
                            yield sse("message_delta", {"text": chunk})
                        yield sse("done", {"reply": final_reply})
                        return
                    if not body.confirmed_delete:
                        yield sse(
                            "confirm_required",
                            {"message": "Please confirm whether to delete the following files:", "targets": display, "raw_targets": display},
                        )
                        return
                    final_reply = delete_files(targets)
                    for chunk in iter_text_chars(final_reply):
                        yield sse("message_delta", {"text": chunk})
                    yield sse("done", {"reply": final_reply})
                    app.state.history = normalize_history(body.history) + [
                        {"role": "user", "content": summarize_user_message(body.text, body.image_paths)},
                        {"role": "assistant", "content": final_reply},
                    ]
                    return
                agent, _ = build_agent(root, body.provider)
                session_history = normalize_history(body.history)
                final_reply = ""
                token = set_request_policy(body.confirmed_delete)
                try:
                    for event in agent.iter_run(body.text, image_paths=resolve_image_paths(root, body.image_paths), history=session_history):
                        if event["type"] == "tool_call":
                            yield sse("tool_call", {"name": event["name"], "args": event["args"]})
                        elif event["type"] == "tool_result":
                            yield sse("tool_result", {"name": event["name"], "result": event["result"]})
                        elif event["type"] == "final":
                            final_reply = event["reply"]
                            for chunk in iter_text_chars(final_reply):
                                yield sse("message_delta", {"text": chunk})
                            yield sse("done", {"reply": final_reply})
                finally:
                    reset_request_policy(token)
                app.state.history = session_history + [
                    {"role": "user", "content": summarize_user_message(body.text, body.image_paths)},
                    {"role": "assistant", "content": final_reply},
                ]
            except Exception as exc:  # noqa: BLE001
                yield sse("error", {"message": str(exc)})

        return StreamingResponse(event_stream(), media_type="text/event-stream")

    return app


def resolve_image_paths(root: Path, items: list[str]) -> list[str]:
    resolved = []
    for item in items:
        if item.startswith("/uploads/"):
            resolved.append(str((root / item.lstrip("/")).resolve()))
        else:
            resolved.append(item)
    return resolved


def merge_steps(events: list[dict]) -> list[dict]:
    merged = []
    current = {}
    for event in events:
        if event["type"] == "tool_call":
            current[event["id"]] = {"type": "tool_call", "name": event["name"], "args": event["args"], "result": ""}
        elif event["type"] == "tool_result":
            item = current.get(event["id"], {"type": "tool_call", "name": event["name"], "args": {}, "result": ""})
            item["result"] = event["result"]
            current[event["id"]] = item
            merged.append(item)
    return merged


def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def iter_text_chars(text: str):
    for char in text:
        yield char
