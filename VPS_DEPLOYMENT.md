# VPS Deployment Guide for Voice Resume Backend

## 🎯 Target: server.voiceresume.xyz

This guide will deploy the Voice to Resume backend Flask application on a VPS server with proper production configuration.

---

## 📋 Prerequisites

- **VPS**: Ubuntu 22.04 LTS or newer (recommended)
- **RAM**: Minimum 2GB (4GB recommended for PDF generation)
- **Storage**: Minimum 20GB
- **Domain**: server.voiceresume.xyz (A record pointing to VPS IP)
- **Ports**: 80, 443 open for HTTP/HTTPS

---

## 🚀 Step 1: Initial Server Setup

### 1.1 Connect to VPS
```bash
ssh root@your-vps-ip
```

### 1.2 Update System & Install Dependencies
```bash
# Update package list
apt update && apt upgrade -y

# Install essential packages
apt install -y python3.12 python3.12-venv python3-pip nginx certbot python3-certbot-nginx git curl wget unzip

# Install TeX Live for RenderCV PDF generation (CRITICAL!)
apt install -y texlive-full latexmk

# Install additional build dependencies
apt install -y build-essential libffi-dev libssl-dev
```

### 1.3 Create Application User
```bash
# Create dedicated user for the application
useradd -m -s /bin/bash voiceresume
usermod -aG sudo voiceresume

# Switch to the new user
su - voiceresume
```

---

## 📁 Step 2: Deploy Application

### 2.1 Clone/Upload Application
```bash
# Create app directory
mkdir -p /home/voiceresume/app
cd /home/voiceresume/app

# Option A: Clone from Git (if you have a repository)
# git clone https://github.com/your-repo/voice_to_resume.git .

# Option B: Upload files via SCP from your local machine
# Run this from your LOCAL machine:
# scp -r ./voice_to_resume/* voiceresume@your-vps-ip:/home/voiceresume/app/
```

### 2.2 Create Virtual Environment
```bash
cd /home/voiceresume/app

# Create virtual environment with Python 3.12
python3.12 -m venv venv

# Activate virtual environment
source venv/bin/activate

# Upgrade pip
pip install --upgrade pip setuptools wheel
```

### 2.3 Install Dependencies
```bash
# Install Python requirements
pip install -r requirements.txt

# Install gunicorn for production
pip install gunicorn

# Verify RenderCV installation
python -c "import rendercv; print('RenderCV OK')"
```

### 2.4 Create Production Environment File
```bash
# Create .env file
nano /home/voiceresume/app/.env
```

Add the following content (replace with your actual keys):
```env
# Production Environment Configuration
FLASK_ENV=production
DEBUG=False

# API Keys (KEEP SECURE!)
GROQ_API_KEY=your_groq_api_key_here
SECRET_KEY=your_super_secure_production_secret_key_here
EXA_API_KEY=your_exa_api_key_here

# Admin Panel Credentials (CHANGE THESE!)
ADMIN_USERNAME=your_admin_username
ADMIN_PASSWORD=your_secure_admin_password

# Groq API Configuration
DEFAULT_MODEL=moonshotai/kimi-k2-instruct-0905
SOCKETIO_ASYNC_MODE=gevent

# Supabase Configuration
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=your_supabase_anon_key
SUPABASE_SERVICE_KEY=your_supabase_service_key

# Production Settings
HOST=0.0.0.0
PORT=5000
```

### 2.5 Create Required Directories
```bash
# Create necessary directories with proper permissions
mkdir -p /home/voiceresume/app/uploads
mkdir -p /home/voiceresume/app/outputs  
mkdir -p /home/voiceresume/app/temp
mkdir -p /home/voiceresume/app/logs

# Set permissions
chmod -R 755 /home/voiceresume/app
chown -R voiceresume:voiceresume /home/voiceresume/app
```

---

## ⚙️ Step 3: Configure Gunicorn (Production Server)

### 3.1 Create Gunicorn Configuration
```bash
nano /home/voiceresume/app/gunicorn.conf.py
```

