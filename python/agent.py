import argparse
import heapq
import os
import random
import socket
import threading
import time
from collections import defaultdict, deque

from kafka import KafkaConsumer, KafkaProducer
from common import STUN_SERVERS, dumps, iso_now, loads, log_json, now_ms

TIMEOUT_MS = 500
SLA_MS = 200
METRIC_INTERVAL_SEC = 20
LATENCY_WINDOW_MS = 10 * 60 * 1000
AVAILABILITY_WINDOW_BITS = 20 * 60 // 20
SAMPLE_SIZE = 100


def stun_ping(host, port):
    req = b"\x00\x01\x00\x00\x21\x12\xa4\x42" + os.urandom(12)
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(TIMEOUT_MS / 1000)
    start = time.time()
    try:
        sock.sendto(req, (host, port))
        sock.recvfrom(2048)
        return round((time.time() - start) * 1000, 2)
    except Exception:
        return float(TIMEOUT_MS)
    finally:
        sock.close()


# DGIM do aproksymacji liczby zer (jedynek jest więcej, bo availability jest dobre)
class DGIMZeros:
    def __init__(self, window_bits):
        self.window_bits = window_bits
        self.t = 0
        self.buckets = deque()

    def add(self, bit):
        self.t += 1
        if bit == 0:
            self.buckets.appendleft([1, self.t])
            self._compress()
        self._expire()

    def _compress(self):
        changed = True
        while changed:
            changed = False
            counts = defaultdict(list)
            for idx, bucket in enumerate(self.buckets):
                counts[bucket[0]].append(idx)
            for size, idxs in counts.items():
                if len(idxs) > 2:
                    i_oldest = idxs[-1]
                    i_second_oldest = idxs[-2]
                    self.buckets[i_second_oldest][0] *= 2
                    self.buckets[i_second_oldest][1] = self.buckets[i_second_oldest][1]
                    del self.buckets[i_oldest]
                    changed = True
                    break

    def _expire(self):
        cutoff = self.t - self.window_bits
        while self.buckets and self.buckets[-1][1] <= cutoff:
            self.buckets.pop()

    def zero_count(self):
        self._expire()
        if not self.buckets:
            return 0
        total = 0
        for i, bucket in enumerate(self.buckets):
            if i == len(self.buckets) - 1:
                total += bucket[0] / 2
            else:
                total += bucket[0]
        return total

    def availability(self):
        zeros = self.zero_count()
        return max(0.0, min(1.0, 1.0 - zeros / self.window_bits))


# sampling do bottom 10 percent latency
class Reservoir:
    def __init__(self, size):
        self.size = size
        self.n = 0
        self.sample = []
        self.low = []
        self.high = []

    def add(self, value):
        self.n += 1
        if len(self.sample) < self.size:
            self.sample.append(value)
        else:
            j = random.randint(1, self.n)
            if j <= self.size:
                self.sample[j - 1] = value
        self._rebuild_heaps()

    def _rebuild_heaps(self):
        k = min(10, len(self.sample))
        smallest = heapq.nsmallest(k, self.sample)
        self.low = [-x for x in smallest]
        heapq.heapify(self.low)
        self.high = [x for x in self.sample if x not in smallest]
        heapq.heapify(self.high)

    def tenth_percentile_latency(self):
        if not self.low:
            return None
        return round(-self.low[0], 2)


# agent wysyła metryki stun_metrics
def producer_loop(args):
    producer = KafkaProducer(bootstrap_servers=args.bootstrap, value_serializer=dumps)
    while True:
        started = time.time()
        for host, port in STUN_SERVERS:
            latency = stun_ping(host, port)
            event = {
                "ts": now_ms(),
                "iso_ts": iso_now(),
                "node": args.node,
                "server": host,
                "port": port,
                "latency_ms": latency,
                "timeout": latency >= TIMEOUT_MS,
            }
            producer.send("stun_metrics", key=host.encode(), value=event)
            log_json(args.log_file, {"topic": "stun_metrics", **event})
        producer.flush()
        sleep_for = max(0, METRIC_INTERVAL_SEC - (time.time() - started))
        time.sleep(sleep_for)


# przetwarzamy stun_metrics i wysyłamy pozostałe topics'y
def processor_loop(args):
    producer = KafkaProducer(bootstrap_servers=args.bootstrap, value_serializer=dumps)
    consumer = KafkaConsumer(
        "stun_metrics",
        bootstrap_servers=args.bootstrap,
        value_deserializer=loads,
        auto_offset_reset="latest",
        group_id=f"agent-processors-{args.node}",
        enable_auto_commit=True,
    )
    windows = defaultdict(deque)
    dgim = defaultdict(lambda: DGIMZeros(AVAILABILITY_WINDOW_BITS))
    reservoirs = defaultdict(lambda: Reservoir(SAMPLE_SIZE))
    last_emit = defaultdict(lambda: 0)
    emit_every_ms = args.emit_every_sec * 1000

    for msg in consumer:
        metric = msg.value
        server = metric["server"]
        ts = metric["ts"]
        latency = float(metric["latency_ms"])
        availability = 1 if latency <= SLA_MS else 0

        availability_event = {
            "ts": ts,
            "iso_ts": metric["iso_ts"],
            "node": args.node,
            "server": server,
            "availability": availability,
        }
        producer.send(
            "stun_availability", key=server.encode(), value=availability_event
        )
        log_json(args.log_file, {"topic": "stun_availability", **availability_event})

        q = windows[server]
        q.append((ts, latency))
        cutoff = ts - LATENCY_WINDOW_MS
        while q and q[0][0] < cutoff:
            q.popleft()

        dgim[server].add(availability)
        reservoirs[server].add(latency)

        if ts - last_emit[server] >= emit_every_ms:
            last_emit[server] = ts
            avg_latency = round(sum(x for _, x in q) / len(q), 2) if q else None
            avg_availability = round(dgim[server].availability(), 4)
            bottom_ten = reservoirs[server].tenth_percentile_latency()

            out = {
                "ts": ts,
                "iso_ts": iso_now(),
                "node": args.node,
                "server": server,
            }
            records = [
                ("stun_avg_latency", {**out, "avg_latency_ms": avg_latency}),
                (
                    "stun_avg_availability",
                    {**out, "avg_availability": avg_availability},
                ),
                (
                    "stun_bottom_ten_percent_latency",
                    {**out, "bottom_ten_percent_latency_ms": bottom_ten},
                ),
            ]
            for topic, event in records:
                producer.send(topic, key=server.encode(), value=event)
                log_json(args.log_file, {"topic": topic, **event})
            producer.flush()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--node", required=True)
    parser.add_argument("--bootstrap", default="127.0.0.1:9092")
    parser.add_argument("--log-file", default="logs/agent.jsonl")
    parser.add_argument("--emit-every-sec", type=int, default=72)
    args = parser.parse_args()

    t1 = threading.Thread(target=producer_loop, args=(args,), daemon=True)
    t2 = threading.Thread(target=processor_loop, args=(args,), daemon=True)
    t1.start()
    t2.start()
    while True:
        time.sleep(3600)


if __name__ == "__main__":
    main()
