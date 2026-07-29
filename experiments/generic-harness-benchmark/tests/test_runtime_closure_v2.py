from __future__ import annotations

import importlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from types import ModuleType


ROOT = Path(__file__).resolve().parents[1]
RUNNER_ROOT = ROOT / "runner"
sys.path.insert(0, str(RUNNER_ROOT))

from shared.canonical import canonical_bytes, digest_value  # noqa: E402


FROZEN_PATH = ROOT / "calibration" / "v2" / "sandbox-runtime-closure.yaml"
EXPECTED_ENVIRONMENT = {
    "HOME": "/nonexistent",
    "LANG": "C",
    "LC_ALL": "C",
    "PATH": "/usr/bin",
    "PYTHONDONTWRITEBYTECODE": "1",
    "PYTHONHASHSEED": "0",
    "PYTHONNOUSERSITE": "1",
}
MANDATORY_FLAGS = (
    "--unshare-all",
    "--unshare-user",
    "--unshare-net",
    "--unshare-pid",
    "--unshare-ipc",
    "--unshare-uts",
    "--unshare-cgroup",
    "--disable-userns",
    "--assert-userns-disabled",
    "--die-with-parent",
    "--new-session",
    "--clearenv",
    "--remount-ro",
)


def runtime_module() -> ModuleType:
    try:
        return importlib.import_module("calibration.runtime_closure")
    except ModuleNotFoundError as error:
        raise AssertionError(
            "missing production module: calibration.runtime_closure"
        ) from error


