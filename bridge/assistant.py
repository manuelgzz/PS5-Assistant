"""Read-only ProsperoMgr -> Home Assistant MQTT bridge, running outside PS5."""
from __future__ import annotations

import json
import os
import re
import signal
import threading
import time
from dataclasses import dataclass
from typing import Any, Callable
from urllib.parse import urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, ProxyHandler, Request

VERSION = "0.1.2-dev"
ENDPOINTS = {
    "system": "/api/system/info",
    "thermal": "/api/thermal",
    "hardware": "/api/hwinfo",
}

@dataclass(frozen=True)
class Metric:
    key: str
    name: str
    group: str
    unit: str = ""
    device_class: str = ""
    icon: str = ""

METRICS = (
    Metric("platform", "Plataforma", "system"),
    Metric("firmware", "Firmware", "system", icon="mdi:chip"),
    Metric("model", "Modelo", "system"),
    Metric("sdk_version", "Versión SDK", "system"),
    Metric("ram_total_mib", "RAM total", "system", "MiB", "data_size"),
    Metric("ram_free_mib", "RAM libre", "system", "MiB", "data_size"),
    Metric("ram_used_pct", "RAM utilizada", "system", "%"),
    Metric("storage_count", "Montajes detectados", "system"),
    Metric("storage_total_gib", "Almacenamiento total", "system", "GiB", "data_size"),
    Metric("storage_free_gib", "Almacenamiento libre", "system", "GiB", "data_size"),
    Metric("internal_total_gib", "Almacenamiento interno total", "system", "GiB", "data_size"),
    Metric("internal_free_gib", "Almacenamiento interno libre", "system", "GiB", "data_size"),
    Metric("internal_used_pct", "Almacenamiento interno utilizado", "system", "%"),
    Metric("usb0_total_gib", "USB 0 total", "system", "GiB", "data_size"),
    Metric("usb0_free_gib", "USB 0 libre", "system", "GiB", "data_size"),
    Metric("usb0_used_pct", "USB 0 utilizado", "system", "%"),
    Metric("cpu_c", "Temperatura CPU", "thermal", "°C", "temperature"),
    Metric("soc_c", "Temperatura SoC", "thermal", "°C", "temperature"),
    Metric("m2_c", "Temperatura M.2", "thermal", "°C", "temperature"),
    Metric("hottest_c", "Temperatura máxima", "thermal", "°C", "temperature"),
    Metric("fan_duty_percent", "Ventilador", "thermal", "%", icon="mdi:fan"),
    Metric("cpu_mhz", "Frecuencia CPU reportada", "hardware", "MHz", "frequency"),
    *(Metric(f"core_{i}_mhz", f"Frecuencia núcleo {i}", "hardware", "MHz", "frequency") for i in range(8)),
    Metric("cpu_load_pct", "Carga CPU", "hardware", "%"),
    Metric("gpu_mhz", "Frecuencia GPU", "hardware", "MHz", "frequency"),
    Metric("memory_mhz", "Frecuencia memoria", "hardware", "MHz", "frequency"),
    Metric("fabric_mhz", "Frecuencia fabric", "hardware", "MHz", "frequency"),
)

def number(value: Any, minimum: float = 0, maximum: float | None = None):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if not minimum <= value or (maximum is not None and not value <= maximum):
        return None
    if value == float("inf"):
        return None
    return value

def safe_text(value: Any):
    return value.strip()[:120] if isinstance(value, str) and value.strip() else None

def volume_metrics(volume: dict, prefix: str, include_used: bool = True) -> dict[str, Any]:
    total = number(volume.get("total"), 1)
    if total is None:
        return {}
    free = number(volume.get("free"), 0, total)
    values = {prefix + "_total_gib": round(total / 2**30, 2)}
    if free is not None:
        values[prefix + "_free_gib"] = round(free / 2**30, 2)
        if include_used:
            values[prefix + "_used_pct"] = round((total-free) * 100 / total, 1)
    return values

