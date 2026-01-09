# Quick Start - VPS Deployment

## 🚀 Fast Track Deployment (5 Minutes)

### Step 1: Upload Files to VPS
From your Windows machine (PowerShell):
```powershell
# Replace YOUR_VPS_IP with your actual VPS IP
$VPS_IP = "YOUR_VPS_IP"

# Upload all files
scp -r * root@${VPS_IP}:/tmp/voiceresume/
```

Or use FileZilla/WinSCP to upload all files to `/tmp/voiceresume/` on your VPS.

---

### Step 2: SSH to VPS & Run Deployment
```bash
# Connect to VPS
ssh root@YOUR_VPS_IP

# Move files to proper location
mkdir -p /home/voiceresume/app
mv /tmp/voiceresume/* /home/voiceresume/app/

# Make deployment script executable
chmod +x /home/voiceresume/app/deploy.sh

# Run deployment
cd /home/voiceresume/app
./deploy.sh
```

---

### Step 3: Configure Environment
```bash
# Copy example env file
cp .env.production.example .env

# Edit with your actual API keys
nano .env
```

Required values to change:
- `GROQ_API_KEY` - Your Groq API key
- `SECRET_KEY` - Generate new: `python -c "import secrets; print(secrets.token_hex(32))"`
- `ADMIN_USERNAME` - Your admin username
- `ADMIN_PASSWORD` - Your admin password
- `SUPABASE_*` - Your Supabase credentials

---

### Step 4: Start Application
```bash
# Restart the service
sudo systemctl restart voiceresume

# Check status
sudo systemctl status voiceresume

# View logs
sudo journalctl -u voiceresume -f
```

---

### Step 5: Verify Deployment
```bash
# Run health check
./health_check.sh server.voiceresume.xyz
```

Or test manually:
```bash
curl https://server.voiceresume.xyz/health
```

Expected response:
```json
{"status":"healthy","timestamp":"2026-01-09T...","service":"voice-to-resume-api"}
```

---

## ✅ Your API is Live!

| Endpoint | URL |
|----------|-----|
| **API Base** | `https://server.voiceresume.xyz` |
| **Health Check** | `https://server.voiceresume.xyz/health` |
| **Admin Panel** | `https://server.voiceresume.xyz/admin/` |
| **Start Session** | `POST https://server.voiceresume.xyz/api/start-session` |

---

## 🔧 Useful Commands

```bash
# Restart application
sudo systemctl restart voiceresume

# View live logs
sudo journalctl -u voiceresume -f

# Check Nginx
sudo nginx -t && sudo systemctl reload nginx

# Check SSL certificate
sudo certbot certificates

# Renew SSL
sudo certbot renew

# Check disk space
df -h

# Clean old outputs
find /home/voiceresume/app/outputs -mtime +7 -delete
```

---

## 📋 Files Included

| File | Purpose |
|------|---------|
| `VPS_DEPLOYMENT.md` | Full deployment guide |
| `deploy.sh` | Automated deployment script |
| `gunicorn.conf.py` | Production server config |
| `nginx.voiceresume.conf` | Nginx reverse proxy config |
| `voiceresume.service` | Systemd service file |
| `.env.production.example` | Environment template |
| `wsgi.py` | WSGI entry point |
| `health_check.sh` | Verify deployment health |
