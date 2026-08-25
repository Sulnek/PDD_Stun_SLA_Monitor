import json
import os
import time
from datetime import datetime, timezone

STUN_SERVERS = [
    ("stun.l.google.com", 19302),
    ("global.stun.twilio.com", 3478),
    ("stun.schlund.de", 3478),
    ("stun.sipgate.net", 10000),
    ("stun.voip.blackberry.com", 3478),
    ("stun.ekiga.net", 3478),
    ("stun.freeswitch.org", 3478),
    ("stun.sip.us", 3478),
    ("stun.voipbuster.com", 3478),
    ("stun.counterpath.com", 3478),
]

TOPICS = [
    "stun_metrics",
    "stun_availability",
    "stun_avg_latency",
    "stun_avg_availability",
    "stun_bottom_ten_percent_latency",
    "stun_global_availability",
]


def now_ms():
    return int(time.time() * 1000)


def iso_now():
    return datetime.now(timezone.utc).isoformat()


def dumps(value):
    return json.dumps(value, separators=(",", ":")).encode("utf-8")


def loads(value):
    return json.loads(value.decode("utf-8"))


def log_json(path, value):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(value, separators=(",", ":")) + "\n")
