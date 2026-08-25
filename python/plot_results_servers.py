"""This file is an older version (of older approach as I misunderstood the assignment at first),
so it plots for each node separately,
the lines on a plot are representing different servers.
"""

import argparse
import json
import os
from collections import defaultdict

import matplotlib.pyplot as plt

TOPIC_FIELDS = {
    "stun_avg_latency": "avg_latency_ms",
    "stun_avg_availability": "avg_availability",
    "stun_bottom_ten_percent_latency": "bottom_ten_percent_latency_ms",
    "stun_global_availability": "global_availability",
}


def load(path, topic):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            if row.get("topic") == topic:
                rows.append(row)
    return rows


def plot_file(log_file, topic, out_dir):
    field = TOPIC_FIELDS[topic]
    rows = load(log_file, topic)
    grouped = defaultdict(list)
    for row in rows:
        if row.get(field) is not None:
            grouped[row["server"]].append((row["ts"], row[field]))
    if not grouped:
        return
    first_ts = min(ts for vals in grouped.values() for ts, _ in vals)
    plt.figure(figsize=(12, 7))
    for server, vals in sorted(grouped.items()):
        xs = [round((ts - first_ts) / 60000, 2) for ts, _ in vals]
        ys = [y for _, y in vals]
        plt.plot(xs, ys, label=server)
    plt.xlabel("minutes")
    plt.ylabel(field)
    plt.title(topic)
    plt.legend(fontsize=7)
    plt.tight_layout()
    os.makedirs(out_dir, exist_ok=True)
    base = os.path.splitext(os.path.basename(log_file))[0]
    plt.savefig(os.path.join(out_dir, f"{base}_{topic}.png"))
    plt.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--log-file", required=True)
    parser.add_argument("--out-dir", default="plots")
    args = parser.parse_args()
    for topic in TOPIC_FIELDS:
        plot_file(args.log_file, topic, args.out_dir)


if __name__ == "__main__":
    main()