Add the following content:
```python
# Gunicorn Configuration for Voice Resume Backend
import multiprocessing
import os

# Server Socket
bind = "127.0.0.1:5000"
backlog = 2048

# Worker Processes
workers = multiprocessing.cpu_count() * 2 + 1
worker_class = "geventwebsocket.gunicorn.workers.GeventWebSocketWorker"
worker_connections = 1000
timeout = 120
keepalive = 5

# Process Naming
proc_name = "voiceresume"

# Server Mechanics
daemon = False
pidfile = "/home/voiceresume/app/gunicorn.pid"
user = "voiceresume"
group = "voiceresume"

# Logging
accesslog = "/home/voiceresume/app/logs/access.log"
errorlog = "/home/voiceresume/app/logs/error.log"
loglevel = "info"
access_log_format = '%(h)s %(l)s %(u)s %(t)s "%(r)s" %(s)s %(b)s "%(f)s" "%(a)s"'

# SSL (handled by Nginx, not Gunicorn)
# keyfile = None
# certfile = None

# Environment
raw_env = [
    "FLASK_ENV=production",
]

# Graceful restart
graceful_timeout = 30
max_requests = 1000
max_requests_jitter = 50
```

### 3.2 Create Systemd Service
```bash
sudo nano /etc/systemd/system/voiceresume.service
```

Add the following content:
```ini
[Unit]
Description=Voice Resume Backend - AI CV Generator
After=network.target

[Service]
User=voiceresume
Group=voiceresume
WorkingDirectory=/home/voiceresume/app
Environment="PATH=/home/voiceresume/app/venv/bin"
EnvironmentFile=/home/voiceresume/app/.env
ExecStart=/home/voiceresume/app/venv/bin/gunicorn --config gunicorn.conf.py app:app
ExecReload=/bin/kill -s HUP $MAINPID
KillMode=mixed
TimeoutStopSec=5
PrivateTmp=true
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

### 3.3 Enable & Start Service
```bash
# Reload systemd
sudo systemctl daemon-reload

# Enable service to start on boot
sudo systemctl enable voiceresume

# Start the service
sudo systemctl start voiceresume

# Check status
sudo systemctl status voiceresume

# View logs
sudo journalctl -u voiceresume -f
```

---

## 🌐 Step 4: Configure Nginx Reverse Proxy

### 4.1 Create Nginx Configuration
```bash
sudo nano /etc/nginx/sites-available/voiceresume
```

Add the following content:
```nginx
# Voice Resume Backend - Nginx Configuration
# Domain: server.voiceresume.xyz

upstream voiceresume_backend {
    server 127.0.0.1:5000;
    keepalive 32;
}

# Redirect HTTP to HTTPS
server {
    listen 80;
    listen [::]:80;
    server_name server.voiceresume.xyz;
    
    location /.well-known/acme-challenge/ {
        root /var/www/html;
    }
    
    location / {
        return 301 https://$server_name$request_uri;
    }
}

