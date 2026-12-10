#!/usr/bin/env python3
"""IronWatch: read-only Linux telemetry. Python 3.10+, no required packages."""
import argparse
import collections
import csv
import math
import json
import mimetypes
import os
from pathlib import Path
import platform
import shutil
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

ROOT = Path(__file__).parent


def read(path, default=''):
    try:
        return Path(path).read_text().strip()
    except (OSError, UnicodeError):
        return default


def command(args, timeout=4):
    try:
        result = subprocess.run(args, capture_output=True, text=True, errors="replace", timeout=timeout)
        return result.stdout
    except (OSError, subprocess.TimeoutExpired):
        return ''


def number(value):
    """Unavailable or non-finite device fields must remain absent, not NaN."""
    try:
        result = float(value)
        return result if math.isfinite(result) else None
    except (TypeError, ValueError, OverflowError):
        return None


def finite_json(value):
    """Retain vendor fields, but never emit non-standard JSON numbers."""
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {k: finite_json(v) for k, v in value.items()}
    if isinstance(value, list):
        return [finite_json(v) for v in value]
    return value


def mapping(value):
    return value if isinstance(value, dict) else {}


def records(value):
    return [v for v in value if isinstance(v, dict)] if isinstance(value, list) else []


def smart_summary(raw):
    """Normalize smartctl JSON without treating missing data as healthy."""
    raw = finite_json(mapping(raw))
    nvme = mapping(raw.get('nvme_smart_health_information_log'))
    attrs = records(mapping(raw.get('ata_smart_attributes')).get('table'))
    status = mapping(raw.get('smart_status')).get('passed')
    wear = number(nvme.get('percentage_used'))
    remaining = max(0, min(100, 100-wear)) if wear is not None and wear >= 0 else None
    rows = [{'id': a.get('id'), 'name': str(a.get('name') or '').replace('_', ' '),
             'raw': mapping(a.get('raw')).get('string', mapping(a.get('raw')).get('value')),
             'value': a.get('value'), 'threshold': a.get('thresh'),
             'failed': a.get('when_failed') not in (None, '', '-')}
            for a in attrs]
    for key, label in [('critical_warning', 'Critical warning'), ('available_spare', 'Available spare (%)'),
                       ('available_spare_threshold', 'Spare warning threshold (%)'),
                       ('percentage_used', 'Endurance used (%)'), ('media_errors', 'Media errors'),
                       ('unsafe_shutdowns', 'Unsafe shutdowns')]:
        value = number(nvme.get(key))
        if value is not None:
            rows.append({'id': 'NVMe', 'name': label, 'raw': value, 'value': None, 'threshold': None,
                         'failed': key in ('critical_warning', 'media_errors') and value > 0})
    def attribute(identifier):
        return next((number(mapping(a.get('raw')).get('value')) for a in attrs if a.get('id') == identifier), None)
    bad, pending, uncorrectable = attribute(5), attribute(197), attribute(198)
    spare, threshold = number(nvme.get('available_spare')), number(nvme.get('available_spare_threshold'))
    low_spare = spare is not None and threshold is not None and spare < threshold
    warning = low_spare or any(r['failed'] for r in rows) or any(v is not None and v > 0 for v in (bad, pending, uncorrectable)) or (wear is not None and wear >= 100)
    return {'status': 'critical' if status is False else ('warning' if warning else ('healthy' if status is True else 'unavailable')),
            'temperature': number(mapping(raw.get('temperature')).get('current', nvme.get('temperature'))),
            'hours': number(mapping(raw.get('power_on_time')).get('hours', nvme.get('power_on_hours'))),
            'remaining': remaining, 'badSectors': bad, 'pendingSectors': pending, 'uncorrectableSectors': uncorrectable,
            'attributes': rows, 'message': '; '.join(str(m.get('string') or '') for m in records(raw.get('messages')))}


