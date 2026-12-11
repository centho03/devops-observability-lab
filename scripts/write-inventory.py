#!/usr/bin/env python3
# Writes .vagrant/inventory.ini, the list of machines Ansible connects to.
# A VM that already accepts the devops key is reached directly on its lab
# address. A new VM is reached the way Vagrant does it, as user vagrant on a
# forwarded port, until site.yml has created devops.
import subprocess
from pathlib import Path

details = {
    "loadbalancer": ("192.168.56.10", "08:00:27:aa:00:10"),
    "web1": ("192.168.56.11", "08:00:27:aa:00:11"),
    "web2": ("192.168.56.12", "08:00:27:aa:00:12"),
    "appserver": ("192.168.56.13", "08:00:27:aa:00:13"),
    "cicd": ("192.168.56.15", "08:00:27:aa:00:15"),
    "monitor": ("192.168.56.16", "08:00:27:aa:00:16"),
}

# Vagrant's connection details, read once and only if a VM needs them.
found = {}
def vagrant_ssh():
    if found:
        return found
    text = subprocess.check_output(["vagrant", "ssh-config"], text=True)
    current = None
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("Host "):
            current = line.split()[1]
            found[current] = {}
        elif current and line.startswith("HostName "):
            found[current]["host"] = line.split()[1]
        elif current and line.startswith("Port "):
            found[current]["port"] = line.split()[1]
        elif current and line.startswith("IdentityFile "):
            found[current]["key"] = line.split(None, 1)[1]
    return found

lab_key = str(Path("keys/devops_lab").resolve())


def devops_login_works(ip):
    result = subprocess.run(
        [
            "ssh",
            "-i",
            lab_key,
            "-o",
            "BatchMode=yes",
            "-o",
            "StrictHostKeyChecking=accept-new",
            "-o",
            "ConnectTimeout=5",
            f"devops@{ip}",
            "true",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return result.returncode == 0


lines = ["[lab]"]
for name, (ip, mac) in details.items():
    if devops_login_works(ip):
        user = "devops"
        key = lab_key
        host = ip
        port = "22"
    else:
        item = vagrant_ssh()[name]
        user = "vagrant"
        key = item["key"]
        host = item["host"]
        port = item["port"]
    if not (key.startswith('"') and key.endswith('"')):
        key = f'"{key}"'
    lines.append(
        f"{name} ansible_host={host} ansible_port={port} "
        f"ansible_user={user} ansible_ssh_private_key_file={key} "
        f"lab_ip={ip} lab_mac={mac}"
    )

# Groups that decide which agent settings a machine gets.
lines += ["", "[docker_hosts]", "web1", "web2", "appserver", "cicd", "monitor"]
lines += ["", "[loadbalancers]", "loadbalancer"]

out = Path(".vagrant/inventory.ini")
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text("\n".join(lines) + "\n")
print(f"wrote {out}")
