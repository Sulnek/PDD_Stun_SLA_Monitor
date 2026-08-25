import argparse
import queue
import threading
import time
from collections import defaultdict, deque

from kafka import KafkaConsumer, KafkaProducer
from common import dumps, iso_now, loads, log_json, now_ms

# Okno 20 minut
WINDOW_MS = 20 * 60 * 1000


# Osobny consumer dla każdego agenta.
# Odczytuje stun_availability i wrzuca zdarzenia do wspólnej kolejki.
def consume_agent(bootstrap, out_queue):
    consumer = KafkaConsumer(
        "stun_availability",
        bootstrap_servers=[bootstrap],
        value_deserializer=loads,
        auto_offset_reset="latest",
        group_id=f"central-global-availability-{bootstrap}",
        enable_auto_commit=True,
    )

    for msg in consumer:
        event = msg.value
        out_queue.put(event)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--central-bootstrap", default="127.0.0.1:9092")
    parser.add_argument("--agent-bootstrap", action="append", required=True)
    parser.add_argument("--log-file", default="logs/central.jsonl")
    parser.add_argument("--emit-every-sec", type=int, default=72)
    args = parser.parse_args()

    # Producent zapisujący wynik końcowy na centralnym brokerze
    producer = KafkaProducer(
        bootstrap_servers=args.central_bootstrap,
        value_serializer=dumps,
    )

    # Wspólna kolejka dla danych ze wszystkich agentów
    events = queue.Queue()

    # Uruchomienie osobnego consumera dla każdego agenta
    for bootstrap in args.agent_bootstrap:
        t = threading.Thread(
            target=consume_agent,
            args=(bootstrap, events),
            daemon=True,
        )
        t.start()

    # Okna przechowujące ostatnie 20 minut
    windows = defaultdict(deque)

    last_emit = defaultdict(lambda: 0)
    emit_every_ms = args.emit_every_sec * 1000

    while True:
        event = events.get()

        server = event["server"]
        ts = event.get("ts", now_ms())
        availability = int(event["availability"])
        node = event.get("node", "unknown")

        q = windows[server]
        q.append((ts, availability, node))
        # Usuwanie danych starszych niż 20 minut
        cutoff = ts - WINDOW_MS
        while q and q[0][0] < cutoff:
            q.popleft()

        if ts - last_emit[server] >= emit_every_ms:
            last_emit[server] = ts
            avg = round(sum(x[1] for x in q) / len(q), 4) if q else None
            nodes = sorted(set(x[2] for x in q))

            out = {
                "ts": ts,
                "iso_ts": iso_now(),
                "server": server,
                "global_availability": avg,
                "samples": len(q),
                "nodes": nodes,
            }

            producer.send(
                "stun_global_availability",
                key=server.encode(),
                value=out,
            )
            producer.flush()

            log_json(
                args.log_file,
                {"topic": "stun_global_availability", **out},
            )


if __name__ == "__main__":
    main()
