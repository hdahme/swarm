"""Pinned suggestions. A CLI and the underlying model are separate choices."""

import json
import re

BIN = {
    "codex": "codex",
    "claude": "claude",
    "antigravity": "agy",
    "opencode": "opencode",
}
CARDS = {
    "research": dict(
        worker="antigravity:gemini-4-carbon-high",
        label="Gemini 4 Carbon · High",
        why="Explore hypotheses and multi-step scientific questions.",
        url="https://deepmind.google/models/model-cards/gemini-4-carbon/",
    ),
    "review": dict(
        worker="codex:gpt-6.3-astra",
        label="GPT-6.3 Astra",
        why="Check complex reasoning, code and failure cases.",
        url="https://developers.openai.com/api/docs/models/gpt-6.3-astra",
    ),
    "build": dict(
        worker="claude:claude-sonnet-5-6",
        label="Claude Sonnet 5.6",
        why="Implement a scoped solution or targeted fix.",
        url="https://platform.claude.com/docs/en/models/sonnet-5-6/overview",
    ),
    "sources": dict(
        worker="opencode:openrouter/anthropic/claude-sonnet-4.6",
        label="Sonnet 4.6 via OpenRouter",
        why="Extract evidence and synthesize documents.",
        url="https://www.anthropic.com/news/claude-sonnet-4-6",
    ),
}


def valid(worker):
    if not isinstance(worker, str):
        return False
    if worker == "manual" or worker in BIN:
        return True
    if any(worker == v["worker"] for v in CARDS.values()):
        return True
    return (
        bool(
            re.fullmatch(
                r"opencode:[a-zA-Z0-9][a-zA-Z0-9_.-]{0,60}/[a-zA-Z0-9~][a-zA-Z0-9._:/~-]{0,120}",
                worker,
            )
        )
        and ".." not in worker
    )


def prepare(worker, binary, out, msg, env, cents=0):
    if not valid(worker) or worker == "manual":
        raise ValueError("Unknown model")
    provider, _, model = worker.partition(":")
    model_args = ["--model", model] if model else []
    if provider == "codex":
        args = [
            "exec",
            "--ephemeral",
            "--ignore-user-config",
            "--sandbox",
            "read-only",
            "--skip-git-repo-check",
            "-o",
            str(out),
            *model_args,
            "-",
        ]
    elif provider == "claude":
        args = [
            "-p",
            "--tools",
            "",
            "--strict-mcp-config",
            "--no-session-persistence",
            *model_args,
        ]
        if cents:
            args += ["--max-budget-usd", f"{cents / 100:.2f}"]
    elif provider == "antigravity":
        args = [
            "--mode",
            "plan",
            "--sandbox",
            "--disable-slash-commands",
            "--input-format",
            "stream-json",
            "--output-format",
            "stream-json",
            *model_args,
        ]
        msg = json.dumps({"event": "user", "message": {"content": msg}}) + "\n"
    else:
        args = [
            "run",
            "--standalone",
            "--agent",
            "plan",
            "--format",
            "json",
            *model_args,
        ]
        env["OPENCODE_CONFIG_CONTENT"] = json.dumps(
            {"permission": {"*": "deny"}, "share": "disabled"}
        )
        env["OPENCODE_DISABLE_AUTOUPDATE"] = "true"
    return [binary, *args], msg


def decode(worker, out, stdout):
    provider = worker.partition(":")[0]
    if provider == "codex":
        return out.read_text().strip()
    if provider == "claude":
        return stdout.strip()
    parts = []
    for line in stdout.splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if provider == "antigravity" and row.get("event") == "result":
            result = row["result"]
            if result.get("status") != "SUCCESS":
                raise ValueError("Antigravity failed or needs approval")
            parts.append(result["response"])
        if provider == "opencode":
            if row.get("type") == "error":
                raise ValueError("OpenCode reported an error")
            if row.get("type") == "text":
                parts.append(row["part"]["text"])
    text = "".join(parts).strip()
    if not text:
        raise ValueError("Provider returned no final text")
    return text
