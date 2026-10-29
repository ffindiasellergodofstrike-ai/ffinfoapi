import unittest
import json
from app import app
from Api.Account import get_garena_token, get_major_login
from Utilities.until import load_accounts


class TestAPI(unittest.TestCase):

    def setUp(self):
        self.client = app.test_client()

    def test_health_check(self):
        response = self.client.get('/health')
        self.assertEqual(response.status_code, 200)

    def test_schema_status(self):
        response = self.client.get('/schema/status')
        self.assertEqual(response.status_code, 200)

    def test_get_player_personal_show_valid(self):
        response = self.client.get('/get_player_personal_show?server=ind&uid=1633864660')
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertIn('basicinfo', data)
        self.assertEqual(data['basicinfo']['accountid'], '1633864660')

    def test_get_player_personal_show_missing_uid(self):
        response = self.client.get('/get_player_personal_show?server=ind')
        self.assertEqual(response.status_code, 400)
        data = response.get_json()
        self.assertEqual(data['code'], 'MISSING_UID')

    def test_get_player_stats_valid(self):
        response = self.client.get('/get_player_stats?server=ind&uid=1633864660')
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data['success'])


if __name__ == '__main__':
    unittest.main()
