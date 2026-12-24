"""Inert, bounded text artifacts. Never interpret a path relative to the host."""

import io, json, re, zipfile
from pathlib import PurePosixPath

FORMAT = """Return only a JSON object with keys "summary" (plain text) and "files" (object mapping safe relative file names to full UTF-8 text). Return at least one file. Use no more than 20 files, under 50000 characters total. No fences. Use simple portable file names without leading dots, shell startup files, secrets or live integration credentials. The artifact will be downloaded for human review, never automatically run."""


def parse(text):
    try:
        body = json.loads(text)
        files = body["files"]
        if (
            not isinstance(body["summary"], str)
            or not isinstance(files, dict)
            or not 1 <= len(files) <= 20
        ):
            return None
        seen = set()
        for name, content in files.items():
            if (
                not isinstance(content, str)
                or not content.strip()
                or len(name) > 160
                or not re.fullmatch(r"[\w-][\w .-]*(?:/[\w-][\w .-]*)*", name, re.ASCII)
            ):
                return None
            if name.lower() in seen or any(
                x.endswith((" ", ".")) for x in PurePosixPath(name).parts
            ):
                return None
            seen.add(name.lower())
        if any(str(x).lower() in seen for n in files for x in PurePosixPath(n).parents):
            return None
        if sum(map(len, files.values())) > 50000:
            return None
        for content in files.values():
            content.encode("utf-8")
        return body
    except (TypeError, KeyError, ValueError, RecursionError):
        return None


def archive(text):
    o = io.BytesIO()
    with zipfile.ZipFile(o, "w", compression=zipfile.ZIP_DEFLATED) as z:
        item = parse(text)
        if not item:
            z.writestr("response.md", text)
        else:
            for k, v in item["files"].items():
                z.writestr(k, v)
    return o.getvalue()