def normalize(group: str, body: dict, storage_path: str = "") -> dict[str, Any]:
    result: dict[str, Any] = {}
    if group == "system":
        for key in ("platform", "firmware", "model", "sdk_version"):
            result[key] = safe_text(body.get(key))
        total = number(body.get("ram_total"), 1)
        free = number(body.get("ram_free"), 0, total) if total is not None else None
        if total is not None:
            result["ram_total_mib"] = round(total / 2**20, 1)
            if free is not None:
                result["ram_free_mib"] = round(free / 2**20, 1)
                result["ram_used_pct"] = round((total-free)*100/total, 1)
        volumes = body.get("storage")
        if isinstance(volumes, list):
            result["storage_count"] = len(volumes)
            # Distinct mount paths can report the same filesystem.
            # Prefer the internal volume and never sum it with user storage.
            usable = [v for v in volumes if isinstance(v, dict)]
            internal = [v for v in usable if v.get("kind") == "internal"]
            if not internal:
                internal = [v for v in usable if v.get("kind") == "user"]
            if len(internal) == 1:
                result.update(volume_metrics(internal[0], "internal"))
            usb0 = [v for v in usable if v.get("kind") == "usb"
                    and type(v.get("index")) is int and v["index"] == 0]
            if len(usb0) == 1:
                result.update(volume_metrics(usb0[0], "usb0"))
            # Preserve the optional exact-path sensors from earlier versions.
            matches = [v for v in usable if storage_path and v.get("path") == storage_path]
            if len(matches) == 1:
                result.update(volume_metrics(matches[0], "storage", include_used=False))
    elif group == "thermal" and body.get("ok") is True:
        for key in ("cpu_c", "soc_c", "m2_c", "hottest_c"):
            result[key] = number(body.get(key), 1, 120)
        result["fan_duty_percent"] = number(body.get("fan_duty_percent"), 0, 100)
    elif group == "hardware":
        result["cpu_load_pct"] = number(body.get("load_percent"), 0, 100)
        for key in ("cpu_mhz", "gpu_mhz", "memory_mhz", "fabric_mhz"):
            result[key] = number(body.get(key), 1, 20000)
        cores = body.get("core_mhz")
        if isinstance(cores, list):
            for i, value in enumerate(cores[:8]):
                result[f"core_{i}_mhz"] = number(value, 1, 20000)
    return {k: v for k, v in result.items() if v is not None}

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

class Prospero:
    def __init__(self, base: str, timeout: float, storage_path: str = ""):
        parts = urlsplit(base)
        if (parts.scheme not in ("http", "https") or not parts.hostname
            or parts.username is not None or parts.password is not None
            or parts.path not in ("", "/") or parts.query or parts.fragment):
            raise ValueError("PS5A_PROSPERO_URL requiere http(s)://host:puerto, sin credenciales.")
        self.base, self.timeout, self.storage_path = base.rstrip("/"), timeout, storage_path
        self.opener = build_opener(ProxyHandler({}), NoRedirect())

    def poll(self, group: str) -> dict[str, Any]:
        req = Request(self.base + ENDPOINTS[group], method="GET",
                      headers={"Accept": "application/json", "User-Agent": "PS5-Assistant/"+VERSION})
        with self.opener.open(req, timeout=self.timeout) as response:
            raw = response.read(65537)
        if len(raw) > 65536:
            raise ValueError("Respuesta JSON demasiado grande")
        body = json.loads(raw)
        if not isinstance(body, dict) or body.get("error"):
            raise ValueError("Respuesta inválida")
        # Do not pass through raw payloads: they may include names or IDs.
        return normalize(group, body, self.storage_path)

class HomeAssistant:
    def __init__(self, device_id: str, publish: Callable[[str, str], None]):
        if not re.fullmatch(r"[a-z0-9_-]{1,48}", device_id):
            raise ValueError("PS5A_DEVICE_ID: use minúsculas, números, guiones o underscores")
        self.id, self.publish = device_id, publish
        self.root = "ps5_assistant/" + device_id
        self.cache: dict[str, str] = {}

    def send(self, suffix: str, value: Any):
        topic = self.root + "/" + suffix
        payload = str(value)
        if self.cache.get(topic) != payload:
            self.publish(topic, payload)
            self.cache[topic] = payload

    def availability(self, suffix: str):
        return {"topic": self.root + "/" + suffix,
                "payload_available": "online", "payload_not_available": "offline"}

    def discover(self):
        dev = {"identifiers": ["ps5_assistant_"+self.id], "name": "PS5 Assistant",
               "manufacturer": "Sony", "model": "PlayStation 5"}
        self.cache.clear()
        # Reset first: a reconnect must not make cached readings look current.
        self.send("api/status", "offline")
        for group in ENDPOINTS:
            self.send(group+"/status", "offline")
        for metric in METRICS:
            self.send("valid/"+metric.key, "offline")
        cfg = {"name": "API PS5 accesible", "unique_id": self.id+"_api_accessible",
               "state_topic": self.root+"/api/status", "payload_on": "online",
               "payload_off": "offline", "device_class": "connectivity",
               "availability": [self.availability("bridge/status")], "device": dev}
        self.publish("homeassistant/binary_sensor/"+self.id+"/api_accessible/config", json.dumps(cfg))
        for metric in METRICS:
            cfg = {
                "name": metric.name, "unique_id": self.id+"_"+metric.key,
                "state_topic": self.root+"/state/"+metric.key, "device": dev,
                "availability": [self.availability("bridge/status"),
                                 self.availability(metric.group+"/status"),
                                 self.availability("valid/"+metric.key)],
                "availability_mode": "all",
            }
            if metric.unit:
                cfg["unit_of_measurement"] = metric.unit
                cfg["state_class"] = "measurement"
            if metric.device_class:
                cfg["device_class"] = metric.device_class
            if metric.icon:
                cfg["icon"] = metric.icon
            self.publish("homeassistant/sensor/"+self.id+"/"+metric.key+"/config", json.dumps(cfg))
        self.send("bridge/status", "online")

    def record(self, group: str, values: dict[str, Any] | None):
        ok = values is not None
        if group == "system":
            self.send("api/status", "online" if ok else "offline")
        if not ok:
            self.send(group+"/status", "offline")
            return
        for metric in (m for m in METRICS if m.group == group):
            value = values.get(metric.key)
            if value is not None:
                self.send("state/"+metric.key, value)
            self.send("valid/"+metric.key, "online" if value is not None else "offline")
        self.send(group+"/status", "online")