# Main HTTPS Server
server {
    listen 443 ssl http2;
    listen [::]:443 ssl http2;
    server_name server.voiceresume.xyz;

    # SSL Configuration (will be auto-configured by Certbot)
    # ssl_certificate /etc/letsencrypt/live/server.voiceresume.xyz/fullchain.pem;
    # ssl_certificate_key /etc/letsencrypt/live/server.voiceresume.xyz/privkey.pem;
    
    # SSL Security Settings
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers ECDHE-ECDSA-AES128-GCM-SHA256:ECDHE-RSA-AES128-GCM-SHA256:ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384;
    ssl_prefer_server_ciphers off;
    ssl_session_cache shared:SSL:10m;
    ssl_session_timeout 1d;
    ssl_session_tickets off;

    # Security Headers
    add_header X-Frame-Options "SAMEORIGIN" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-XSS-Protection "1; mode=block" always;
    add_header Referrer-Policy "strict-origin-when-cross-origin" always;
    
    # CORS Headers (for frontend integration)
    add_header Access-Control-Allow-Origin "*" always;
    add_header Access-Control-Allow-Methods "GET, POST, OPTIONS, PUT, DELETE" always;
    add_header Access-Control-Allow-Headers "Origin, X-Requested-With, Content-Type, Accept, Authorization" always;
    
    # Handle preflight requests
    if ($request_method = 'OPTIONS') {
        add_header Access-Control-Allow-Origin "*";
        add_header Access-Control-Allow-Methods "GET, POST, OPTIONS, PUT, DELETE";
        add_header Access-Control-Allow-Headers "Origin, X-Requested-With, Content-Type, Accept, Authorization";
        add_header Access-Control-Max-Age 86400;
        add_header Content-Length 0;
        add_header Content-Type text/plain;
        return 204;
    }

    # File upload size limit (for resume uploads)
    client_max_body_size 50M;
    
    # Timeouts for long operations (PDF generation)
    proxy_connect_timeout 120s;
    proxy_send_timeout 120s;
    proxy_read_timeout 120s;

    # Logging
    access_log /var/log/nginx/voiceresume_access.log;
    error_log /var/log/nginx/voiceresume_error.log;

    # Main Application
    location / {
        proxy_pass http://voiceresume_backend;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # Disable buffering for streaming responses
        proxy_buffering off;
    }

    # WebSocket Support (Socket.IO)
    location /socket.io/ {
        proxy_pass http://voiceresume_backend/socket.io/;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # WebSocket specific timeouts
        proxy_connect_timeout 7d;
        proxy_send_timeout 7d;
        proxy_read_timeout 7d;
    }

    # Health Check Endpoint (for monitoring)
    location /health {
        proxy_pass http://voiceresume_backend/health;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        access_log off;
    }

    # Static Files (if any)
    location /static/ {
        alias /home/voiceresume/app/static/;
        expires 30d;
        add_header Cache-Control "public, immutable";
    }

    # Admin Panel
    location /admin/ {
        proxy_pass http://voiceresume_backend/admin/;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # Additional security for admin
        # Optional: Add IP whitelist
        # allow 1.2.3.4;  # Your IP
        # deny all;
    }
}
```

### 4.2 Enable Site & Test Configuration
```bash
# Create symbolic link to enable site
sudo ln -s /etc/nginx/sites-available/voiceresume /etc/nginx/sites-enabled/

# Remove default site (optional)
sudo rm /etc/nginx/sites-enabled/default

# Test Nginx configuration
sudo nginx -t

# Reload Nginx
sudo systemctl reload nginx
```

### 4.3 Install SSL Certificate (Let's Encrypt)
```bash
# Install SSL certificate
sudo certbot --nginx -d server.voiceresume.xyz

# Auto-renewal is set up automatically
# Test renewal:
sudo certbot renew --dry-run
```

---

## 🔧 Step 5: Production Configuration Updates

### 5.1 Update CORS Settings (if needed)
If your frontend is at a different domain (e.g., `voiceresume.xyz`), update [app.py](app.py) CORS:

```python
# In app.py, update CORS configuration
CORS(app, resources={
    r"/api/*": {
        "origins": [
            "https://voiceresume.xyz",
            "https://www.voiceresume.xyz",
            "https://server.voiceresume.xyz"
        ]
    }
})
```

### 5.2 Ensure Proper Path Configuration
The application should work with relative paths, but verify in [config.py](config.py):

```python
# Paths should be relative to app directory (already configured)
UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'uploads')
OUTPUT_FOLDER = os.path.join(os.path.dirname(__file__), 'outputs')
TEMP_FOLDER = os.path.join(os.path.dirname(__file__), 'temp')
```

---

## 🛡️ Step 6: Security Hardening

### 6.1 Firewall Configuration
```bash
# Install UFW if not already installed
sudo apt install ufw

# Allow SSH
sudo ufw allow OpenSSH

# Allow HTTP and HTTPS
sudo ufw allow 'Nginx Full'

# Enable firewall
sudo ufw enable

# Check status
sudo ufw status
```

### 6.2 Fail2Ban (Brute Force Protection)
```bash
# Install fail2ban
sudo apt install fail2ban

# Create custom configuration
sudo nano /etc/fail2ban/jail.local
```

Add:
```ini
[DEFAULT]
bantime = 3600
findtime = 600
maxretry = 5

[nginx-http-auth]
enabled = true

[nginx-limit-req]
enabled = true
```

```bash
# Restart fail2ban
sudo systemctl restart fail2ban
```

### 6.3 Secure Admin Credentials
**IMPORTANT**: Change the default admin credentials in your `.env` file!

```env
ADMIN_USERNAME=YourSecureUsername
ADMIN_PASSWORD=YourVerySecurePassword123!@#
```

---

## 📊 Step 7: Monitoring & Maintenance

### 7.1 Check Application Status
```bash
# Application status
sudo systemctl status voiceresume

