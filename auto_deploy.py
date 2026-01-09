"""
Automated VPS Deployment Script for Voice Resume Backend
Deploys to server.voiceresume.xyz (174.138.51.180)
"""
import paramiko
import os
import time
from scp import SCPClient

# VPS Configuration
VPS_IP = "159.89.153.48"
VPS_USER = "root"
VPS_PASSWORD = "BirthR1602Ha"
APP_DIR = "/home/voiceresume/app"
DOMAIN = "server.voiceresume.xyz"

# Local directory
LOCAL_DIR = os.path.dirname(os.path.abspath(__file__))

def create_ssh_client():
    """Create SSH client with password auth"""
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    print(f"Connecting to {VPS_IP}...")
    ssh.connect(VPS_IP, username=VPS_USER, password=VPS_PASSWORD, timeout=30)
    print("Connected!")
    return ssh

def run_command(ssh, command, show_output=True):
    """Run command on remote server"""
    print(f"\n>>> {command}")
    stdin, stdout, stderr = ssh.exec_command(command, timeout=300)
    
    # Wait for command to complete
    exit_status = stdout.channel.recv_exit_status()
    
    output = stdout.read().decode('utf-8', errors='replace')
    error = stderr.read().decode('utf-8', errors='replace')
    
    if show_output and output:
        print(output)
    if error:
        print(f"STDERR: {error}")
    
    return exit_status, output, error

def upload_files(ssh):
    """Upload application files to VPS"""
    print("\n" + "="*60)
    print("UPLOADING FILES")
    print("="*60)
    
    with SCPClient(ssh.get_transport()) as scp:
        # Files to upload
        files = [
            "app.py",
            "config.py",
            "admin_routes.py",
            "wsgi.py",
            "gunicorn.conf.py",
            "requirements.txt",
            ".env",  # Upload the actual .env
            ".env.production.example",
        ]
        
        # Upload main files
        for f in files:
            local_path = os.path.join(LOCAL_DIR, f)
            if os.path.exists(local_path):
                print(f"Uploading {f}...")
                scp.put(local_path, f"{APP_DIR}/{f}")
        
        # Upload directories
        directories = ["services", "utils", "templates", "static"]
        for d in directories:
            local_path = os.path.join(LOCAL_DIR, d)
            if os.path.exists(local_path):
                print(f"Uploading {d}/...")
                scp.put(local_path, APP_DIR, recursive=True)

