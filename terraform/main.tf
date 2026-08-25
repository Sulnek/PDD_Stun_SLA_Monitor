terraform {
  required_version = ">= 1.6.0"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 5.45"
    }
  }
}

provider "google" {
  project = var.project_id
}

variable "project_id" {
  type = string
}

variable "ssh_user" {
  type    = string
  default = "debian"
}

variable "ssh_public_key_path" {
  type    = string
  default = "~/.ssh/id_rsa.pub"
}

variable "machine_type" {
  type    = string
  default = "e2-medium"
}

variable "network_name" {
  type    = string
  default = "stun-sla-net"
}

locals {
  nodes = {
    central = {
      zone = "europe-central2-a"
      role = "central"
    }
    agent-pl = {
      zone = "europe-central2-a"
      role = "agent"
    }
    agent-us = {
      zone = "us-central1-a"
      role = "agent"
    }
    agent-jp = {
      zone = "asia-northeast1-a"
      role = "agent"
    }
    agent-au = {
      zone = "australia-southeast1-a"
      role = "agent"
    }
  }
}

resource "google_compute_network" "stun" {
  name                    = var.network_name
  auto_create_subnetworks = true
}

resource "google_compute_firewall" "ssh" {
  name    = "stun-sla-allow-ssh"
  network = google_compute_network.stun.name

  allow {
    protocol = "tcp"
    ports    = ["22"]
  }

  source_ranges = ["0.0.0.0/0"]
  target_tags   = ["stun-sla"]
}

resource "google_compute_firewall" "kafka_internal" {
  name    = "stun-sla-allow-kafka-internal"
  network = google_compute_network.stun.name

  allow {
    protocol = "tcp"
    ports    = ["9092"]
  }

  source_ranges = ["10.128.0.0/9"]
  target_tags   = ["stun-sla"]
}

resource "google_compute_firewall" "internal" {
  name    = "stun-sla-allow-internal"
  network = google_compute_network.stun.name

  allow {
    protocol = "tcp"
  }

  allow {
    protocol = "udp"
  }

  allow {
    protocol = "icmp"
  }

  source_ranges = ["10.128.0.0/9"]
  target_tags   = ["stun-sla"]
}

resource "google_compute_instance" "nodes" {
  for_each = local.nodes

  name         = each.key
  machine_type = var.machine_type
  zone         = each.value.zone
  tags         = ["stun-sla", each.value.role]

  boot_disk {
    initialize_params {
      image = "debian-cloud/debian-12"
      size  = 20
      type  = "pd-balanced"
    }
  }

  network_interface {
    network = google_compute_network.stun.id

    access_config {}
  }

  metadata = {
    ssh-keys = "${var.ssh_user}:${file(pathexpand(var.ssh_public_key_path))}"
  }

  labels = {
    project = "stun-sla-monitor"
    role    = each.value.role
  }
}

output "nodes" {
  value = {
    for name, vm in google_compute_instance.nodes : name => {
      role       = local.nodes[name].role
      zone       = vm.zone
      public_ip  = vm.network_interface[0].access_config[0].nat_ip
      private_ip = vm.network_interface[0].network_ip
    }
  }
}

output "ansible_inventory_hint" {
  value = join("\n", concat(
    ["[central]"],
    [for name, vm in google_compute_instance.nodes : "${name} ansible_host=${vm.network_interface[0].access_config[0].nat_ip} private_ip=${vm.network_interface[0].network_ip}" if local.nodes[name].role == "central"],
    ["", "[agents]"],
    [for name, vm in google_compute_instance.nodes : "${name} ansible_host=${vm.network_interface[0].access_config[0].nat_ip} private_ip=${vm.network_interface[0].network_ip}" if local.nodes[name].role == "agent"],
    ["", "[all:vars]", "ansible_user=${var.ssh_user}"]
  ))
}