# View application logs
sudo tail -f /home/voiceresume/app/logs/error.log
sudo tail -f /home/voiceresume/app/logs/access.log

# Nginx logs
sudo tail -f /var/log/nginx/voiceresume_access.log
sudo tail -f /var/log/nginx/voiceresume_error.log
```

### 7.2 Restart Application
```bash
# Restart application
sudo systemctl restart voiceresume

# Reload configuration (without downtime)
sudo systemctl reload voiceresume
```

### 7.3 Update Application
```bash
# Stop service
sudo systemctl stop voiceresume

# Pull updates (if using Git)
cd /home/voiceresume/app
git pull origin main

# Activate venv and update dependencies
source venv/bin/activate
pip install -r requirements.txt

# Start service
sudo systemctl start voiceresume
```

### 7.4 Cleanup Old Output Files (Cron Job)
```bash
# Add cron job to clean old files (older than 7 days)
crontab -e
```

Add:
```cron
# Clean up old output files daily at 3 AM
0 3 * * * find /home/voiceresume/app/outputs -type f -mtime +7 -delete
0 3 * * * find /home/voiceresume/app/temp -type f -mtime +1 -delete
0 3 * * * find /home/voiceresume/app/uploads -type f -mtime +1 -delete
```

---

## ✅ Step 8: Verification

### 8.1 Test Endpoints
```bash
# Health check
curl https://server.voiceresume.xyz/health

# Expected response:
# {"status":"healthy","timestamp":"2026-01-09T...","service":"voice-to-resume-api"}
```

### 8.2 Test API
```bash
# Test session start
curl -X POST https://server.voiceresume.xyz/api/start-session \
     -H "Content-Type: application/json"

# Test admin login page
curl https://server.voiceresume.xyz/admin/login
```

### 8.3 WebSocket Test
Open browser console on your frontend and test:
```javascript
const socket = io('https://server.voiceresume.xyz');
socket.on('connect', () => console.log('Connected!'));
socket.on('connected', (data) => console.log('Server response:', data));
```

---

## 🆘 Troubleshooting

### Common Issues

**1. "502 Bad Gateway" Error**
```bash
# Check if application is running
sudo systemctl status voiceresume

# Check application logs
sudo journalctl -u voiceresume -n 50

# Restart application
sudo systemctl restart voiceresume
```

**2. "Permission Denied" Errors**
```bash
# Fix ownership
sudo chown -R voiceresume:voiceresume /home/voiceresume/app

# Fix permissions
chmod -R 755 /home/voiceresume/app
chmod 600 /home/voiceresume/app/.env
```

**3. PDF Generation Fails**
```bash
# Check if TeX Live is installed
pdflatex --version

# If not installed
sudo apt install texlive-full latexmk
```

**4. WebSocket Connection Issues**
```bash
# Check Nginx WebSocket config
sudo nginx -t

# Ensure Socket.IO mode is correct in .env
SOCKETIO_ASYNC_MODE=gevent
```

**5. SSL Certificate Issues**
```bash
# Renew certificate manually
sudo certbot renew

# Check certificate status
sudo certbot certificates
```

---

## 📝 Quick Reference Commands

```bash
# Start application
sudo systemctl start voiceresume

# Stop application
sudo systemctl stop voiceresume

# Restart application
sudo systemctl restart voiceresume

# View logs
sudo journalctl -u voiceresume -f

# Reload Nginx
sudo systemctl reload nginx

# Test Nginx config
sudo nginx -t

# Check disk space
df -h

# Check memory
free -h

# Check running processes
htop
```

---

## 🔗 API Base URL

After deployment, your API will be available at:

**Base URL**: `https://server.voiceresume.xyz`

### Key Endpoints:
- `GET /health` - Health check
- `POST /api/start-session` - Start CV creation session
- `POST /api/transcribe` - Transcribe audio
- `POST /api/generate-cv` - Generate CV PDF
- `POST /api/premium/scrape-job` - Scrape job URL
- `POST /api/premium/optimize-cv` - Optimize CV for job
- `GET /admin/` - Admin dashboard

---

## 📞 Support

If you encounter issues:
1. Check application logs: `/home/voiceresume/app/logs/`
2. Check Nginx logs: `/var/log/nginx/`
3. Check system logs: `journalctl -u voiceresume`

---

**Last Updated**: January 9, 2026
**Version**: 1.0.0