class Monitor:
    def __init__(self):
        self.lock = threading.Lock()
        self.previous_cpu = {}
        self.previous_net = {}
        self.previous_time = time.monotonic()
        self.history = collections.deque(maxlen=90)
        self.drives = []
        self.logs = []
        self.snapshot = {}
        self.last_sample = time.monotonic()
        try:
            self.os_name = platform.freedesktop_os_release().get('PRETTY_NAME', 'Linux')
        except OSError:
            self.os_name = 'Linux' 
        self.model = next((line.split(':', 1)[1].strip() for line in read('/proc/cpuinfo').splitlines() if line.startswith('model name')), platform.machine())
        self.sample()

    def temperatures(self):
        values = []
        for path in Path('/sys/class/hwmon').glob('hwmon*/temp*_input'):
            try:
                value = float(read(path)) / 1000
                if -20 < value < 160:
                    values.append({'name': read(path.with_name(path.name.replace('_input', '_label')), read(path.parent / 'name', 'Sensor')), 'source': read(path.parent / 'name', 'Sensor'), 'value': value})
            except ValueError:
                pass
        return values

    def gpu(self):
        if shutil.which('nvidia-smi'):
            output = command(['nvidia-smi', '--query-gpu=name,utilization.gpu,temperature.gpu,memory.used,memory.total', '--format=csv,noheader,nounits'])
            for fields in csv.reader(output.splitlines()):
                if len(fields) != 5:
                    continue
                name, use, temp, used, total = (field.strip() for field in fields)
                usage, temperature, used, total = map(number, (use, temp, used, total))
                return {'name': name, 'usage': max(0, min(100, usage)) if usage is not None else None,
                        'temperature': temperature, 'used': used*1048576 if used is not None else None,
                        'total': total*1048576 if total is not None else None}
        for path in Path('/sys/class/drm').glob('card[0-9]*/device/gpu_busy_percent'):
            usage = number(read(path))
            if usage is not None:
                return {'name': 'AMD / DRM graphics', 'usage': max(0, min(100, usage)), 'temperature': None, 'used': None, 'total': None}
        return {'name': 'No accessible GPU', 'usage': None, 'temperature': None, 'used': None, 'total': None}

    def scan_drives(self):
        try:
            blocks = records(mapping(json.loads(command(['lsblk', '--json', '--bytes', '--nodeps', '-o', 'NAME,MODEL,SIZE,ROTA,TYPE']))).get('blockdevices'))
        except ValueError:
            blocks = []
        drives = []
        for block in blocks:
            if block.get('type') != 'disk' or not isinstance(block.get('name'), str):
                continue
            device = '/dev/' + block['name']
            data = {}
            message = 'Install smartmontools to read drive health.'
            if shutil.which('smartctl'):
                try:
                    data = json.loads(command(['smartctl', '-a', '-j', device]))
                    message = 'SMART unavailable. Device access or controller support is required.'
                except ValueError:
                    message = 'SMART read timed out or returned no data.'
            info = smart_summary(data)
            if not info['message'] and info['status'] == 'unavailable':
                info['message'] = message
            drives.append({**info, 'id': block['name'], 'device': device, 'name': (block.get('model') or block['name']).strip(), 'size': number(block.get('size')), 'kind': 'HDD' if block.get('rota') in (True, 1, '1') else 'SSD / NVMe'})
        with self.lock:
            self.drives = drives

    def refresh_logs(self):
        output = command(['journalctl', '-n', '70', '--no-pager', '-o', 'json', '--quiet'])
        logs = []
        for line in output.splitlines():
            try:
                row = mapping(json.loads(line))
                message = row.get('MESSAGE')
                if not isinstance(message, str):
                    continue
                priority = int(row.get('PRIORITY', 6))
                timestamp = number(row.get('__REALTIME_TIMESTAMP'))
                if timestamp is None or timestamp < 0:
                    continue
                logs.append({'time': timestamp/1e6,
                             'level': 'error' if priority <= 3 else ('warning' if priority == 4 else 'info'),
                             'source': row.get('SYSLOG_IDENTIFIER', row.get('_COMM', 'system')), 'message': message})
            except (ValueError, TypeError, OverflowError):
                continue
        with self.lock:
            self.logs = list(reversed(logs))

    def sample(self):
        now = time.monotonic()
        elapsed = max(0.01, now-self.previous_time)
        cpus = {}
        next_cpu = {}
        next_net = {}
        for line in read('/proc/stat').splitlines():
            parts = line.split()
            if not parts or not parts[0].startswith('cpu'):
                continue
            # Guest time is already included in user/nice.
            nums = list(map(int, parts[1:9]))
            total, idle = sum(nums), nums[3]+nums[4]
            old = self.previous_cpu.get(parts[0])
            cpus[parts[0]] = max(0, min(100, round(100*(1-(idle-old[1])/(total-old[0])), 1))) if old and total > old[0] else 0
            next_cpu[parts[0]] = (total, idle)
        if 'cpu' not in cpus:
            raise ValueError('CPU counters unavailable')
        mem = {line.split(':')[0]: int(line.split()[1])*1024 for line in read('/proc/meminfo').splitlines()}
        total = mem.get('MemTotal', 0)
        if total <= 0:
            raise ValueError('Memory counters unavailable')
        available = max(0, min(total, mem.get('MemAvailable', mem.get('MemFree', 0))))
        disk = shutil.disk_usage('/')
        interfaces = []
        for line in read('/proc/net/dev').splitlines()[2:]:
            name, values = line.split(':', 1)
            name = name.strip()
            if name == 'lo':
                continue
            fields = values.split()
            rx, tx = int(fields[0]), int(fields[8])
            old = self.previous_net.get(name, (rx, tx))
            interfaces.append({'name': name, 'rx': max(0, (rx-old[0])/elapsed), 'tx': max(0, (tx-old[1])/elapsed), 'received': rx, 'sent': tx, 'state': read('/sys/class/net/'+name+'/operstate', 'unknown')})
            next_net[name] = (rx, tx)
        temperatures = self.temperatures()
        cpu_temps = [t['value'] for t in temperatures if t.get('source') in ('coretemp', 'k10temp', 'zenpower', 'cpu_thermal') or ('gpu' not in t['name'].lower() and any(k in t['name'].lower() for k in ('package', 'tctl', 'cpu')))]
        gpu = self.gpu()
        point = {'time': time.time(), 'cpu': cpus.get('cpu', 0), 'memory': round((total-available)/total*100, 1) if total else 0, 'gpu': gpu['usage'], 'storage': round(disk.used/disk.total*100, 1), 'rx': sum(x['rx'] for x in interfaces), 'tx': sum(x['tx'] for x in interfaces)}
        snapshot = {'mode': 'live', 'timestamp': time.time(), 'host': platform.node(), 'os': self.os_name, 'kernel': platform.release(), 'architecture': platform.machine(), 'uptime': float(read('/proc/uptime', '0').split()[0]),
                'cpu': {'name': self.model, 'usage': point['cpu'], 'cores': [v for k,v in cpus.items() if k != 'cpu'], 'coreIds': [int(k[3:]) for k in cpus if k != 'cpu'], 'temperature': max(cpu_temps) if cpu_temps else None, 'load': list(os.getloadavg())},
                'memory': {'total': total, 'used': total-available, 'available': available, 'cached': mem.get('Cached', 0), 'swapTotal': mem.get('SwapTotal', 0), 'swapUsed': mem.get('SwapTotal', 0)-mem.get('SwapFree', 0), 'usage': point['memory']},
                'gpu': gpu, 'storage': {'total': disk.total, 'used': disk.used, 'free': disk.free, 'usage': round(disk.used/disk.total*100, 1), 'mount': '/'},
                'network': interfaces, 'temperatures': temperatures, 'history': (list(self.history)+[point])[-90:]}
        # Commit the entire sample only after every read and conversion succeeds.
        with self.lock:
            self.snapshot = snapshot
            self.history.append(point)
            self.previous_cpu = next_cpu
            self.previous_net = next_net
            self.previous_time = now
            self.last_sample = time.monotonic()

    def get(self):
        with self.lock:
            return {**self.snapshot, 'drives': self.drives, 'logs': self.logs, 'sampleAgeSeconds': max(0, time.monotonic()-self.last_sample)}

    def run(self):
        while True:
            try:
                self.sample()
            except Exception as exc:
                print('Telemetry sample failed:', exc, flush=True)
            time.sleep(2)

    def slow_loop(self):
        while True:
            for refresh, field in ((self.scan_drives, 'drives'), (self.refresh_logs, 'logs')):
                try:
                    refresh()
                except Exception as exc:
                    # Never keep reporting an old healthy scan after a failed refresh.
                    with self.lock:
                        setattr(self, field, [])
                    print(f'{field} refresh failed: {exc}', flush=True)
            time.sleep(30)


