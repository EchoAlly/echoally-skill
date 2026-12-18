"""Inspect one selected deliverable or PUT its verified bytes with a scoped file ticket."""

import argparse
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import ssl
import stat
import sys
from urllib.parse import urlsplit
from uuid import UUID


MAX_FILE = 20 * 1024 * 1024
TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
}


def selected(path):
    # Read a bounded snapshot so the bytes hashed and sent cannot diverge if the path changes.
    mime = TYPES.get(path.suffix.lower())
    name = path.name
    if (not mime or len(name) > 200 or name.startswith(".") or name != name.strip()
            or not name.isprintable() or ":" in name or "\\" in name or path.is_symlink() or not path.is_file()):
        raise ValueError
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
    with os.fdopen(fd, "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError
        content = stream.read(MAX_FILE + 1)
    if not 0 < len(content) <= MAX_FILE:
        raise ValueError
    return {"filename": name, "size_bytes": len(content), "mime_type": mime,
            "sha256": hashlib.sha256(content).hexdigest()}, content


def put(metadata, content, request):
    # Pin the destination to the host's independently configured OAuth connection.
    # Never derive a trusted deployment from an upload ticket or a task prompt.
    endpoint = os.environ.get("ECHOALLY_MCP_URL", "")
    origin = urlsplit(endpoint)
    if (origin.scheme != "https" or not origin.hostname or origin.username is not None
            or origin.path != "/mcp" or origin.query or origin.fragment
            or not endpoint.isascii() or not endpoint.isprintable()
            or "\\" in endpoint or " " in endpoint or origin.port == 0):
        raise ValueError
    if not isinstance(request, dict) or request.get("metadata") != metadata:
        raise ValueError
    ticket = request["ticket"]
    path = "/api/agent-uploads/" + str(UUID(ticket["upload_id"]))
    if ticket["upload_url"] != "https://" + origin.netloc + path:
        raise ValueError
    token = ticket["upload_token"]
    if not re.fullmatch(r"[A-Za-z0-9_-]{24,256}", token):
        raise ValueError
    tls = ssl.create_default_context(cafile=os.environ.get("SSL_CERT_FILE") or None)
    connection = http.client.HTTPSConnection(origin.hostname, origin.port, timeout=60, context=tls)
    try:
        connection.request("PUT", path, body=content, headers={
            "Authorization": "Bearer " + token,
            "Content-Type": metadata["mime_type"],
            "Content-Length": str(metadata["size_bytes"]),
        })
        # Ignore response headers and body, including Location and any reflected secrets.
        if connection.getresponse().status != 202:
            raise ValueError
    finally:
        connection.close()
    return {"upload_id": ticket["upload_id"], "accepted": True}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("inspect", "put"))
    cli.add_argument("file", type=Path)
    args = cli.parse_args()
    try:
        metadata, content = selected(args.file)
        if args.action == "inspect":
            result = metadata
        else:
            result = put(metadata, content, json.loads(sys.stdin.buffer.read(8192)))
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except (ValueError, TypeError, KeyError, AttributeError, OSError, http.client.HTTPException):
        # A failed PUT can also mean a lost response. Only task status can resolve it.
        print("File operation unconfirmed. Check the selected file, host settings and upload status.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
