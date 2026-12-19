#!/bin/bash
# Prepara e protege um VPS Ubuntu 24.04 novo. Rodar UMA vez, como root.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Rode como root."; exit 1; }
# sem chave SSH, desligar a senha trancaria voce para fora do servidor
[ -s /root/.ssh/authorized_keys ] || { echo "ERRO: cadastre sua chave SSH no servidor antes (veja DEPLOY.md)."; exit 1; }

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get -y upgrade
apt-get -y install ca-certificates curl ufw fail2ban unattended-upgrades cron

install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
. /etc/os-release
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $VERSION_CODENAME stable" > /etc/apt/sources.list.d/docker.list
apt-get update
apt-get -y install docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

# usuario do dia a dia, com a mesma chave SSH
id deploy &>/dev/null || adduser --disabled-password --gecos "" deploy
usermod -aG docker deploy
install -d -m 700 -o deploy -g deploy /home/deploy/.ssh
install -m 600 -o deploy -g deploy /root/.ssh/authorized_keys /home/deploy/.ssh/authorized_keys
echo "deploy ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/deploy
chmod 440 /etc/sudoers.d/deploy

# firewall: so SSH e web
ufw default deny incoming
ufw default allow outgoing
ufw allow OpenSSH
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable

# atualizacoes de seguranca automaticas e bloqueio de quem ataca o SSH
cat > /etc/apt/apt.conf.d/20auto-upgrades <<'C'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
C
cat > /etc/fail2ban/jail.d/sshd.local <<'C'
[sshd]
enabled = true
backend = systemd
maxretry = 5
bantime = 1h
C
systemctl enable fail2ban
systemctl restart fail2ban

# memoria de reserva
if [ ! -f /swapfile ]; then
  fallocate -l 2G /swapfile; chmod 600 /swapfile; mkswap /swapfile; swapon /swapfile
  echo "/swapfile none swap sw 0 0" >> /etc/fstab
fi

# SSH so por chave e sem root (00-: vem antes da configuracao do provedor)
cat > /etc/ssh/sshd_config.d/00-busca-filme.conf <<'C'
PermitRootLogin no
PasswordAuthentication no
KbdInteractiveAuthentication no
X11Forwarding no
C
sshd -t
systemctl restart ssh

echo
echo "Pronto. NAO feche esta janela: em outra, teste   ssh deploy@IP_DO_SERVIDOR"
