"""Offline unit tests for the MIDCRUSH-JARVIS 5.0 FastAPI + WebSocket engine bridge."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ENGINE_DIR = Path(__file__).resolve().parent.parent / "engine"
if str(ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(ENGINE_DIR))

from bridge.agents_hub import AgentsHub
from bridge.connectors import ConnectionsManager
from bridge.database import LocalDatabase
from bridge.os_bridge import get_preserved_capabilities, get_system_telemetry
from bridge.workflows import _topo_sort


class TestJarvis5Bridge(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db = LocalDatabase(Path(self.tmp.name) / "test_jarvis5.db")
        self.agents = AgentsHub()
        self.conns = ConnectionsManager(self.db)

    def tearDown(self) -> None:
        self.conns.stop_poller()
        self.tmp.cleanup()

    def test_five_core_agents_present(self) -> None:
        agents = self.agents.list_agents()
        ids = {a["id"] for a in agents}
        for required in ("image", "copywriter", "researcher", "publisher", "general"):
            self.assertIn(required, ids)
        self.assertGreaterEqual(len(agents), 5)

    def test_catalog_exceeds_150_apps(self) -> None:
        apps = self.conns.list_apps()
        self.assertGreaterEqual(len(apps), 150)

    def test_connect_and_disconnect_app(self) -> None:
        res = self.conns.connect("notion", "Test Workspace")
        self.assertEqual(res["status"], "connected")
        snap = self.conns.network_graph_snapshot()
        self.assertTrue(any(n["id"] == "notion" and n["status"] == "connected" for n in snap["nodes"]))

        res2 = self.conns.disconnect("notion")
        self.assertEqual(res2["status"], "disconnected")

    def test_mcp_and_approvals(self) -> None:
        srv = self.db.add_mcp_server("Notion MCP", "stdio", "npx", ["-y", "@notionhq/mcp-server"])
        self.assertEqual(len(self.db.list_mcp_servers()), 1)
        self.assertTrue(self.db.delete_mcp_server(srv["id"]))

        appr = self.db.create_approval("workflow_publish", "Publish Instagram Post", "Confirm publish", "instagram")
        self.assertEqual(len(self.db.list_approvals("pending")), 1)
        resolved = self.db.resolve_approval(appr["id"], True)
        self.assertIsNotNone(resolved)
        self.assertEqual(resolved["status"], "approved")
        self.assertEqual(len(self.db.list_approvals("pending")), 0)

    def test_workflows_and_topo_sort(self) -> None:
        templates = self.db.list_workflows()
        self.assertGreaterEqual(len(templates), 3)
        wf = templates[0]
        ordered = _topo_sort(wf["nodes"], wf["edges"])
        self.assertEqual(len(ordered), len(wf["nodes"]))

    def test_preserved_capabilities_and_telemetry(self) -> None:
        caps = get_preserved_capabilities()
        self.assertGreaterEqual(caps["actions_count"], 25)
        self.assertGreaterEqual(caps["plugins_count"], 15)
        self.assertTrue(caps["features"]["window_control_by_name"])
        self.assertTrue(caps["features"]["uia_first_screen_agent"])
        self.assertTrue(caps["features"]["dpapi_secret_store"])

        tel = get_system_telemetry()
        self.assertIn("cpu_percent", tel)
        self.assertIn("disk_percent", tel)

    def test_executor_unsupported_and_safe_failure(self) -> None:
        from bridge.executor import execute_os_action

        res = execute_os_action("unsupported_op", "notepad")
        self.assertFalse(res["ok"])
        self.assertIn("Unsupported", res["result"])

        # Invoking list_windows must never raise even when OS dependencies are absent
        win_res = execute_os_action("list_windows")
        self.assertIn("ok", win_res)
        self.assertIn("result", win_res)

    def test_workflow_resume_cancel(self) -> None:
        from bridge.workflows import WorkflowRunner

        runner = WorkflowRunner(self.db, self.agents)
        wf = self.db.get_workflow("wf_social_publisher")
        assert wf is not None
        run = {
            "id": "run_test_resume",
            "workflow_id": wf["id"],
            "workflow_name": wf["name"],
            "status": "waiting_approval",
            "current_node_id": "s4",
            "log": [],
            "output_summary": "",
            "started_at": 1.0,
            "finished_at": None,
        }
        self.db.record_workflow_run(run)
        cancelled = runner.resume_after_approval("run_test_resume", wf["id"], "s4", approved=False)
        self.assertIsNotNone(cancelled)
        self.assertEqual(cancelled["status"], "cancelled")

    def test_provider_key_status_never_exposes_secrets(self) -> None:
        from bridge.server import _provider_key_status

        status = _provider_key_status()
        for key in ("gemini", "openai", "composio", "browserbase", "supabase", "dpapi_available"):
            self.assertIsInstance(status[key], bool)


if __name__ == "__main__":
    unittest.main()
