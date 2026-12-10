"""Loopback HTTP integration checks; no real host telemetry is collected."""
import json
from pathlib import Path
import subprocess
import sys
import threading
from urllib.request import Request, urlopen
from urllib.error import HTTPError
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import ThreadingHTTPServer, make_handler

class FixtureMonitor:
    def get(self):
        return {'mode':'live','sentinel':'local fixture'}

def request(port,path='/',headers=None):
    try:
        with urlopen(Request(f'http://127.0.0.1:{port}{path}',headers=headers or {}),timeout=3) as response:
            return response.status,response.read()
    except HTTPError as error:
        return error.code,error.read()

for monitor in (FixtureMonitor(),None):
    server=ThreadingHTTPServer(('127.0.0.1',0),make_handler(monitor))
    worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
    port=server.server_address[1]
    try:
        status,body=request(port,'/api/telemetry')
        assert status==200
        assert json.loads(body)==({'mode':'live','sentinel':'local fixture'} if monitor else {'demoOnly':True})
        assert request(port,'/api/telemetry',{'Host':f'untrusted.example:{port}'})[0]==(403 if monitor else 200)
        assert request(port,'/api/telemetry',{'Origin':'https://untrusted.example'})[0]==(403 if monitor else 200)
        assert request(port,'/../server.py')[0]==404
        assert request(port,'/%2e%2e/server.py')[0]==404
        assert request(port,'/api/telemetry',{'Host':f'localhost:{port}','Origin':f'http://localhost:{port}'})[0]==200
        result=subprocess.run([sys.executable,str(Path(__file__).resolve().parents[1]/'server.py'),'--demo-preview','--port',str(port)],capture_output=True,text=True,timeout=5)
        assert result.returncode==1
        assert 'Cannot listen' in result.stderr
        assert 'Traceback' not in result.stderr
    finally:
        server.shutdown();server.server_close();worker.join()
print('PASS: local access, Host/Origin protection, preview isolation, traversal rejection, and clean occupied-port failure.')