def main():
    print("="*60)
    print("VOICE RESUME - AUTOMATED VPS DEPLOYMENT")
    print(f"Target: {VPS_IP} ({DOMAIN})")
    print("="*60)
    
    ssh = create_ssh_client()
    
    try:
        # Step 1: Update system
        print("\n[1/10] Updating system packages...")
        run_command(ssh, "apt update && apt upgrade -y", show_output=False)
        
        # Step 2: Install dependencies
        print("\n[2/10] Installing system dependencies...")
        run_command(ssh, """
            apt install -y python3.12 python3.12-venv python3-pip nginx certbot python3-certbot-nginx git curl wget unzip build-essential libffi-dev libssl-dev
        """, show_output=False)
        
        # Step 3: Install TeX Live (for PDF generation)
        print("\n[3/10] Installing TeX Live (this takes a while)...")
        run_command(ssh, """
            DEBIAN_FRONTEND=noninteractive apt install -y texlive-latex-base texlive-latex-extra texlive-fonts-recommended texlive-fonts-extra latexmk || echo "TeX partial install"
        """, show_output=False)
        
        # Step 4: Create user and directories
        print("\n[4/10] Setting up user and directories...")
        run_command(ssh, f"""
            id -u voiceresume &>/dev/null || useradd -m -s /bin/bash voiceresume
            mkdir -p {APP_DIR}
            mkdir -p {APP_DIR}/logs
            mkdir -p {APP_DIR}/uploads
            mkdir -p {APP_DIR}/outputs
            mkdir -p {APP_DIR}/temp
            mkdir -p {APP_DIR}/static
            chown -R voiceresume:voiceresume /home/voiceresume
        """)
        
        # Step 5: Upload files
        print("\n[5/10] Uploading application files...")
        upload_files(ssh)
        
        # Step 6: Create virtual environment and install deps
        print("\n[6/10] Setting up Python virtual environment...")
        run_command(ssh, f"""
            cd {APP_DIR}
            python3.12 -m venv venv || python3 -m venv venv
            source venv/bin/activate
            pip install --upgrade pip setuptools wheel
            pip install -r requirements.txt
            pip install gunicorn gevent gevent-websocket
        """)
        
        # Step 7: Update .env for production
        print("\n[7/10] Configuring production environment...")
        run_command(ssh, f"""
            cd {APP_DIR}
            sed -i 's/SOCKETIO_ASYNC_MODE=threading/SOCKETIO_ASYNC_MODE=gevent/g' .env
            echo "" >> .env
            echo "FLASK_ENV=production" >> .env
            echo "DEBUG=False" >> .env
        """)
        
        # Step 8: Create systemd service
        print("\n[8/10] Creating systemd service...")
        service_content = f"""[Unit]
Description=Voice Resume Backend
After=network.target

[Service]
User=voiceresume
Group=voiceresume
WorkingDirectory={APP_DIR}
Environment="PATH={APP_DIR}/venv/bin"
EnvironmentFile={APP_DIR}/.env
ExecStart={APP_DIR}/venv/bin/gunicorn --bind 127.0.0.1:5000 --workers 4 --worker-class geventwebsocket.gunicorn.workers.GeventWebSocketWorker --timeout 120 app:app
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
"""
        run_command(ssh, f"cat > /etc/systemd/system/voiceresume.service << 'SERVICEEOF'\n{service_content}\nSERVICEEOF")
        
        run_command(ssh, """
            systemctl daemon-reload
            systemctl enable voiceresume
        """)
        
        # Step 9: Configure Nginx
        print("\n[9/10] Configuring Nginx...")
        nginx_config = f"""
upstream voiceresume_backend {{
    server 127.0.0.1:5000;
}}

server {{
    listen 80;
    server_name {DOMAIN} {VPS_IP};
    
    client_max_body_size 50M;
    
    location / {{
        proxy_pass http://voiceresume_backend;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 120s;
        proxy_send_timeout 120s;
    }}
    
    location /socket.io/ {{
        proxy_pass http://voiceresume_backend/socket.io/;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_read_timeout 86400;
    }}
}}
"""
        run_command(ssh, f"cat > /etc/nginx/sites-available/voiceresume << 'NGINXEOF'\n{nginx_config}\nNGINXEOF")
        
        run_command(ssh, """
            ln -sf /etc/nginx/sites-available/voiceresume /etc/nginx/sites-enabled/
            rm -f /etc/nginx/sites-enabled/default
            nginx -t && systemctl reload nginx
        """)
        
        # Step 10: Set permissions and start
        print("\n[10/10] Starting application...")
        run_command(ssh, f"""
            chown -R voiceresume:voiceresume {APP_DIR}
            chmod -R 755 {APP_DIR}
            chmod 600 {APP_DIR}/.env
            systemctl restart voiceresume
            sleep 3
            systemctl status voiceresume --no-pager
        """)
        
        # Configure firewall
        print("\n[EXTRA] Configuring firewall...")
        run_command(ssh, """
            ufw allow OpenSSH
            ufw allow 'Nginx Full'
            echo "y" | ufw enable || true
        """)
        
        # Test health endpoint
        print("\n[TEST] Testing application...")
        time.sleep(5)
        status, output, _ = run_command(ssh, "curl -s http://127.0.0.1:5000/health")
        
        print("\n" + "="*60)
        print("DEPLOYMENT COMPLETE!")
        print("="*60)
        print(f"""
Your Voice Resume API is now live!

📍 API Base URL: http://{VPS_IP}
📍 Health Check: http://{VPS_IP}/health
📍 Admin Panel:  http://{VPS_IP}/admin/

For HTTPS with domain {DOMAIN}:
1. Point your domain DNS A record to {VPS_IP}
2. Run: sudo certbot --nginx -d {DOMAIN}

Useful commands:
- View logs: journalctl -u voiceresume -f
- Restart: systemctl restart voiceresume
- Status: systemctl status voiceresume
""")
        
    except Exception as e:
        print(f"\nERROR: {str(e)}")
        import traceback
        traceback.print_exc()
    finally:
        ssh.close()

if __name__ == "__main__":
    main()
