import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

SOURCE = Path(__file__).resolve().parents[1] / "skills/echoally"
sys.path.insert(0, str(SOURCE / "scripts"))
import check_update as updater


def package(extra=None):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        for path in sorted(SOURCE.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                archive.write(path, "echoally/" + path.relative_to(SOURCE).as_posix())
        if extra:
            archive.writestr(extra, "unexpected")
    return stream.getvalue()


class Updates(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "skills" / "echoally"
        self.root.mkdir(parents=True)
        for name in updater.REQUIRED:
            dest = self.root / name
            dest.parent.mkdir(exist_ok=True)
            dest.write_bytes((SOURCE / name).read_bytes())
        (self.root / "VERSION").write_text("0.4.0\n")
        self.latest = updater.version_at(SOURCE)
        self.data = package()
        name = "echoally-skill-v" + self.latest + ".zip"
        self.url = "https://github.com/EchoAlly/echoally-skill/releases/download/v" + self.latest + "/" + name
        self.asset = dict(name=name, browser_download_url=self.url,
                          digest="sha256:" + hashlib.sha256(self.data).hexdigest())

        def network(url, timeout):
            if url == updater.LATEST:
                return json.dumps(dict(tag_name="v" + self.latest, draft=False, prerelease=False,
                                       assets=[self.asset])).encode()
            self.assertEqual(url, self.url)
            return self.data

        for obj, field, replacement in [(updater, "ROOT", self.root), (Path, "home", lambda: Path(tmp.name))]:
            ctx = patch.object(obj, field, replacement)
            ctx.start()
            self.addCleanup(ctx.stop)
        ctx = patch.object(updater, "fetch", side_effect=network)
        self.network = ctx.start()
        self.addCleanup(ctx.stop)

    def test_check_only_and_daily_throttle(self):
        self.assertTrue(updater.check(True)["update_available"])
        self.assertIsNone(updater.check(True))
        self.assertEqual(self.network.call_count, 1)
        self.assertEqual(updater.check()["installed"], "0.4.0")
        self.assertGreater(updater.parse_version("0.10.0"), updater.parse_version("0.9.0"))

    def test_success_idempotence_and_offline_rollback(self):
        config = self.root.parent.parent / "config.toml"
        config.write_text("untouched")
        saved = updater.change(self.latest)
        self.assertEqual(updater.version_at(Path(saved["backup"])), "0.4.0")
        self.assertTrue((self.root / "scripts/task_file.py").is_file())
        self.assertFalse(updater.change(self.latest)["changed"])
        self.network.side_effect = AssertionError("offline")
        self.assertEqual(updater.change("0.4.0", rollback=True)["installed"], "0.4.0")
        self.assertEqual(config.read_text(), "untouched")

    def test_wrong_target_or_host(self):
        with self.assertRaises(ValueError):
            updater.change("99.0.0")
        self.asset["browser_download_url"] = "https://example.invalid/file"
        with self.assertRaises(ValueError):
            updater.change(self.latest)
        self.assertEqual(updater.version_at(self.root), "0.4.0")

    def test_corrupt_archive_and_unsafe_paths(self):
        self.data += b"corrupt"
        with self.assertRaises(ValueError):
            updater.change(self.latest)
        for name in ("echoally/../escaped", "/absolute", "echoally/.env", "echoally/scripts/sub/file"):
            data = package(name)
            with tempfile.TemporaryDirectory() as folder, self.assertRaises(ValueError):
                updater.unpack(data, hashlib.sha256(data).hexdigest(), Path(folder), self.latest)
        self.assertEqual(updater.version_at(self.root), "0.4.0")

    def test_failed_activation_restores_previous_install(self):
        validate = updater.validate

        def fault(path, version):
            validate(path, version)
            if path == self.root and version == self.latest:
                raise OSError("post-install fault")

        with patch.object(updater, "validate", side_effect=fault), self.assertRaises(OSError):
            updater.change(self.latest)
        self.assertEqual(updater.version_at(self.root), "0.4.0")
        self.assertFalse((self.root / "scripts/task_file.py").exists())

    def test_capability_discovery_requires_all_tools_and_schema(self):
        inventory = {"tools": [
            {"name": name, "inputSchema": {"properties": {prop: {}}}}
            for name, prop in [
                ("claim_next_agent_task", "accept_file_upload"), ("complete_agent_task", "upload_ids"),
                ("prepare_agent_task_file", "task_id"), ("get_agent_task_file_status", "upload_id")]]}
        self.assertEqual(updater.capability_report(None)["file_tools"], "unverified")
        self.assertEqual(updater.capability_report(inventory)["file_tools"], "advertised")
        inventory["tools"].pop()
        self.assertEqual(updater.capability_report(inventory)["file_tools"], "unavailable")
        self.network.assert_not_called()
