import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from bridge.assistant import Prospero, HomeAssistant, normalize, METRICS

class TestNormalize(unittest.TestCase):
    def test_system_fields_and_privacy(self):
        data = {"firmware": "5.50", "model": "PS5", "sdk_version": "5.0",
                "user_name": "private", "user_id": "123", "ip_address": "192.168.1.1",
                "ram_total": 16*2**30, "ram_free": 8*2**30,
                "storage": [{"path": "/test", "total": 100*2**30, "free": 20*2**30}]}
        state = normalize("system", data, "/test")
        self.assertEqual(state["ram_used_pct"], 50)
        self.assertEqual(state["storage_free_gib"], 20)
        self.assertNotIn("user_name", state)
        self.assertNotIn("user_id", state)
        self.assertNotIn("ip_address", state)
        self.assertNotIn("storage_free_gib", normalize("system", data))

    def test_unavailable_and_invalid_metrics(self):
        self.assertEqual(normalize("thermal", {"ok": False, "cpu_c": 50}), {})
        self.assertEqual(normalize("thermal", {"ok": True, "cpu_c": 0, "soc_c": 70, "m2_c": -1}), {"soc_c": 70})
        self.assertEqual(normalize("hardware", {"load_percent": -1, "gpu_mhz": 2000}), {"gpu_mhz": 2000})
        self.assertNotIn("ram_free_mib", normalize("system", {"ram_total": 10,"ram_free": 20}))
        self.assertEqual(normalize("hardware", {"load_percent": True, "gpu_mhz": float("nan")}), {})

    def test_14_42_contract_synthetic(self):
        # Representative fixture matching the reported API schema; not a
        # capture of any user's console or private data.
        data = {"platform": "PlayStation 5", "firmware": "14.42",
                "sdk_version": "14.42", "model": "PS5 (Prospero)",
                "ram_total": 0, "ram_free": 0,
                "storage": [
                    {"kind": "internal", "path": "/data", "total": 640*2**30, "free": 160*2**30},
                    {"kind": "user", "path": "/user", "total": 640*2**30, "free": 160*2**30},
                    {"kind": "usb", "index": 0, "path": "/mnt/usb0", "total": 400*2**30, "free": 300*2**30},
                ]}
        system = normalize("system", data)
        self.assertEqual(system["firmware"], "14.42")
        self.assertEqual(system["internal_total_gib"], 640)
        self.assertEqual(system["internal_used_pct"], 75)
        self.assertEqual(system["usb0_total_gib"], 400)
        self.assertEqual(system["usb0_used_pct"], 25)
        self.assertEqual(system["storage_count"], 3)
        self.assertNotIn("ram_total_mib", system)
        self.assertNotIn("ram_free_mib", system)
        self.assertNotIn("storage_total_gib", system)
        self.assertEqual(normalize("system", data, "/user")["storage_total_gib"], 640)
        thermal = normalize("thermal", {"ok": True, "cpu_c": 38, "soc_c": 37, "m2_c": 36,
                                        "hottest_c": 38, "fan_duty_percent": 10,
                                        "threshold_c": 0, "fan_duty_raw": 100})
        self.assertEqual(thermal["fan_duty_percent"], 10)
        self.assertEqual(thermal["hottest_c"], 38)
        self.assertNotIn("fan_duty_raw", thermal)
        self.assertNotIn("threshold_c", thermal)
        hw = normalize("hardware", {"cpu_mhz": 800, "core_mhz":[3000]*4+[800]*4,
                                     "gpu_mhz": 450, "memory_mhz": 225,
                                     "fabric_mhz": 250, "load_percent": -1,
                                     "cpu_load_percent": [], "ram_total_mb": -1, "ram_used_mb": -1})
        self.assertEqual(hw["core_0_mhz"], 3000)
        self.assertEqual(hw["core_7_mhz"], 800)
        self.assertNotIn("cpu_load_pct", hw)
        self.assertNotIn("ram_total_mb", hw)

    def test_unplug_and_invalid_readings(self):
        self.assertNotIn("usb0_free_gib", normalize("system", {"storage": []}))
        self.assertNotIn("internal_total_gib", normalize("system", {"storage": [
            {"kind":"internal", "total": 0, "free":0}]}))
        self.assertEqual(normalize("hardware", {"core_mhz":[-1,0,1200,None]}), {"core_2_mhz":1200})
        self.assertEqual(normalize("thermal", {"ok":True,"fan_duty_percent":101}), {})
        self.assertEqual(normalize("thermal", {"ok":True,"fan_duty_percent":0}),
                         {"fan_duty_percent":0})