def positive_env(name: str, default: str, minimum: float=1, maximum: float=3600) -> float:
    value = float(os.environ.get(name, default))
    if not minimum <= value <= maximum:
        raise ValueError(f"{name} debe estar entre {minimum} y {maximum}")
    return value

def main():
    import paho.mqtt.client as mqtt
    device_id = os.environ.get("PS5A_DEVICE_ID", "ps5_estancia")
    source = Prospero(os.environ["PS5A_PROSPERO_URL"],
                      positive_env("PS5A_HTTP_TIMEOUT", "2", 0.2, 10),
                      os.environ.get("PS5A_STORAGE_PATH", ""))
    intervals = {
        "system": positive_env("PS5A_SYSTEM_SECONDS", "30", 10),
        "thermal": positive_env("PS5A_THERMAL_SECONDS", "30", 10),
        "hardware": positive_env("PS5A_HARDWARE_SECONDS", "60", 15),
    }
    connected = threading.Event()
    resync = threading.Event()
    stop = threading.Event()
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="ps5a_"+device_id,
                         protocol=mqtt.MQTTv311)
    def publish(topic, payload):
        result = client.publish(topic, payload, qos=1, retain=True)
        if result.rc != mqtt.MQTT_ERR_SUCCESS:
            raise ConnectionError("MQTT no disponible")
    ha = HomeAssistant(device_id, publish)
    client.will_set(ha.root+"/bridge/status", "offline", qos=1, retain=True)
    client.reconnect_delay_set(min_delay=2, max_delay=60)
    user = os.environ.get("PS5A_MQTT_USER")
    if user:
        client.username_pw_set(user, os.environ.get("PS5A_MQTT_PASSWORD"))
    tls = os.environ.get("PS5A_MQTT_TLS", "0") == "1"
    if tls:
        client.tls_set(ca_certs=os.environ.get("PS5A_MQTT_CA") or None)
    def on_connect(client, userdata, flags, reason_code, properties):
        if not reason_code.is_failure:
            resync.set()
            connected.set()
    def on_disconnect(client, userdata, disconnect_flags, reason_code, properties):
        connected.clear()
    client.on_connect, client.on_disconnect = on_connect, on_disconnect
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    client.connect_async(os.environ["PS5A_MQTT_HOST"],
                         int(os.environ.get("PS5A_MQTT_PORT", "8883" if tls else "1883")),
                         keepalive=30)
    client.loop_start()
    due = {}
    try:
        while not stop.is_set():
            if not connected.wait(1):
                continue
            try:
                if resync.is_set():
                    resync.clear()
                    ha.discover()
                    now = time.monotonic()
                    due = {group: now+2*i for i, group in enumerate(intervals)}
                for group, interval in intervals.items():
                    if stop.is_set() or not connected.is_set():
                        break
                    now = time.monotonic()
                    if now < due.get(group, now):
                        continue
                    try:
                        state = source.poll(group)
                    except (OSError, ValueError) as exc:
                        # Avoid logging request data/credentials; no stack traces on routine outages.
                        print(f"{group}: consulta no disponible ({type(exc).__name__})", flush=True)
                        state = None
                    ha.record(group, state)
                    due[group] = time.monotonic() + interval
            except ConnectionError:
                resync.set()
            stop.wait(1)
    finally:
        if connected.is_set():
            message = client.publish(ha.root+"/bridge/status", "offline", qos=1, retain=True)
            try:
                message.wait_for_publish(timeout=2)
            except RuntimeError:
                pass
        client.disconnect()
        client.loop_stop()

if __name__ == "__main__":
    main()
