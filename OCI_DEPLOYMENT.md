# Deploy LibroLab on Oracle Cloud

This guide deploys the current Python API on a single Oracle Cloud Infrastructure
(OCI) Ubuntu VM. The API starts with an empty database: no sample users, books,
or conversations are created. Account creation in the app remains available to
real users.

The `backend/setup-oci.sh` script installs Python and Caddy, runs the API as a
restricted Linux service, stores SQLite data and photos under
`/var/lib/librolab`, and configures Caddy to obtain HTTPS certificates. Run it
only on a fresh VM dedicated to LibroLab; it replaces the Caddyfile and keeps a
timestamped copy of the previous one.

## 1. Create an Always Free VM

In the OCI Console:

1. Create an Ubuntu ARM VM using the Ampere A1 shape and verify the console
   marks the selected resources as **Always Free eligible** before creating it.
   At the time this guide was prepared, OCI lists up to 2 OCPUs and 12 GB RAM
   for A1, plus 200 GB total block volume, subject to the tenancy's quotas and
   home-region availability. Starting at 1 OCPU and 6 GB RAM leaves room within
   that published A1 allowance. Do not upgrade the tenancy or select paid
   capacity.
2. Keep the CPU, memory, and boot-volume allocation within the current Always
   Free quotas shown in your OCI Console. Availability depends on your home
   region.
3. Use your own SSH key pair. Upload only the public key (`.pub`) to OCI. Keep
   the private key on your computer and never send it in chat.
4. Assign a public IPv4 address. In the VM's subnet security list or network
   security group, allow inbound TCP port 22 only from your own IP, and inbound
   TCP ports 80 and 443 from the internet. Do not expose port 8765.

Free VM capacity is not guaranteed. OCI may reclaim some idle Always Free
compute instances under its published utilization policy; Always Free is not an
uptime guarantee. Review the current [OCI Always Free resource and usage
rules](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm)
before creating resources, and avoid using anything the console marks as paid.

## 2. Set up a public HTTPS hostname

Use a domain or subdomain that you control, and create an A record pointing to
the VM's public IPv4 address. Wait until that hostname resolves before running
the setup script. Remove an incorrect AAAA record unless the VM has working
public IPv6 connectivity.

Caddy requests and renews a free TLS certificate automatically. The hostname
must resolve publicly, and OCI plus the VM firewall must allow inbound ports 80
and 443. Do not use the raw IP address as the API hostname.

## 3. Create an SSH key and copy the API

In PowerShell, create a key if you do not already have one for this VM:

```powershell
ssh-keygen -t ed25519 -f "$env:USERPROFILE\.ssh\librolab-oci" -C "LibroLab OCI"
```

Upload the resulting `.pub` file when creating the VM. After the VM is ready, set its IP in PowerShell and copy just the backend
source and setup script to the Ubuntu user's home folder:

```powershell
$vmIp = "YOUR_VM_PUBLIC_IP"
scp -i "$env:USERPROFILE\.ssh\librolab-oci" `
  .\backend\server.py .\backend\setup-oci.sh `
  "ubuntu@${vmIp}:/home/ubuntu/"
```

Replace `YOUR_VM_PUBLIC_IP` with the VM's actual public IPv4 address. The
private SSH key stays on your computer.

## 4. Install and start the service

Connect to the VM and run the setup script with the hostname from step 2:

```powershell
ssh -i "$env:USERPROFILE\.ssh\librolab-oci" "ubuntu@$vmIp"
```

Then, in the remote Ubuntu shell:

```bash
sudo bash /home/ubuntu/setup-oci.sh api.your-domain.example
```

The script binds the API only to `127.0.0.1:8765`; public traffic reaches it
through Caddy over HTTPS. Port 8765 must remain closed in OCI and the VM
firewall. The SQLite database and uploaded photos are kept in
`/var/lib/librolab` across service restarts and VM reboots.

Check the HTTPS endpoint from your computer:

```powershell
Invoke-RestMethod https://api.your-domain.example/api/health
```

It should return `ok: true` and `service: librolab-api`. If it does not, check
the DNS A record, OCI ingress rules for ports 80 and 443, and these VM logs:

```bash
sudo systemctl status librolab-api caddy --no-pager
sudo journalctl -u librolab-api -u caddy -n 100 --no-pager
```

## 5. Point the app at the server

After the HTTPS health check succeeds, change `api-config.js` to the actual
hostname:

```js
window.LIBROLAB_API_BASE = "https://api.your-domain.example/api";
```

Then build and verify the APK from PowerShell:

```powershell
.\android\build-apk.ps1
```

The new `android\build\LibroLab.apk` will use the hosted API. This workspace's
current APK still uses local development addresses and is not ready to share
for public use.

To create the first administrator, connect to the VM and run:

```bash
sudo -u librolab env LIBROLAB_DATA_DIR=/var/lib/librolab \
  /usr/bin/python3 /opt/librolab/server.py --create-admin
```

Choose a unique, strong password. This command creates only the administrator
you enter; normal users create their own accounts in the app.

## Data and cost notes

Keep the VM and its storage within the Always Free limits displayed by OCI.
Take database and upload backups to storage you control; a VM disk is not a
backup. The backend currently uses single-instance SQLite storage, so this
setup is intended for a small deployment and is not a managed high-availability
service. Monitor OCI usage and the instance's idle-reclamation policy.

No OCI VM or permanent public API has been created from this workspace. The
current `api-config.js` points at the local development API; OCI deployment
still requires an account session, VM, DNS hostname, and public IP.
