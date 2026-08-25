"""This file is used to generate the plots requested in the task description from the logs.
So it creates the plots comparing the nodes"""

import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

TOPICS = {
    "stun_avg_latency": "avg_latency_ms",
    "stun_avg_availability": "avg_availability",
    "stun_bottom_ten_percent_latency": "bottom_ten_percent_latency_ms",
    "stun_global_availability": "global_availability",
}


def read_jsonl(path):
    rows = []

    if path.is_dir():
        files = list(path.rglob("*.jsonl"))
    else:
        files = [path]

    for file in files:
        with file.open() as f:
            for line in f:
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    continue

    return pd.DataFrame(rows)


def normalize_value_columns(df):
    aliases = {
        "avg_latency": "avg_latency_ms",
        "avg_latency_ms": "avg_latency_ms",
        "avg_availability": "avg_availability",
        "bottom_ten_percent_latency": "bottom_ten_percent_latency_ms",
        "bottom_ten_percent_latency_ms": "bottom_ten_percent_latency_ms",
        "global_availability": "global_availability",
    }

    for old, new in aliases.items():
        if old in df.columns and new not in df.columns:
            df[new] = df[old]

    return df


def downsample_every_two_percent(df):
    if df.empty:
        return df

    df = df.sort_values("time")
    target = 50

    if len(df) <= target:
        return df

    df = df.copy()
    df["bucket"] = pd.cut(
        df["time"].astype("int64"), bins=target, labels=False, duplicates="drop"
    )

    numeric_cols = df.select_dtypes(include="number").columns.tolist()
    grouped = df.groupby("bucket", as_index=False)

    out = grouped.agg(
        {"time": "min", **{col: "mean" for col in numeric_cols if col != "bucket"}}
    )

    return out


def plot_topic(df, topic, value_col, out_dir):
    data = df[df["topic"] == topic].copy()

    if data.empty or value_col not in data.columns:
        return

    data["time"] = pd.to_datetime(data["iso_ts"], errors="coerce")
    data = data.dropna(subset=["time", "node", value_col])

    if data.empty:
        return

    data["time_bucket"] = data["time"].dt.floor("2min")

    averaged = (
        data.groupby(["time_bucket", "node"], as_index=False)[value_col]
        .mean()
        .rename(columns={"time_bucket": "time"})
    )

    plt.figure(figsize=(14, 7))

    for node in sorted(averaged["node"].unique()):
        node_df = averaged[averaged["node"] == node].copy()
        node_df = downsample_every_two_percent(node_df)
        node_df = node_df.sort_values("time")

        plt.plot(node_df["time"], node_df[value_col], label=node)

    plt.title(topic)
    plt.xlabel("time")
    plt.ylabel(value_col)
    plt.legend()
    plt.xticks(rotation=30)
    plt.tight_layout()

    out_dir.mkdir(parents=True, exist_ok=True)
    plt.savefig(out_dir / f"{topic}_nodes_comparison.png")
    plt.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input", nargs="?", default="results")
    parser.add_argument("--log-file", dest="log_file")
    parser.add_argument("--out-dir", default="plots")
    args = parser.parse_args()

    input_path = Path(args.log_file) if args.log_file else Path(args.input)
    out_dir = Path(args.out_dir)

    df = read_jsonl(input_path)

    if df.empty:
        print("Słabo")
        return

    df = normalize_value_columns(df)

    for topic, value_col in TOPICS.items():
        plot_topic(df, topic, value_col, out_dir)


if __name__ == "__main__":
    main()
