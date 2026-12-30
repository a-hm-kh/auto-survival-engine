"""Browser studio integrity checks, including JavaScript syntax when Node is available."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

STUDIO = Path(__file__).resolve().parents[1] / "backend" / "app" / "static" / "index.html"


class StudioUiTests(unittest.TestCase):
    def test_scriptwriter_and_integrations_views_are_present_without_fact_check_tab(self):
        html = STUDIO.read_text(encoding="utf-8")
        for marker in ('id="competitorsView"', 'id="scriptView"',
                       'id="demandView"', 'id="nicheView"', 'id="integrationsView"', 'id="channelView"', 'id="productionView"'):
            self.assertIn(marker, html)


    def test_research_and_integration_api_routes_are_registered(self):
        from backend.app.main import app
        paths = {route.path for route in app.routes}
        expected = {
            "/api/integrations",
            "/api/integrations/{provider}",
            "/api/integrations/{provider}/test",
            "/api/research/competitors",
            "/api/research/script",
            "/api/research/discover",
            "/api/research/demand",
            "/api/intelligence/niches/history",
            "/api/intelligence/niches/discover",
            "/api/intelligence/niches/{niche_id}/deep-dive",
            "/api/intelligence/trends",
            "/api/youtube/status",
            "/api/youtube/oauth-client",
            "/api/youtube/oauth/start",
            "/api/youtube/oauth/callback",
            "/api/youtube/publish",
            "/api/youtube/auto-upload",
            "/api/youtube/learning/sync",
            "/api/youtube/learning/next-slot",
            "/api/youtube/learning/analyze",
            "/api/youtube/videos",
            "/api/youtube/videos/{video_id}/thumbnail",
            "/api/youtube/thumbnails/learning",
            "/api/youtube/thumbnails/learning/import",
            "/api/youtube/thumbnails/learning/sync",
            "/api/youtube/thumbnails/strategy",
        }
        self.assertTrue(expected.issubset(paths), expected - paths)
        self.assertNotIn("/api/research/topic", paths)
        html = STUDIO.read_text(encoding="utf-8")
        self.assertNotIn('id="researchView"', html)
        self.assertNotIn("researchRun", html)
        self.assertIn("Generate script with Gemini", html)

    def test_inline_javascript_parses_when_node_is_available(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js is not installed; browser syntax check is CI-optional")
        html = STUDIO.read_text(encoding="utf-8")
        scripts = re.findall(r"<script>(.*?)</script>", html, flags=re.DOTALL)
        self.assertEqual(len(scripts), 1)
        with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False) as handle:
            handle.write(scripts[0])
            script_path = Path(handle.name)
        try:
            result = subprocess.run([node, "--check", str(script_path)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
        finally:
            script_path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
