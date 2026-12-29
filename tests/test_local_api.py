import unittest

from backend.app.main import app


class LocalApiTests(unittest.TestCase):
    def test_local_api_exposes_required_production_routes(self):
        paths={route.path for route in app.routes}
        self.assertIn("/api/health",paths)
        self.assertIn("/api/projects",paths)
        self.assertIn("/api/projects/{project_id}/voiceover",paths)
        self.assertIn("/api/projects/{project_id}/render",paths)
        self.assertIn("/api/projects/{project_id}/video",paths)

    def test_app_is_local_production_workspace(self):
        self.assertEqual(app.title,"Auto Survival Engine")


if __name__=="__main__":
    unittest.main()
