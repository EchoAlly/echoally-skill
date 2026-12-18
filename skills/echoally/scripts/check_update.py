"""Check public releases and manage an explicitly approved local installation."""

import argparse
import hashlib
import http.client
import io
import json
from pathlib import Path
import re
import stat
import sys
import tempfile
import time
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, build_opener
import zipfile

ROOT = Path(__file__).absolute().parents[1]
REPO = "EchoAlly/echoally-skill"
LATEST = "https://api.github.com/repos/" + REPO + "/releases/latest"
REQUIRED = {"VERSION", "SKILL.md", "agents/openai.yaml", "scripts/check_update.py", "scripts/echoally.py"}
MAX_BYTES = 2 * 1024 * 1024


def parse_version(text):
    version = text.strip()
    if not re.fullmatch(r"(?:0|[1-9][0-9]{0,5})(?:\.(?:0|[1-9][0-9]{0,5})){2}", version):
        raise ValueError("invalid version")
    return tuple(map(int, version.split(".")))


def version_at(folder):
    value = (folder / "VERSION").read_text(encoding="ascii").strip()
    parse_version(value)
    return value


class ReleaseRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        url = urlsplit(newurl)
        if url.scheme != "https" or url.netloc not in {
            "github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com"
        }:
            raise ValueError("untrusted release redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url, timeout):
    with build_opener(ReleaseRedirect()).open(url, timeout=timeout) as response:
        data = response.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("oversized response")
    return data


def release(timeout=8):
    doc = json.loads(fetch(LATEST, timeout))
    tag = doc["tag_name"]
    if doc["draft"] or doc["prerelease"] or not tag.startswith("v"):
        raise ValueError("not stable")
    version = tag[1:]
    parse_version(version)
    name = "echoally-skill-" + tag + ".zip"
    url = "https://github.com/" + REPO + "/releases/download/" + tag + "/" + name
    asset, = [a for a in doc["assets"] if a["name"] == name]
    digest = asset.get("digest", "")
    if asset["browser_download_url"] != url or not re.fullmatch("sha256:[0-9a-f]{64}", digest):
        raise ValueError("invalid release asset")
    return version, url, digest[7:]


def check(automatic=False):
    if automatic:
        marker = Path.home() / ".cache" / "echoally-skill" / "last-check"
        if marker.exists() and 0 <= time.time() - marker.stat().st_mtime < 86400:
            return None
        marker.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        marker.touch(mode=0o600)
    installed = version_at(ROOT)
    latest, _, _ = release(2 if automatic else 8)
    return dict(installed=installed, latest=latest,
                update_available=parse_version(latest) > parse_version(installed))


def validate(folder, version):
    if folder.is_symlink() or version_at(folder) != version:
        raise ValueError("wrong version or linked installation")
    for path in folder.rglob("*"):
        if path.is_symlink():
            raise ValueError("linked file")
    required = set(REQUIRED)
    if parse_version(version) >= (0, 5, 0):
        required.add("scripts/task_file.py")
    for name in required:
        if not (folder / name).is_file():
            raise ValueError("missing skill file")
    if "name: echoally" not in (folder / "SKILL.md").read_text(encoding="utf8").split("---")[1]:
        raise ValueError("wrong skill")
    for path in (folder / "scripts").glob("*.py"):
        compile(path.read_bytes(), path.name, "exec")


def unpack(data, digest, folder, version):
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("checksum mismatch")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        items = archive.infolist()
        if len(items) > 64 or sum(i.file_size for i in items) > MAX_BYTES:
            raise ValueError("invalid size")
        for item in items:
            name = item.filename
            kind = stat.S_IFMT(item.external_attr >> 16)
            if item.is_dir() and name in {"echoally/", "echoally/scripts/", "echoally/agents/"}:
                continue
            if kind not in (0, stat.S_IFREG) or not re.fullmatch(
                r"echoally/(?:VERSION|SKILL\.md|agents/openai\.yaml|scripts/[a-z][a-z0-9_]*\.py)", name
            ):
                raise ValueError("unexpected archive entry")
            target = folder / name[len("echoally/"):]
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as output:
                output.write(archive.read(item))
    validate(folder, version)


def capability_report(inventory):
    # Only use the host's existing discovery result. Never claim a task to probe access.
    if inventory is None:
        return {"file_tools": "unverified"}
    tools = {t["name"]: t["inputSchema"].get("properties", {}) for t in inventory["tools"]}
    claim = any("accept_file_upload" in tools.get(key, {}) for key in (
        "claim_next_agent_task", "claim_scheduled_agent_tasks", "claim_next_scheduled_agent_task"))
    ready = claim and "upload_ids" in tools.get("complete_agent_task", {}) and all(
        key in tools for key in ("prepare_agent_task_file", "get_agent_task_file_status"))
    return {"file_tools": "advertised" if ready else "unavailable"}


def activate(candidate, target, backup, current):
    validate(candidate, target)
    validate(ROOT, current)
    if backup.exists() or backup.is_symlink():
        raise ValueError("backup exists")
    ROOT.rename(backup)
    try:
        candidate.rename(ROOT)
        try:
            validate(ROOT, target)
        except BaseException:
            ROOT.rename(candidate)
            raise
    except BaseException:
        backup.rename(ROOT)
        raise


def change(target, rollback=False):
    parse_version(target)
    if ROOT.name != "echoally" or ROOT.is_symlink() or (ROOT.parent.parent / ".claude-plugin").exists():
        raise ValueError("use the host's plugin manager")
    # Keep old SKILL.md files outside the host's scanned skills folder.
    state = ROOT.parent.parent / ".echoally-updates" / ROOT.parent.name
    state.mkdir(mode=0o700, parents=True, exist_ok=True)
    lock = state / "lock"
    lock.mkdir()
    try:
        current = version_at(ROOT)
        if current == target:
            return {"installed": current, "changed": False}
        backup = state / (current + "-" + str(time.time_ns()))
        if rollback:
            matches = sorted(state.glob(target + "-*"))
            if not matches:
                raise ValueError("no matching backup")
            activate(matches[-1], target, backup, current)
        else:
            latest, url, digest = release()
            if latest != target or parse_version(target) <= parse_version(current):
                raise ValueError("check and approve the latest version")
            with tempfile.TemporaryDirectory(dir=state) as tmp:
                staged = Path(tmp) / "echoally"
                unpack(fetch(url, 30), digest, staged, target)
                activate(staged, target, backup, current)
        return {"installed": target, "changed": True, "backup": str(backup)}
    finally:
        lock.rmdir()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--auto", action="store_true", help="Best-effort daily notification only")
    mode.add_argument("--install", metavar="APPROVED_VERSION", help="Install the approved stable version")
    mode.add_argument("--rollback", metavar="BACKUP_VERSION", help="Restore a previous installation")
    cli.add_argument("--tools", action="store_true", help="Inspect tools/list result JSON on stdin")
    args = cli.parse_args()
    try:
        if args.auto:
            result = check(True)
            if result and result["update_available"]:
                print(json.dumps(result))
            return 0
        inventory = json.loads(sys.stdin.buffer.read(MAX_BYTES + 1)) if args.tools else None
        report = capability_report(inventory)
        if args.install or args.rollback:
            result = change(args.install or args.rollback, bool(args.rollback))
            result.update(report)
        elif args.tools:
            result = dict(installed=version_at(ROOT), **report)
        else:
            result = check()
        print(json.dumps(result))
        return 0
    except (OSError, ValueError, TypeError, AttributeError, KeyError, IndexError, SyntaxError,
            http.client.HTTPException, zipfile.BadZipFile, RuntimeError) as error:
        if args.auto:
            return 0
        print("EchoAlly update failed ({}). Check the release, install location and backup."
              .format(type(error).__name__), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
