import json
import sys
from pathlib import Path
from unittest import TestCase, main
from unittest.mock import patch, MagicMock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server

class SamplingTests(TestCase):
    def test_failed_snapshot_keeps_last_success_time_and_counters(self):
        m=server.Monitor()
        before=m.get()
        old_time=m.last_sample
        old_cpu=dict(m.previous_cpu)
        old_network=dict(m.previous_net)
        old_history=list(m.history)
        original=server.read
        with patch('server.read',side_effect=lambda path,*args: 'not uptime' if str(path)=='/proc/uptime' else original(path,*args)):
            with self.assertRaises(ValueError):
                m.sample()
        self.assertEqual(m.last_sample,old_time)
        self.assertEqual(m.get()['timestamp'],before['timestamp'])
        self.assertEqual(m.previous_cpu,old_cpu)
        self.assertEqual(m.previous_net,old_network)
        self.assertEqual(list(m.history),old_history)

    def test_removed_network_interfaces_discard_rate_baselines(self):
        m=server.Monitor()
        m.previous_net['vanished0']=(100,200)
        original=server.read
        with patch('server.read',side_effect=lambda path,*args: 'header\nheader' if str(path)=='/proc/net/dev' else original(path,*args)):
            m.sample()
        self.assertEqual(m.previous_net,{})

    def test_hotplugged_cpu_retains_its_linux_identifier(self):
        m=server.Monitor()
        original=server.read
        with patch('server.read',side_effect=lambda path,*args: 'cpu 100 0 0 100 0 0 0 0\ncpu0 50 0 0 50 0 0 0 0\ncpu3 50 0 0 50 0 0 0 0' if str(path)=='/proc/stat' else original(path,*args)):
            m.sample()
        self.assertEqual(m.get()['cpu'].get('coreIds'),[0,3])

    def test_nonfinite_journal_records_do_not_poison_api(self):
        m=server.Monitor()
        with patch('server.command',return_value='\n'.join([json.dumps({'MESSAGE':'bad','__REALTIME_TIMESTAMP':'NaN'}),json.dumps({'MESSAGE':'valid','__REALTIME_TIMESTAMP':'1000000'})])):
            m.refresh_logs()
        json.dumps(m.get(),allow_nan=False)
        self.assertEqual(len(m.logs),1)

    def test_nonfinite_smart_fields_are_json_safe(self):
        result=server.smart_summary({'ata_smart_attributes':{'table':[{'id':5,'value':float('nan'),'raw':{'value':float('inf')}}]}})
        json.dumps(result,allow_nan=False)
        self.assertIsNone(result['attributes'][0]['raw'])

    def test_nvme_low_spare_warns_despite_overall_pass(self):
        result=server.smart_summary({'smart_status':{'passed':True},'nvme_smart_health_information_log':{'available_spare':5,'available_spare_threshold':10}})
        self.assertEqual(result['status'],'warning')

class LaunchTests(TestCase):
    def test_browser_exec_failure_falls_back_and_closes_server(self):
        fake_server=MagicMock();fake_server.server_address=('127.0.0.1',43210)
        worker=MagicMock();worker.is_alive.return_value=False
        with patch('sys.argv',['server.py','--desktop','--demo-preview']),patch('server.ThreadingHTTPServer',return_value=fake_server),patch('server.threading.Thread',return_value=worker),patch('server.shutil.which',return_value='/broken/chromium'),patch('server.subprocess.run',side_effect=OSError('exec failed')),patch('webbrowser.open',return_value=True) as fallback:
            server.main()
        fallback.assert_called_once_with('http://127.0.0.1:43210')
        fake_server.server_close.assert_called_once()

if __name__=='__main__':
    main()
