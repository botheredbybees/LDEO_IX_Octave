import json
from pathlib import Path

from ldeo_ix_octave import __version__
from ldeo_ix_octave.docker import form_argv


class FakeDocker:
    exe = "docker"

    def __init__(self, available=None, image=True, exit_codes=None, package_version=None):
        self._available, self._image, self.exit_codes = available, image, exit_codes or {}
        self.package_version = package_version or __version__
        self.tags_asked = []
        self.runs, self.calls = [], []

    def available(self):
        return self._available

    def has_image(self, tag):
        self.tags_asked.append(tag)
        return self._image

    def image_id(self, tag):
        return "sha256:feedface"

    def image_labels(self, tag):
        return {"ldeo-ix.upstream.ref": "ecfda32", "ldeo-ix.series": "ix15", "ldeo-ix.package.version": self.package_version}

    def run_cast(self, tag, root, results):
        name = Path(results).name
        self.runs.append(name)
        rc = self.exit_codes.get(name, 0)
        (Path(results) / "run-info.json").write_text(json.dumps(
            {"package_version": "9.9", "octave": "GNU Octave 9.2.0", "upstream_repo": "r", "upstream_ref": "ecfda32", "patches": ["replace a"]}))
        (Path(results) / "set_cast_params.m").write_text("p.x = 1;\n")
        if rc == 0:
            (Path(results) / "V7").mkdir(exist_ok=True)
            (Path(results) / "V7" / f"{name}.mat").write_text("x")
            (Path(results) / "V7" / f"{name}.log").write_text("WARNING: one\nok\n")
        return rc

    def run_form(self, tag, root, work, port):
        return self.call(form_argv(self.exe, tag, root, work, port, 1000, 1000, "ldeo-ix-form-test"))

    def call(self, argv):
        self.calls.append(argv)
        return 0
