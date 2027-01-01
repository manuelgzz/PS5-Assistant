import json
import os
from pathlib import Path
import socket
import subprocess
import threading
import unittest

BIN = Path("build/ps5-assistant-mqtt-smoke-linux.elf")

def exact(conn, n):
    data=b""
    while len(data)<n:
        part=conn.recv(n-len(data))
        if not part: raise EOFError()
        data+=part
    return data

def packet(conn):
    tag=exact(conn,1)[0]
    n=0; m=1
    for _ in range(4):
        b=exact(conn,1)[0]
        n+=(b&127)*m
        if b<128: return tag,exact(conn,n)
        m*=128
    raise ValueError("invalid length")

class Smoke(unittest.TestCase):
    def run_probe(self, refusal=False):
        received=[]; errors=[]
        server=socket.socket()
        server.bind(("127.0.0.1",0))
        server.listen(1)
        server.settimeout(4)
        def broker():
            try:
                with server.accept()[0] as conn:
                    conn.settimeout(4)
                    received.append(packet(conn))
                    if refusal:
                        conn.sendall(b"\x20\x02\x00\x05")
                        return
                    conn.sendall(b"\x20\x02\x00\x00")
                    received.append(packet(conn))
                    conn.sendall(b"\x40\x02\x00\x01")
                    received.append(packet(conn))
            except Exception as e:
                errors.append(e)
            finally:
                server.close()
        t=threading.Thread(target=broker)
        t.start()
        env=dict(os.environ,PS5A_MQTT_HOST="127.0.0.1",PS5A_MQTT_PORT=str(server.getsockname()[1]),
                 PS5A_DEVICE_ID="test",PS5A_MQTT_TLS="0",PS5A_MQTT_USER="",PS5A_MQTT_PASSWORD="")
        proc=subprocess.run([str(BIN)],env=env,capture_output=True,text=True,timeout=8)
        t.join(6)
        self.assertFalse(t.is_alive())
        self.assertEqual(errors,[])
        return proc,received

    def test_success(self):
        p,packets=self.run_probe()
        self.assertEqual(p.returncode,0,p.stderr)
        self.assertEqual([k for k,_ in packets],[0x10,0x32,0xe0])
        _,data=packets[1]
        n=int.from_bytes(data[:2],"big")
        self.assertEqual(data[2:2+n],b"ps5_assistant/test/smoke_test")
        self.assertEqual(data[2+n:4+n],b"\x00\x01")
        self.assertEqual(json.loads(data[4+n:])["source"],"linux_host")
        self.assertIn("PASS:",p.stdout)
    def test_broker_refusal(self):
        p,packets=self.run_probe(True)
        self.assertEqual(p.returncode,4)
        self.assertEqual(len(packets),1)
    def test_invalid_tls_config(self):
        p=subprocess.run([str(BIN)],env=dict(os.environ,PS5A_MQTT_TLS="1"),capture_output=True)
        self.assertEqual(p.returncode,2)

if __name__=="__main__": unittest.main()