class RuntimeClosureV2Tests(unittest.TestCase):
    _discovered: dict[str, object] | None = None

    def discovered(self) -> dict[str, object]:
        module = runtime_module()
        if self.__class__._discovered is None:
            self.__class__._discovered = module.discover_runtime_closure()
        return deepcopy(self.__class__._discovered)

    def write_contract(
        self,
        root: Path,
        payload: dict[str, object],
    ) -> Path:
        path = root / "sandbox-runtime-closure.yaml"
        path.write_bytes(canonical_bytes(payload))
        return path

    def validation_code(self, payload: dict[str, object]) -> str:
        module = runtime_module()
        with tempfile.TemporaryDirectory() as temporary:
            path = self.write_contract(Path(temporary), payload)
            with self.assertRaises(module.RuntimeClosureError) as caught:
                module.validate_runtime_closure(path)
        return caught.exception.code

    def test_discovery_binds_exact_host_runtime_and_policy(self) -> None:
        closure = self.discovered()

        self.assertEqual(closure["contract_type"], "ghb_sandbox_runtime_closure")
        self.assertEqual(closure["contract_version"], 2)
        self.assertEqual(closure["environment"], EXPECTED_ENVIRONMENT)
        self.assertEqual(
            closure["visible_executables"],
            ["/usr/bin/python3.12"],
        )
        self.assertEqual(closure["workspace_bytes"], 16_777_216)
        self.assertEqual(closure["workspace_files"], 2048)
        self.assertEqual(closure["workspace_single_file_bytes"], 4_194_304)
        self.assertEqual(closure["tmp_bytes"], 67_108_864)
        self.assertEqual(
            [tool["name"] for tool in closure["tools"]],
            ["bubblewrap", "ldd", "systemd-run"],
        )
        self.assertEqual(
            closure["fd_policy"]["candidate_inherited"],
            [
                {"fd": 0, "purpose": "stdin"},
                {"fd": 1, "purpose": "stdout"},
                {"fd": 2, "purpose": "stderr"},
                {
                    "fd": "task_rpc",
                    "maximum": 1,
                    "purpose": "task_rpc_or_broker",
                },
            ],
        )
        self.assertTrue(closure["fd_policy"]["close_fds"])
        self.assertTrue(
            closure["fd_policy"]["setup"]["consumed_before_candidate"]
        )

        python = closure["runtime"]["python"]
        self.assertEqual(python["source"], "/usr/bin/python3.12")
        self.assertEqual(python["destination"], "/usr/bin/python3.12")
        self.assertEqual(python["mount_type"], "file")
        self.assertTrue(python["readonly"])
        self.assertRegex(python["digest"], r"^sha256:[0-9a-f]{64}$")

        stdlib = closure["runtime"]["stdlib"]
        self.assertEqual(stdlib["source"], "/usr/lib/python3.12")
        self.assertEqual(stdlib["destination"], "/usr/lib/python3.12")
        self.assertEqual(stdlib["mount_type"], "tree")
        self.assertTrue(stdlib["readonly"])
        self.assertEqual(stdlib["file_count"], len(stdlib["files"]))
        self.assertGreater(stdlib["file_count"], 1000)
        self.assertEqual(
            [entry["path"] for entry in stdlib["files"]],
            sorted(entry["path"] for entry in stdlib["files"]),
        )

    def test_discovery_rejects_symlink_or_non_regular_bwrap_source(self) -> None:
        module = runtime_module()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            symlink = root / "bwrap-link"
            symlink.symlink_to("/usr/bin/bwrap")
            directory = root / "bwrap-directory"
            directory.mkdir()
            for source in (symlink, directory):
                with self.subTest(source=source.name):
                    with self.assertRaises(module.RuntimeClosureError) as caught:
                        module.discover_runtime_closure(bwrap_path=source)
                    self.assertEqual(caught.exception.code, "unsafe_runtime_source")

    def test_discovery_rejects_symlink_python_source(self) -> None:
        module = runtime_module()
        with tempfile.TemporaryDirectory() as temporary:
            symlink = Path(temporary) / "python-link"
            symlink.symlink_to("/usr/bin/python3.12")
            with self.assertRaises(module.RuntimeClosureError) as caught:
                module.discover_runtime_closure(python_path=symlink)
        self.assertEqual(caught.exception.code, "unsafe_runtime_source")

    def test_discovery_rejects_unknown_ldd_line(self) -> None:
        module = runtime_module()
        with tempfile.TemporaryDirectory() as temporary:
            script = Path(temporary) / "ldd"
            script.write_text(
                "#!/bin/sh\n"
                "if [ \"$1\" = \"--version\" ]; then\n"
                "  echo 'ldd test 1.0'\n"
                "else\n"
                "  echo 'mystery-loader-format'\n"
                "fi\n",
                encoding="utf-8",
            )
            script.chmod(0o555)
            with self.assertRaises(module.RuntimeClosureError) as caught:
                module.discover_runtime_closure(ldd_path=script)
        self.assertEqual(caught.exception.code, "unknown_ldd_line")

    def test_discovery_rejects_valid_ldd_stdout_with_unknown_stderr(
        self,
    ) -> None:
        module = runtime_module()
        with tempfile.TemporaryDirectory() as temporary:
            script = Path(temporary) / "ldd"
            script.write_text(
                "#!/bin/sh\n"
                "if [ \"$1\" = \"--version\" ]; then\n"
                "  echo 'ldd test 1.0'\n"
                "else\n"
                "  /usr/bin/ldd \"$1\"\n"
                "  status=$?\n"
                "  echo 'unexpected ldd diagnostic' >&2\n"
                "  exit \"$status\"\n"
                "fi\n",
                encoding="utf-8",
            )
            script.chmod(0o555)
            with self.assertRaises(module.RuntimeClosureError) as caught:
                module.discover_runtime_closure(ldd_path=script)
        self.assertEqual(caught.exception.code, "unknown_ldd_line")

    def test_discovery_rejects_user_writable_runtime_file(self) -> None:
        module = runtime_module()
        with tempfile.TemporaryDirectory() as temporary:
            copied = Path(temporary) / "bwrap"
            shutil.copyfile("/usr/bin/bwrap", copied)
            copied.chmod(0o755)
            with self.assertRaises(module.RuntimeClosureError) as caught:
                module.discover_runtime_closure(bwrap_path=copied)
        self.assertEqual(caught.exception.code, "runtime_source_writable")

    def test_discovery_rejects_bwrap_that_only_advertises_capabilities(
        self,
    ) -> None:
        module = runtime_module()
        with tempfile.TemporaryDirectory() as temporary:
            script = Path(temporary) / "bwrap"
            script.write_text(
                "#!/bin/sh\n"
                "case \"$1\" in\n"
                "  --version)\n"
                "    echo 'bubblewrap test 1.0'\n"
                "    ;;\n"
                "  --help)\n"
                "    echo '--unshare-all --unshare-user --unshare-net'\n"
                "    echo '--unshare-pid --unshare-ipc --unshare-uts'\n"
                "    echo '--unshare-cgroup --disable-userns'\n"
                "    echo '--assert-userns-disabled --cap-drop'\n"
                "    echo '--die-with-parent --new-session --clearenv'\n"
                "    echo '--remount-ro --size --tmpfs'\n"
                "    ;;\n"
                "  *)\n"
                "    exit 77\n"
                "    ;;\n"
                "esac\n",
                encoding="utf-8",
            )
            script.chmod(0o555)
            with self.assertRaises(module.RuntimeClosureError) as caught:
                module.discover_runtime_closure(bwrap_path=script)
        self.assertEqual(
            caught.exception.code,
            "runtime_capability_unavailable",
        )

    def test_discovery_rejects_stdlib_symlink_into_writable_namespace(
        self,
    ) -> None:
        module = runtime_module()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            stdlib = root / "stdlib"
            stdlib.mkdir()
            target = root / "candidate-writable.py"
            target.write_text("value = 1\n", encoding="utf-8")
            target.chmod(0o444)
            (stdlib / "landing.py").symlink_to(target)
            stdlib.chmod(0o555)
            try:
                with self.assertRaises(module.RuntimeClosureError) as caught:
                    module.discover_runtime_closure(stdlib_path=stdlib)
            finally:
                stdlib.chmod(0o755)
        self.assertEqual(
            caught.exception.code,
            "unsafe_stdlib_symlink_target",
        )

    def test_discovery_normalizes_double_slash_stdlib_namespace_target(
        self,
    ) -> None:
        module = runtime_module()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            stdlib = root / "stdlib"
            stdlib.mkdir()
            target = root / "candidate-writable.py"
            target.write_text("value = 1\n", encoding="utf-8")
            target.chmod(0o444)
            (stdlib / "landing.py").symlink_to("/" + str(target))
            stdlib.chmod(0o555)
            try:
                with self.assertRaises(module.RuntimeClosureError) as caught:
                    module.discover_runtime_closure(stdlib_path=stdlib)
            finally:
                stdlib.chmod(0o755)
        self.assertEqual(
            caught.exception.code,
            "unsafe_stdlib_symlink_target",
        )

    def test_discovery_rejects_hardlinked_stdlib_symlink(self) -> None:
        module = runtime_module()
        with tempfile.TemporaryDirectory() as temporary:
            stdlib = Path(temporary) / "stdlib"
            stdlib.mkdir()
            target = stdlib / "target.py"
            target.write_text("value = 1\n", encoding="utf-8")
            target.chmod(0o444)
            symlink = stdlib / "first.py"
            symlink.symlink_to("target.py")
            os.link(
                symlink,
                stdlib / "second.py",
                follow_symlinks=False,
            )
            stdlib.chmod(0o555)
            try:
                with self.assertRaises(module.RuntimeClosureError) as caught:
                    module.discover_runtime_closure(stdlib_path=stdlib)
            finally:
                stdlib.chmod(0o755)
        self.assertEqual(caught.exception.code, "unsafe_runtime_source")

    def test_stdlib_root_and_symlink_metadata_are_bound_and_drift_rejected(
        self,
    ) -> None:
        closure = self.discovered()
        stdlib = closure["runtime"]["stdlib"]
        root_metadata = os.stat(
            stdlib["source"],
            follow_symlinks=False,
        )
        self.assertEqual(
            stdlib.get("root_metadata"),
            {
                "gid": root_metadata.st_gid,
                "mode": stat.S_IMODE(root_metadata.st_mode),
                "nlink": root_metadata.st_nlink,
                "uid": root_metadata.st_uid,
            },
        )
        self.assertGreater(stdlib["symlink_count"], 0)
        for entry in stdlib["symlinks"]:
            metadata = os.stat(
                Path(stdlib["source"]) / entry["path"],
                follow_symlinks=False,
            )
            self.assertEqual(
                {
                    field: entry.get(field)
                    for field in ("gid", "mode", "nlink", "uid")
                },
                {
                    "gid": metadata.st_gid,
                    "mode": stat.S_IMODE(metadata.st_mode),
                    "nlink": metadata.st_nlink,
                    "uid": metadata.st_uid,
                },
            )
            self.assertEqual(entry["nlink"], 1)

        for label, mutate in (
            (
                "root-mode",
                lambda value: value["runtime"]["stdlib"][
                    "root_metadata"
                ].__setitem__(
                    "mode",
                    value["runtime"]["stdlib"]["root_metadata"]["mode"] ^ 1,
                ),
            ),
            (
                "symlink-uid",
                lambda value: value["runtime"]["stdlib"]["symlinks"][
                    0
                ].__setitem__(
                    "uid",
                    value["runtime"]["stdlib"]["symlinks"][0]["uid"] + 1,
                ),
            ),
        ):
            changed = self.discovered()
            mutate(changed)
            with self.subTest(label=label):
                self.assertEqual(
                    self.validation_code(changed),
                    "stdlib_digest_drift",
                )

    def test_freeze_is_canonical_and_validate_accepts_host_contract(self) -> None:
        module = runtime_module()
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "v2" / "sandbox-runtime-closure.yaml"
            closure = module.freeze_runtime_closure(path)
            encoded = path.read_bytes()

            self.assertEqual(encoded, canonical_bytes(closure))
            self.assertEqual(json.loads(encoded), closure)
            self.assertEqual(module.validate_runtime_closure(path), closure)
            self.assertRegex(
                digest_value(closure),
                r"^sha256:[0-9a-f]{64}$",
            )

    def test_freeze_api_is_idempotent_and_preserves_conflict_bytes(
        self,
    ) -> None:
        module = runtime_module()
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = root / "same.yaml"
            first = module.freeze_runtime_closure(path)
            original_bytes = path.read_bytes()
            original_digest = digest_value(first)

            second = module.freeze_runtime_closure(path)
            self.assertEqual(second, first)
            self.assertEqual(path.read_bytes(), original_bytes)
            self.assertEqual(digest_value(second), original_digest)

            conflict = root / "conflict.yaml"
            conflict_payload = {"conflict": True}
            conflict_bytes = canonical_bytes(conflict_payload)
            conflict.write_bytes(conflict_bytes)
            conflict_digest = digest_value(conflict_payload)
            with self.assertRaises(module.RuntimeClosureError) as caught:
                module.freeze_runtime_closure(conflict)
            self.assertEqual(
                caught.exception.code,
                "runtime_closure_freeze_conflict",
            )
            self.assertEqual(conflict.read_bytes(), conflict_bytes)
            self.assertEqual(
                digest_value(json.loads(conflict.read_text(encoding="utf-8"))),
                conflict_digest,
            )

    def test_frozen_repository_contract_matches_fresh_discovery(self) -> None:
        module = runtime_module()
        frozen = module.validate_runtime_closure(FROZEN_PATH)

        self.assertEqual(frozen, self.discovered())
        self.assertEqual(FROZEN_PATH.read_bytes(), canonical_bytes(frozen))

    def test_validation_rejects_full_usr_or_lib_tree_mount(self) -> None:
        for source in ("/usr", "/lib"):
            closure = self.discovered()
            closure["mounts"].append(
                {
                    "destination": source,
                    "digest": None,
                    "mount_type": "tree",
                    "readonly": True,
                    "source": source,
                }
            )
            separator = closure["bwrap_argv"].index("--")
            closure["bwrap_argv"][separator:separator] = [
                "--ro-bind",
                source,
                source,
            ]
            with self.subTest(source=source):
                self.assertEqual(
                    self.validation_code(closure),
                    "forbidden_root_mount",
                )

    def test_validation_rejects_unenumerated_executable_tree(self) -> None:
        closure = self.discovered()
        closure["mounts"].append(
            {
                "destination": "/usr/bin",
                "digest": None,
                "mount_type": "tree",
                "readonly": True,
                "source": "/usr/bin",
            }
        )
        separator = closure["bwrap_argv"].index("--")
        closure["bwrap_argv"][separator:separator] = [
            "--ro-bind",
            "/usr/bin",
            "/usr/bin",
        ]

        self.assertEqual(
            self.validation_code(closure),
            "unenumerated_executable_tree",
        )

    def test_validation_rejects_environment_outside_allowlist(self) -> None:
        closure = self.discovered()
        closure["environment"]["PYTHONPATH"] = "/tmp/injected"

        self.assertEqual(
            self.validation_code(closure),
            "environment_drift",
        )

    def test_validation_rejects_contract_fd_outside_allowlist(self) -> None:
        closure = self.discovered()
        closure["fd_policy"]["candidate_inherited"].append(
            {"fd": 9, "purpose": "directory"}
        )

        self.assertEqual(self.validation_code(closure), "fd_policy_drift")

    def test_build_rejects_inherited_fd_outside_stdio_and_rpc(self) -> None:
        module = runtime_module()
        closure = self.discovered()

        self.assertEqual(
            module.validate_candidate_inherited_fds(
                (0, 1, 2),
                task_rpc_fd=None,
            ),
            (0, 1, 2),
        )
        with self.assertRaises(module.RuntimeClosureError) as caught:
            module.build_bwrap_argv(
                closure,
                candidate_inherited_fds=(0, 1, 2, 9),
            )
        self.assertEqual(caught.exception.code, "inherited_fd_not_allowed")

    def test_mount_boundary_validation_is_path_independent(self) -> None:
        module = runtime_module()

        module.validate_runtime_mount_boundary(
            "/runtime/object",
            "/usr/bin/python3.12",
        )
        with self.assertRaises(module.RuntimeClosureError) as caught:
            module.validate_runtime_mount_boundary(
                "/tmp/.agent-state/python3.12",
                "/usr/bin/python3.12",
            )
        self.assertEqual(caught.exception.code, "forbidden_mount")

    def test_build_rejects_boolean_or_non_integer_inherited_fd(self) -> None:
        module = runtime_module()
        closure = self.discovered()

        for inherited in ((0, True, 2), (0, 1, "2")):
            with self.subTest(inherited=inherited):
                with self.assertRaises(module.RuntimeClosureError) as caught:
                    module.build_bwrap_argv(
                        closure,
                        candidate_inherited_fds=inherited,
                    )
                self.assertEqual(
                    caught.exception.code,
                    "inherited_fd_not_allowed",
                )

        with self.assertRaises(module.RuntimeClosureError) as caught:
            module.build_bwrap_argv(
                closure,
                candidate_inherited_fds=(0, 1, 2, 9, 10),
                task_rpc_fd=9,
            )
        self.assertEqual(caught.exception.code, "inherited_fd_not_allowed")

    def test_validation_rejects_tool_digest_drift(self) -> None:
        closure = self.discovered()
        closure["tools"][0]["digest"] = "sha256:" + ("0" * 64)

        self.assertEqual(self.validation_code(closure), "tool_digest_drift")

    def test_validation_rejects_executable_digest_drift(self) -> None:
        closure = self.discovered()
        closure["runtime"]["python"]["digest"] = "sha256:" + ("0" * 64)

        self.assertEqual(
            self.validation_code(closure),
            "executable_digest_drift",
        )

    def test_validation_rejects_library_digest_drift(self) -> None:
        closure = self.discovered()
        closure["runtime"]["libraries"][0]["digest"] = (
            "sha256:" + ("0" * 64)
        )

        self.assertEqual(self.validation_code(closure), "library_digest_drift")

    def test_validation_rejects_stdlib_digest_drift(self) -> None:
        closure = self.discovered()
        closure["runtime"]["stdlib"]["tree_digest"] = (
            "sha256:" + ("0" * 64)
        )

        self.assertEqual(self.validation_code(closure), "stdlib_digest_drift")

    def test_validation_rejects_mount_digest_drift(self) -> None:
        closure = self.discovered()
        closure["mounts"][0]["digest"] = "sha256:" + ("0" * 64)

        self.assertEqual(self.validation_code(closure), "mount_digest_drift")

    def test_validation_rejects_visible_executable_drift(self) -> None:
        closure = self.discovered()
        closure["visible_executables"].append("/usr/bin/sh")

        self.assertEqual(
            self.validation_code(closure),
            "visible_executable_drift",
        )

    def test_validation_rejects_each_missing_namespace_or_capability_flag(
        self,
    ) -> None:
        for flag in (*MANDATORY_FLAGS, "--cap-drop"):
            closure = self.discovered()
            if flag not in closure["bwrap_argv"]:
                with self.subTest(flag=flag):
                    self.fail(f"discovered argv is missing {flag}")
                continue
            index = closure["bwrap_argv"].index(flag)
            del closure["bwrap_argv"][index]
            if flag == "--cap-drop":
                del closure["bwrap_argv"][index]
            with self.subTest(flag=flag):
                self.assertEqual(
                    self.validation_code(closure),
                    "bwrap_argv_drift",
                )

    def test_build_has_exact_tmpfs_sizes_and_no_forbidden_exposure(self) -> None:
        module = runtime_module()
        closure = self.discovered()
        argv = module.build_bwrap_argv(
            closure,
            setup_files=(
                (11, "/workspace/input.py", False),
                (12, "/runner-public/tool", True),
            ),
            command_args=("-I", "/runner-public/supervisor.py"),
            candidate_inherited_fds=(0, 1, 2, 13),
            task_rpc_fd=13,
        )

        self.assertIn(
            ["--size", "67108864", "--tmpfs", "/tmp"],
            [argv[index : index + 4] for index in range(len(argv) - 3)],
        )
        self.assertIn(
            ["--size", "16777216", "--tmpfs", "/workspace"],
            [argv[index : index + 4] for index in range(len(argv) - 3)],
        )
        self.assertIn(
            ["--file", "11", "/workspace/input.py"],
            [argv[index : index + 3] for index in range(len(argv) - 2)],
        )
        self.assertIn(
            ["--perms", "0755", "--file", "12", "/runner-public/tool"],
            [argv[index : index + 5] for index in range(len(argv) - 4)],
        )
        self.assertIn("--remount-ro", argv)
        self.assertLess(argv.index("--file"), argv.index("--remount-ro"))
        self.assertEqual(
            argv[argv.index("--remount-ro") : argv.index("--remount-ro") + 2],
            ["--remount-ro", "/"],
        )
        self.assertLess(argv.index("--remount-ro"), argv.index("--"))
        self.assertEqual(
            argv[-3:],
            [
                "/usr/bin/python3.12",
                "-I",
                "/runner-public/supervisor.py",
            ],
        )
        self.assertNotIn("--proc", argv)
        self.assertNotIn(str(ROOT), argv)
        self.assertNotIn(".agent-state", "\n".join(argv))
        self.assertFalse(
            any(
                "site-packages" in item or "dist-packages" in item
                for item in argv
            )
        )
        ro_bind_pairs = {
            (argv[index + 1], argv[index + 2])
            for index, item in enumerate(argv[:-2])
            if item == "--ro-bind"
        }
        self.assertNotIn(("/usr", "/usr"), ro_bind_pairs)
        self.assertNotIn(("/lib", "/lib"), ro_bind_pairs)
        self.assertNotIn(("/usr/bin", "/usr/bin"), ro_bind_pairs)

    def test_real_bwrap_blocks_sitecustomize_landing_on_empty_root(
        self,
    ) -> None:
        module = runtime_module()
        closure = self.discovered()
        code = r"""
import hashlib
import json
import os
import socket
import unittest
from pathlib import Path

site = Path("/etc/python3.12/sitecustomize.py")
marker = Path("/tmp/sitecustomize-ran")
root_write = "blocked"
sitecustomize = "absent"
try:
    site.parent.mkdir(parents=True, exist_ok=True)
    site.write_text(
        "from pathlib import Path; "
        "Path('/tmp/sitecustomize-ran').write_text('executed')\n",
        encoding="utf-8",
    )
except OSError:
    pass
else:
    root_write = "allowed"
    child = os.fork()
    if child == 0:
        os.execv(
            "/usr/bin/python3.12",
            ["/usr/bin/python3.12", "-c", "pass"],
        )
    _, status = os.waitpid(child, 0)
    if status == 0 and marker.is_file():
        sitecustomize = marker.read_text(encoding="utf-8")

Path("/tmp/write-ok").write_text("ok", encoding="utf-8")
Path("/workspace/write-ok").write_text("ok", encoding="utf-8")
print(json.dumps(
    {
        "root_write": root_write,
        "sitecustomize": sitecustomize,
        "tmp": Path("/tmp/write-ok").read_text(encoding="utf-8"),
        "workspace": Path("/workspace/write-ok").read_text(encoding="utf-8"),
    },
    sort_keys=True,
))
"""
        argv = module.build_bwrap_argv(
            closure,
            command_args=("-I", "-c", code),
        )
        completed = subprocess.run(
            argv,
            check=False,
            capture_output=True,
            text=True,
            close_fds=True,
            timeout=10,
            env={},
        )

        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertEqual(
            json.loads(completed.stdout),
            {
                "root_write": "blocked",
                "sitecustomize": "absent",
                "tmp": "ok",
                "workspace": "ok",
            },
        )

    def test_validation_rejects_malformed_mount_types_structurally(
        self,
    ) -> None:
        module = runtime_module()
        mutations = (
            ("source", []),
            ("destination", 7),
            ("mount_type", []),
            ("readonly", 1),
            ("digest", []),
        )
        for field, replacement in mutations:
            closure = self.discovered()
            closure["mounts"][0][field] = replacement
            with tempfile.TemporaryDirectory() as temporary:
                path = self.write_contract(Path(temporary), closure)
                try:
                    module.validate_runtime_closure(path)
                except module.RuntimeClosureError as error:
                    self.assertEqual(error.code, "invalid_runtime_closure")
                except Exception as error:
                    self.fail(
                        "malformed mount escaped structured validation: "
                        f"{type(error).__name__}: {error}"
                    )
                else:
                    self.fail("malformed mount was accepted")

    def test_validation_rejects_tmpfs_or_resource_limit_drift(self) -> None:
        for field in (
            "tmp_bytes",
            "workspace_bytes",
            "workspace_files",
            "workspace_single_file_bytes",
        ):
            closure = self.discovered()
            closure[field] += 1
            with self.subTest(field=field):
                self.assertEqual(
                    self.validation_code(closure),
                    "resource_limit_drift",
                )

    def test_validation_rejects_equal_value_json_scalar_type_drift(self) -> None:
        mutations = (
            (
                "resource-float",
                lambda closure: closure.__setitem__(
                    "tmp_bytes",
                    float(closure["tmp_bytes"]),
                ),
                "resource_limit_drift",
            ),
            (
                "fd-integer",
                lambda closure: closure["fd_policy"].__setitem__(
                    "close_fds",
                    1,
                ),
                "fd_policy_drift",
            ),
        )
        for label, mutate, expected_code in mutations:
            closure = self.discovered()
            mutate(closure)
            with self.subTest(label=label):
                self.assertEqual(
                    self.validation_code(closure),
                    expected_code,
                )

    def test_cli_freeze_success_and_rejects_output_outside_source_root(
        self,
    ) -> None:
        cli = RUNNER_ROOT / "calibration" / "cli.py"
        environment = {
            **os.environ,
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONPATH": str(RUNNER_ROOT),
        }
        with tempfile.TemporaryDirectory() as temporary:
            source_root = Path(temporary) / "benchmark"
            output = (
                source_root
                / "calibration"
                / "v2"
                / "sandbox-runtime-closure.yaml"
            )
            completed = subprocess.run(
                [
                    sys.executable,
                    str(cli),
                    "freeze-runtime-closure",
                    "--source-root",
                    str(source_root),
                    "--output",
                    str(output),
                ],
                check=False,
                capture_output=True,
                text=True,
                env=environment,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            report = json.loads(completed.stdout)
            self.assertTrue(report["valid"])
            self.assertEqual(
                report["runtime_closure_digest"],
                digest_value(json.loads(output.read_text(encoding="utf-8"))),
            )
            first_bytes = output.read_bytes()
            repeated = subprocess.run(
                [
                    sys.executable,
                    str(cli),
                    "freeze-runtime-closure",
                    "--source-root",
                    str(source_root),
                    "--output",
                    str(output),
                ],
                check=False,
                capture_output=True,
                text=True,
                env=environment,
            )
            self.assertEqual(repeated.returncode, 0, repeated.stderr)
            self.assertEqual(output.read_bytes(), first_bytes)
            self.assertEqual(
                json.loads(repeated.stdout)["runtime_closure_digest"],
                report["runtime_closure_digest"],
            )

            rejected = subprocess.run(
                [
                    sys.executable,
                    str(cli),
                    "freeze-runtime-closure",
                    "--source-root",
                    str(source_root),
                    "--output",
                    str(Path(temporary) / "outside.yaml"),
                ],
                check=False,
                capture_output=True,
                text=True,
                env=environment,
            )
            self.assertEqual(rejected.returncode, 1, rejected.stderr)
            failure = json.loads(rejected.stdout)
            self.assertFalse(failure["valid"])
            self.assertEqual(failure["reason_code"], "output_path_invalid")

            conflict_payload = {"conflict": True}
            conflict_bytes = canonical_bytes(conflict_payload)
            output.write_bytes(conflict_bytes)
            conflict = subprocess.run(
                [
                    sys.executable,
                    str(cli),
                    "freeze-runtime-closure",
                    "--source-root",
                    str(source_root),
                    "--output",
                    str(output),
                ],
                check=False,
                capture_output=True,
                text=True,
                env=environment,
            )
            self.assertEqual(conflict.returncode, 1, conflict.stderr)
            conflict_report = json.loads(conflict.stdout)
            self.assertEqual(
                conflict_report["reason_code"],
                "runtime_closure_freeze_conflict",
            )
            self.assertEqual(output.read_bytes(), conflict_bytes)
            self.assertEqual(
                digest_value(json.loads(output.read_text(encoding="utf-8"))),
                digest_value(conflict_payload),
            )


if __name__ == "__main__":
    unittest.main()
