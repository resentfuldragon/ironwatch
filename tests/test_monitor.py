import sys
from pathlib import Path
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from server import smart_summary, Monitor

class SmartTests(unittest.TestCase):
    def test_missing_smart_is_not_healthy(self):
        result = smart_summary({})
        self.assertEqual(result['status'], 'unavailable')
        self.assertIsNone(result['remaining'])
        self.assertIsNone(result['temperature'])

    def test_failed_status_overrides_no_bad_attributes(self):
        self.assertEqual(smart_summary({'smart_status': {'passed': False}})['status'], 'critical')

    def test_pending_sectors_warn_even_when_overall_passes(self):
        result = smart_summary({'smart_status': {'passed': True}, 'ata_smart_attributes': {'table': [
            {'id': 197, 'name': 'Current_Pending_Sector', 'raw': {'value': 3}, 'when_failed': '-'}]}})
        self.assertEqual(result['status'], 'warning')
        self.assertEqual(result['pendingSectors'], 3)
        self.assertFalse(result['attributes'][0]['failed'])

    def test_nvme_wear_and_errors(self):
        result = smart_summary({'smart_status': {'passed': True}, 'nvme_smart_health_information_log': {
            'percentage_used': 104, 'media_errors': 2, 'temperature': 48, 'power_on_hours': 4500}})
        self.assertEqual(result['remaining'], 0)
        self.assertEqual(result['status'], 'warning')
        self.assertEqual(result['temperature'], 48)
        self.assertEqual(result['hours'], 4500)

    def test_healthy_nvme(self):
        result = smart_summary({'smart_status': {'passed': True}, 'nvme_smart_health_information_log': {'percentage_used': 4}})
        self.assertEqual(result['remaining'], 96)
        self.assertEqual(result['status'], 'healthy')

    def test_permission_message_preserved(self):
        result = smart_summary({'messages': [{'string': 'Permission denied'}]})
        self.assertEqual(result['status'], 'unavailable')
        self.assertEqual(result['message'], 'Permission denied')

class TelemetryTests(unittest.TestCase):
    def test_linux_snapshot_is_consistent(self):
        m = Monitor()
        m.sample()
        d = m.get()
        self.assertGreater(len(d['cpu']['cores']), 0)
        self.assertGreaterEqual(d['cpu']['usage'], 0)
        self.assertLessEqual(d['cpu']['usage'], 100)
        self.assertEqual(d['memory']['used'] + d['memory']['available'], d['memory']['total'])
        self.assertLessEqual(d['storage']['used'] + d['storage']['free'], d['storage']['total'])
        self.assertEqual(d['mode'], 'live')
        self.assertEqual(len(d['history']), 2)

if __name__ == '__main__':
    unittest.main()
