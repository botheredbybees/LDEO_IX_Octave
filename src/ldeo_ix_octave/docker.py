"""The only module that talks to the docker command."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

from ldeo_ix_octave.errors import ConfigError

DEFAULT_TAG = "ldeo-ix-octave:ix15"
MOUNT_ENV = ("LDEO_LADCP_DIR", "LDEO_CTD_DIR", "LDEO_SADCP_DIR", "LDEO_NAV_DIR", "LDEO_CODAS_DIR")
QUERY_TIMEOUT = 30   # seconds for a docker query; a stopped daemon can otherwise block the command for minutes


def _mount_source(path) -> str:
    """An absolute path that is safe inside a -v value (docker rejects relative sources; a colon or comma would split the value)."""
    text = os.path.abspath(os.fspath(path))
    if ":" in text or "," in text:
        raise ConfigError([f"the folder {text} has a colon or a comma in its path, which Docker cannot mount safely; "
                           "move or rename it so the path has neither"])
    return text


def _common(exe, root, data, uid, gid):
    root_src, data_src = _mount_source(root), _mount_source(data)
    argv = [exe, "run", "--rm", "--user", f"{uid}:{gid}", "-e", "HOME=/tmp",
            "-v", f"{root_src}:/cruise:ro", "-v", f"{data_src}:/data"]
    for var in MOUNT_ENV:
        argv += ["-e", f"{var}=/cruise"]
    return argv


def run_argv(exe, tag, root, results, uid, gid) -> list:
    return _common(exe, root, results, uid, gid) + [tag, "ldeo-ix-run", "/data/job.json"]


def form_argv(exe, tag, root, work, port, uid, gid) -> list:
    argv = _common(exe, root, work, uid, gid)
    return argv[:3] + ["-p", f"127.0.0.1:{port}:8080"] + argv[3:] + [tag]


class Docker:
    def __init__(self, exe="docker"):
        self.exe = exe

    def _query(self, *args):
        """Run a short docker command; None if it cannot start or does not answer in time. Never raises."""
        try:
            return subprocess.run([self.exe, *args], capture_output=True, text=True, timeout=QUERY_TIMEOUT)
        except (OSError, subprocess.SubprocessError, ValueError):
            return None

    def available(self):
        if shutil.which(self.exe) is None:
            return f"the {self.exe!r} command was not found; install Docker"
        done = self._query("version", "--format", "{{.Server.Version}}")
        if done is None:
            return "Docker is installed but not answering (is the Docker service running?)"
        if done.returncode != 0:
            lines = done.stderr.strip().splitlines()
            return "Docker is installed but not answering: " + (lines[-1] if lines else "no message")
        return None

    def has_image(self, tag) -> bool:
        done = self._query("image", "inspect", tag)
        return done is not None and done.returncode == 0

    def image_id(self, tag) -> str:
        done = self._query("image", "inspect", "--format", "{{.Id}}", tag)
        return done.stdout.strip() if done is not None and done.returncode == 0 else ""

    def image_labels(self, tag) -> dict:
        done = self._query("image", "inspect", "--format", "{{json .Config.Labels}}", tag)
        if done is None or done.returncode != 0:
            return {}
        try:
            labels = json.loads(done.stdout)
        except ValueError:
            return {}
        return labels if isinstance(labels, dict) else {}

    def run_cast(self, tag, root, results) -> int:
        return self.call(run_argv(self.exe, tag, root, results, os.getuid(), os.getgid()))

    def call(self, argv) -> int:
        return subprocess.call(argv)   # no timeout: a cast legitimately runs for a long time; image_run enforces its own limit