class TestMQTT(unittest.TestCase):
    def setUp(self):
        self.messages = []
        self.ha = HomeAssistant("test", lambda t,p: self.messages.append((t,p)))

    def test_discovery(self):
        self.ha.discover()
        configs = [(t,json.loads(p)) for t,p in self.messages if t.endswith("/config")]
        self.assertEqual(len(configs), len(METRICS)+1)
        sensors = [c for t,c in configs if "/sensor/" in t]
        self.assertTrue(all(c["availability_mode"] == "all" for c in sensors))

    def test_change_only_and_outage(self):
        self.ha.discover()
        self.messages.clear()
        self.ha.record("system", {"firmware":"5.50"})
        topic = "ps5_assistant/test/"
        self.assertIn((topic+"state/firmware", "5.50"), self.messages)
        self.messages.clear()
        self.ha.record("system", {"firmware":"5.50"})
        self.assertEqual(self.messages, [])
        self.ha.record("system", None)
        self.assertIn((topic+"api/status","offline"), self.messages)
        self.assertIn((topic+"system/status","offline"), self.messages)

    def test_missing_value(self):
        self.ha.discover()
        self.ha.record("thermal", {"cpu_c":60})
        self.messages.clear()
        self.ha.record("thermal", {})
        self.assertIn(("ps5_assistant/test/valid/cpu_c", "offline"), self.messages)

    def test_usb_disconnect_and_missing_cpu_load(self):
        self.ha.discover()
        self.ha.record("system", {"usb0_free_gib":100})
        self.ha.record("hardware", {"cpu_load_pct":0})
        self.messages.clear()
        self.ha.record("system", {"internal_free_gib":100})
        self.ha.record("hardware", normalize("hardware", {"load_percent":-1}))
        self.assertIn(("ps5_assistant/test/valid/usb0_free_gib","offline"), self.messages)
        self.assertIn(("ps5_assistant/test/valid/cpu_load_pct","offline"), self.messages)
        self.assertNotIn(("ps5_assistant/test/state/cpu_load_pct","-1"), self.messages)

    def test_reconnect(self):
        self.ha.discover()
        self.ha.record("system", {"firmware": "5.50"})
        self.messages.clear()
        self.ha.discover()
        self.assertIn(("ps5_assistant/test/api/status", "offline"), self.messages)
        self.assertIn(("ps5_assistant/test/valid/firmware", "offline"), self.messages)

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args): pass
    def do_GET(self):
        if self.path == "/api/system/info":
            body = json.dumps({"firmware": "9.00", "user_id": "private"}).encode()
            self.send_response(200)
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/api/thermal":
            self.send_response(302)
            self.send_header("Location", "/api/system/info")
            self.end_headers()
        else:
            self.send_error(404)

class TestHTTP(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.worker = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.worker.start()
        self.api = Prospero(f"http://127.0.0.1:{self.server.server_port}", 1)

    def tearDown(self):
        self.server.shutdown()
        self.worker.join()
        self.server.server_close()

    def test_read_only_allowlist(self):
        self.assertEqual(self.api.poll("system"), {"firmware":"9.00"})
        with self.assertRaises(KeyError):
            self.api.poll("unknown")
        with self.assertRaises(OSError):
            self.api.poll("hardware")
        with self.assertRaises(OSError):
            self.api.poll("thermal")

    def test_invalid_url(self):
        for url in ("file:///tmp/x", "http://user:pass@localhost:7070", "http://localhost/other"):
            with self.assertRaises(ValueError):
                Prospero(url, 1)

if __name__ == "__main__":
    unittest.main()
