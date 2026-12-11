# The six lab VMs. Ansible configures them afterwards (./alchemy up).
Vagrant.configure("2") do |config|
    config.vm.box = "ubuntu/jammy64"
    config.vm.box_version = "20241002.0.0"
    # No shared folder: the VMs get only what Ansible gives them.
    config.vm.synced_folder ".", "/vagrant", disabled: true
    config.ssh.verify_host_key = :accept_new
  
    # Fixed MAC addresses let Ansible find the lab network card and give it the
    # address below. Memory was sized to fit a 14 GB laptop (see README).
    machines = {
      "loadbalancer" => { mac: "080027AA0010", ip: "192.168.56.10", memory: 512,  cpus: 2 },
      "web1"         => { mac: "080027AA0011", ip: "192.168.56.11", memory: 768,  cpus: 1 },
      "web2"         => { mac: "080027AA0012", ip: "192.168.56.12", memory: 768,  cpus: 1 },
      "appserver"    => { mac: "080027AA0013", ip: "192.168.56.13", memory: 1024, cpus: 1 },
      "cicd"         => { mac: "080027AA0015", ip: "192.168.56.15", memory: 3072, cpus: 2 },
      "monitor"      => { mac: "080027AA0016", ip: "192.168.56.16", memory: 5120, cpus: 2 }
    }
  
    machines.each do |name, opts|
      config.vm.define name do |machine|
        # auto_config: false: Ansible writes the address with netplan instead.
        machine.vm.network "private_network", ip: opts[:ip], auto_config: false, mac: opts[:mac]
        machine.vm.provider "virtualbox" do |vb|
          vb.name = name
          vb.memory = opts[:memory]
          vb.cpus = opts[:cpus]
        end
      end
    end
  end