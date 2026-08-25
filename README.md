# STUN Monitor

## Overview

This is a task I solved during the PDD (Big Data Programming) course at University of Warsaw. The content of the task is in the file `Second assignment.ipynb`.

## Solution description

Logs are in `results`, charts are in `plots_nodes` and `plots_servers`. 

The conclusions from the charts are that agents in Europe/the United States are better,
i.e. they have lower latency and at the same time higher availability than those in Japan/Australia.

## Running

### 1. Terraform

```bash
cd terraform
terraform init
terraform fmt
terraform validate
terraform apply
terraform output -raw ansible_inventory_hint > ../ansible/inventory.ini
cd ..
```

### 2. Ansible

```bash
cd ../ansible
ansible-playbook -i inventory.ini playbook.yml
cd ..
```

Created topics:

```text
stun_metrics
stun_availability
stun_avg_latency
stun_avg_availability
stun_bottom_ten_percent_latency
stun_global_availability
```

### 3. Starting the agents

On each Agent Node:

```bash
cd /opt/stun-sla
./run_agent.sh $(hostname)
```

### 4. Starting the central node

```bash
cd /opt/stun-sla
./run_central.sh
```

### 5. Charts

After starting everything and collecting data for a few hours...
First, we copy all log files (they are in `opt/stun-sla/logs/*jsnol`) to the local computer using `scp`, and then we run `python/plot_results_nodes.py`
or `python/plot_results_servers.py` depending on the type of charts we want to produce.

### 6. Process cleanup

Stopping the agent:

```bash
kill $(cat /opt/stun-sla/logs/agent_$(hostname).pid)
```

Stopping the central node:

```bash
kill $(cat /opt/stun-sla/logs/central.pid)
```
