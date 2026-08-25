# STUN Monitor

## Opis rozwiązania
Logi są w `results`, wykresy są w `plots_nodes` i w `plots_servers`. Te w `plots_servers` to - jeżeli dobrze rozumiem te o które chodziło, natomiast te w `plot_nodes` to te, które służyły mi do porównywania latency i availability z node'ów. (Mają uśrednione wartości po wszystkich serwerach dla każdego node'a)

Wnioski z wykresów są takie że agenci w Europie/Stanach są lepsi
tj. mają niższe latency i jednocześnie wyższe availability od tych w Japoni/Australii.



## Uruchamianie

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

Tworzone tematy:

```text
stun_metrics
stun_availability
stun_avg_latency
stun_avg_availability
stun_bottom_ten_percent_latency
stun_global_availability
```

### 3. Uruchomienie agentów

Na każdym Agent Node:

```bash
cd /opt/stun-sla
./run_agent.sh $(hostname)
```

### 4. Uruchomienie centrali

```bash
cd /opt/stun-sla
./run_central.sh
```


### 5. Wykresy

Po odpaleniu i zebraniu danych przez kilka godzin...
Najpierw kopiujemy wszystkie pliki logów (są w `opt/stun-sla/logs/*jsnol`)na lokalny komputer za pomocą `scp` i tu już odpalamy `python/plot_results_nodes.py`
lub `python/plot_results_nodes.py` w zależności od typu wykresów które chcemy wyprodukować.


### 6. Cleenup procesów

Zatrzymanie agenta:

```bash
kill $(cat /opt/stun-sla/logs/agent_$(hostname).pid)
```

Zatrzymanie centrali:

```bash
kill $(cat /opt/stun-sla/logs/central.pid)
```
