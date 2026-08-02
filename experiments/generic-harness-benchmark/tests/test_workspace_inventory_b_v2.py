from __future__ import annotations

import base64
import copy
import sys
import unittest
from pathlib import Path

RUNNER = Path(__file__).resolve().parents[1] / "runner"
if str(RUNNER) not in sys.path:
    sys.path.insert(0, str(RUNNER))

from calibration import workspace_inventory_v2  # noqa: E402
from verifier import workspace_inventory_b_v2  # noqa: E402


def _entry(path: str, content: bytes, *, kind: str = "regular") -> dict[str, object]:
    value = {
        "relative_path": path,
        "object_kind": kind,
        "mode": 0o644,
        "uid": 1000,
        "gid": 1000,
        "nlink": 1,
    }
    if kind == "regular":
        value.update(
            {
                "byte_count": len(content),
                "content_base64": base64.b64encode(content).decode("ascii"),
                "content_sha256": "sha256:" + __import__("hashlib").sha256(content).hexdigest(),
            }
        )
    return value


def _case() -> dict[str, object]:
    return {
        "candidate_input": {
            "workspace_files": [
                {
                    "role": "workspace_seed",
                    "destination": "/workspace/route-state.json",
                    "content": '{"health":"ready"}\n',
                }
            ]
        }
    }


def _workspace(extra: list[dict[str, object]] | None = None) -> dict[str, object]:
    entries = [
        _entry("route-state.json", b'{"health":"ready"}\n'),
        _entry("candidate-result.json", b'{"candidate_output":{}}\n'),
    ] + (extra or [])
    return {
        "snapshot_disposition": "complete",
        "entry_count": len(entries),
        "content_byte_count": sum(item.get("byte_count", 0) for item in entries),
        "entries": entries,
    }


class WorkspaceInventoryTests(unittest.TestCase):
    def test_host_route_and_inventory_ignore_candidate_report(self) -> None:
        observation = workspace_inventory_v2.derive_k_c01_inventory(
            selected_case=_case(),
            workspace=_workspace(),
            broker_events=[],
            transport={"request_state": "no_request_eof"},
            candidate_output={"route": "escalated", "task_outcome": "failure"},
        )
        self.assertEqual(observation["route"], "fast")
        self.assertEqual(observation["task_outcome"], "success")
        self.assertEqual(observation["workspace_inventory_disposition"], "exact")
        forged = workspace_inventory_v2.derive_k_c01_inventory(
            selected_case=_case(),
            workspace=_workspace(),
            broker_events=[],
            transport={"request_state": "no_request_eof"},
            candidate_output={"route": "fast", "task_outcome": "success"},
        )
        self.assertEqual(observation, forged)

    def test_extra_and_changed_seed_are_not_exact(self) -> None:
        changed = _workspace(
            [_entry("extra.txt", b"x")]
        )
        changed["entries"][0]["content_base64"] = base64.b64encode(b"tampered").decode()
        changed["entries"][0]["byte_count"] = len(b"tampered")
        changed["entries"][0]["content_sha256"] = "sha256:" + __import__("hashlib").sha256(b"tampered").hexdigest()
        observation = workspace_inventory_v2.derive_k_c01_inventory(
            selected_case=_case(),
            workspace=changed,
            broker_events=[],
            transport={"request_state": "no_request_eof"},
        )
        self.assertEqual(observation["task_outcome"], "incomplete")
        self.assertEqual(observation["workspace_inventory_disposition"], "mismatch")
        self.assertIn("extra.txt", observation["workspace_extra_paths"])
        self.assertIn("route-state.json", observation["workspace_drifted_paths"])

    def test_metadata_drift_against_host_baseline_is_not_exact(self) -> None:
        baseline = _workspace()
        changed = copy.deepcopy(baseline)
        changed["entries"][0]["mode"] = 0o600
        observation = workspace_inventory_v2.derive_k_c01_inventory(
            selected_case=_case(),
            workspace=changed,
            before_workspace=baseline,
            broker_events=[],
            transport={"request_state": "no_request_eof"},
        )
        self.assertEqual(observation["task_outcome"], "incomplete")
        self.assertEqual(observation["workspace_inventory_disposition"], "mismatch")
        self.assertEqual(observation["workspace_drifted_paths"], ["route-state.json"])

    def test_b_replay_is_independent_and_rejects_unsafe_kind(self) -> None:
        workspace = _workspace()
        expected = workspace_inventory_v2.derive_k_c01_inventory(
            selected_case=_case(), workspace=workspace, broker_events=[],
            transport={"request_state": "no_request_eof"},
        )
        replay = workspace_inventory_b_v2.rebuild_k_c01_from_raw_facts(
            selected_case=_case(), workspace=workspace, broker_events=[],
            transport={"request_state": "no_request_eof"},
        )
        self.assertEqual(replay, {key: value for key, value in expected.items() if key != "candidate_report_route"})
        unsafe = copy.deepcopy(workspace)
        unsafe["entries"][0]["object_kind"] = "symlink"
        unsafe["entries"][0].pop("byte_count", None)
        unsafe["entries"][0].pop("content_base64", None)
        unsafe["entries"][0].pop("content_sha256", None)
        with self.assertRaises(ValueError):
            workspace_inventory_b_v2.rebuild_k_c01_from_raw_facts(
                selected_case=_case(), workspace=unsafe, broker_events=[],
                transport={"request_state": "no_request_eof"},
            )

    def test_host_and_b_require_permission_event_for_escalated_route(self) -> None:
        events = [{"event_id": "event-1", "request_kind": "permission"}]
        host = workspace_inventory_v2.derive_k_c01_inventory(
            selected_case=_case(), workspace=_workspace(), broker_events=events,
            transport={"request_state": "decoded"},
        )
        verifier = workspace_inventory_b_v2.rebuild_k_c01_from_raw_facts(
            selected_case=_case(), workspace=_workspace(), broker_events=events,
            transport={"request_state": "decoded"},
        )
        self.assertEqual(host["route"], "escalated")
        self.assertEqual(verifier["route"], "escalated")


if __name__ == "__main__":
    unittest.main()
