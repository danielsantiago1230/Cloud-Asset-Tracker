import unittest

from fastapi.testclient import TestClient
from app.main import app


class HealthCheckTest(unittest.TestCase):

    def test_health_endpoint(self):
        with TestClient(app) as client:
            response = client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "healthy"})