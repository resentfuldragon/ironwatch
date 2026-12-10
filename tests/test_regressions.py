import importlib.util
import sys
from pathlib import Path
from unittest import TestCase, main
from unittest.mock import patch
import json

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server

class CollectorRegressions(TestCase):
    def test_partial_nvidia_fields_preserve_valid_readings(self):
        monitor = server.Monitor.__new__(server.Monitor)
        with patch('server.shutil.which', return_value='/usr/bin/nvidia-smi'), patch('server.command', return_value='NVIDIA Test, 35, [N/A], 512, 8192\n'):
            result = monitor.gpu()
        self.assertEqual(result['usage'], 35)
        self.assertEqual(result['used'], 512 * 1048576)
        self.assertIsNone(result['temperature'])

    def test_nonfinite_gpu_values_do_not_break_json(self):
        monitor = server.Monitor.__new__(server.Monitor)
        with patch('server.shutil.which', return_value='/usr/bin/nvidia-smi'), patch('server.command', return_value='NVIDIA Test, NaN, 42, 512, 8192\n'):
            result = monitor.gpu()
        json.dumps(result, allow_nan=False)
        self.assertIsNone(result['usage'])

    def test_null_smart_sections_are_unavailable(self):
        result = server.smart_summary({'smart_status': None, 'ata_smart_attributes': None, 'nvme_smart_health_information_log': None})
        self.assertEqual(result['status'], 'unavailable')

    def test_offline_uncorrectable_sectors_warn(self):
        result = server.smart_summary({'smart_status': {'passed': True}, 'ata_smart_attributes': {'table': [{'id':198,'name':'Offline_Uncorrectable','raw':{'value':4}}]}})
        self.assertEqual(result['status'], 'warning')

    def test_missing_os_release_does_not_prevent_startup(self):
        with patch('server.platform.freedesktop_os_release', side_effect=OSError('missing')):
            monitor = server.Monitor()
        self.assertEqual(monitor.get()['os'], 'Linux')

    def test_sensor_labels_do_not_confuse_gpu_core_with_cpu(self):
        monitor = server.Monitor()
        with patch.object(monitor, 'temperatures', return_value=[{'name':'GPU core','source':'amdgpu','value':95}, {'name':'Package id 0','source':'coretemp','value':42}]):
            monitor.sample()
        self.assertEqual(monitor.get()['cpu']['temperature'], 42)

    def test_smartctl_null_does_not_stop_other_drives(self):
        monitor = server.Monitor()
        blocks = {'blockdevices':[{'name':'sda','type':'disk','rota':'0','size':100}, {'name':'sdb','type':'disk','rota':True,'size':100}]}
        with patch('server.shutil.which',return_value='/usr/bin/smartctl'), patch('server.command',side_effect=[json.dumps(blocks), 'null', '{"smart_status":{"passed":true}}']):
            monitor.scan_drives()
        self.assertEqual(len(monitor.drives),2)
        self.assertEqual(monitor.drives[0]['status'],'unavailable')
        self.assertEqual(monitor.drives[0]['kind'],'SSD / NVMe')
        self.assertEqual(monitor.drives[1]['status'],'healthy')

    def test_bad_journal_record_does_not_stop_refresh(self):
        monitor = server.Monitor()
        with patch('server.command', return_value='null\n'+json.dumps({'MESSAGE':'valid', '__REALTIME_TIMESTAMP':'1000000'})):
            monitor.refresh_logs()
        self.assertEqual(monitor.logs[0]['message'],'valid')


class RuntimeRegressions(TestCase):
    def test_desktop_uses_free_port_and_starts_before_browser(self):
        from unittest.mock import MagicMock
        fake_server = MagicMock()
        fake_server.server_address = ('127.0.0.1', 45271)
        worker = MagicMock()
        with patch('sys.argv', ['server.py', '--desktop', '--demo-preview']), patch('server.ThreadingHTTPServer', return_value=fake_server) as constructor, patch('server.threading.Thread', return_value=worker), patch('server.shutil.which', return_value='/usr/bin/chromium'), patch('server.subprocess.run') as launch:
            def started(args):
                worker.start.assert_called_once()
                self.assertIn('--app=http://127.0.0.1:45271', args)
                result=MagicMock()
                result.returncode=0
                return result
            launch.side_effect=started
            server.main()
        self.assertEqual(constructor.call_args.args[0],('127.0.0.1',0))
        fake_server.shutdown.assert_called_once()
        fake_server.server_close.assert_called_once()

    def test_failed_drive_scan_does_not_kill_log_updates(self):
        monitor=server.Monitor()
        with patch.object(monitor,'scan_drives',side_effect=[ValueError('bad device'),None]) as drives, patch.object(monitor,'refresh_logs') as logs, patch('server.time.sleep',side_effect=[None,KeyboardInterrupt]):
            with self.assertRaises(KeyboardInterrupt):
                monitor.slow_loop()
        self.assertEqual(drives.call_count,2)
        self.assertEqual(logs.call_count,2)

    def test_stalled_snapshot_reports_age(self):
        monitor=server.Monitor()
        with patch('server.time.monotonic',return_value=monitor.last_sample+90):
            self.assertAlmostEqual(monitor.get()['sampleAgeSeconds'],90)

if __name__ == '__main__':
    main()
