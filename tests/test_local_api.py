import unittest
from fastapi.testclient import TestClient

from backend.app.main import app


class LocalApiTests(unittest.TestCase):
    def setUp(self):
        self.client=TestClient(app)

    def test_health_and_workspace_page(self):
        health=self.client.get("/api/health")
        self.assertEqual(health.status_code,200)
        self.assertEqual(health.json()["status"],"ok")
        page=self.client.get("/")
        self.assertEqual(page.status_code,200)
        self.assertIn("Make the story visible",page.text)

    def test_create_and_update_scene_project(self):
        response=self.client.post("/api/projects",json={
            "title":"Test historical short",
            "narration":"A small ship crossed the Atlantic Ocean. The crew reached a distant island.",
            "format":"short",
            "words_per_scene":12,
        })
        self.assertEqual(response.status_code,200,response.text)
        data=response.json()
        project_id=data["project_id"]
        self.assertGreaterEqual(len(data["blueprint"]["scenes"]),1)
        self.assertTrue(data["preview_urls"])
        current=self.client.get("/api/projects/"+project_id)
        self.assertEqual(current.status_code,200)
        updated=self.client.put("/api/projects/"+project_id+"/blueprint",json=data["blueprint"])
        self.assertEqual(updated.status_code,200,updated.text)
        self.assertTrue(updated.json()["saved"])


if __name__=="__main__":
    unittest.main()