def make_handler(monitor):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if monitor:
                # Loopback binding alone does not prevent browser DNS rebinding.
                try:
                    host = urlparse('//'+self.headers.get('Host', ''))
                    allowed = {'127.0.0.1', 'localhost', self.server.server_address[0]}
                    if host.hostname not in allowed or host.port not in (None, self.server.server_address[1]):
                        self.send_error(403, 'Unrecognized host')
                        return
                    origin = self.headers.get('Origin')
                    if origin and origin != 'http://'+self.headers.get('Host', ''):
                        self.send_error(403, 'Cross-origin access is not allowed')
                        return
                except ValueError:
                    self.send_error(400, 'Invalid host')
                    return
            route = urlparse(self.path).path
            if route == '/api/telemetry':
                body = json.dumps(finite_json(monitor.get()) if monitor else {'demoOnly': True}, allow_nan=False).encode()
                mime = 'application/json'
            else:
                name = 'index.html' if route == '/' else route.lstrip('/')
                path = (ROOT / 'static' / name).resolve()
                if not path.is_relative_to((ROOT/'static').resolve()) or not path.is_file():
                    self.send_error(404)
                    return
                body = path.read_bytes()
                mime = mimetypes.guess_type(path)[0] or 'application/octet-stream'
            self.send_response(200)
            self.send_header('Content-Type', mime)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store' if route.startswith('/api') else 'no-cache')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Content-Security-Policy', "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self'; img-src 'self' data:; font-src 'self'; connect-src 'self'; frame-ancestors 'self'")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass
    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=None, help='Browser default: 3000; desktop default: a free port')
    parser.add_argument('--desktop', action='store_true', help='Open a dedicated Chromium application window')
    parser.add_argument('--demo-preview', action='store_true', help='Serve the simulated showcase only; never collect host telemetry')
    args = parser.parse_args()
    if args.port is None:
        args.port = 0 if args.desktop else 3000
    if not 0 <= args.port <= 65535:
        parser.error('--port must be between 0 and 65535')
    monitor = None if args.demo_preview else Monitor()
    try:
        server = ThreadingHTTPServer((args.host, args.port), make_handler(monitor))
    except OSError as exc:
        parser.exit(1, f'Cannot listen on {args.host}:{args.port}: {exc}. Try a different --port.\n')
    if monitor:
        threading.Thread(target=monitor.run, daemon=True).start()
        threading.Thread(target=monitor.slow_loop, daemon=True).start()
    args.port = server.server_address[1]
    print(f'IronWatch is listening on http://{args.host}:{args.port}', flush=True)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        if args.desktop:
            import tempfile
            import webbrowser
            url_host = '127.0.0.1' if args.host in ('0.0.0.0', 'localhost') else args.host
            url = f'http://{url_host}:{args.port}'
            browser = next((shutil.which(x) for x in ('chromium', 'chromium-browser', 'google-chrome') if shutil.which(x)), None)
            if browser:
                try:
                    with tempfile.TemporaryDirectory(prefix='ironwatch-') as profile:
                        result = subprocess.run([browser, '--app='+url, '--user-data-dir='+profile, '--window-size=1440,1000', '--no-first-run'])
                    if result.returncode == 0:
                        return
                except OSError as exc:
                    print(f'Browser launch failed: {exc}', flush=True)
                print('Dedicated browser window failed; opening the default browser.', flush=True)
            try:
                if not webbrowser.open(url):
                    print(f'Open {url} in a browser to use IronWatch.', flush=True)
            except webbrowser.Error:
                print(f'Open {url} in a browser to use IronWatch.', flush=True)
        while worker.is_alive():
            worker.join(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        server.shutdown()
        server.server_close()



if __name__ == '__main__':
    main()
