"""
Upload files to VPS using Fabric
"""
from fabric import Connection
import os
import time

VPS_IP = "174.138.51.180"
VPS_USER = "root"
VPS_PASSWORD = "BirthR1602Ha"
APP_DIR = "/home/voiceresume/app"
LOCAL_DIR = os.path.dirname(os.path.abspath(__file__))

def upload_directory(conn, local_path, remote_path):
    """Recursively upload a directory"""
    conn.run(f"mkdir -p {remote_path}", warn=True, hide=True)
    
    for item in os.listdir(local_path):
        local_item = os.path.join(local_path, item)
        remote_item = f"{remote_path}/{item}"
        
        if item in ['__pycache__', 'venv', '.git', 'outputs', 'temp', 'uploads', 'logs']:
            continue
            
        if os.path.isfile(local_item):
            print(f"    {item}")
            conn.put(local_item, remote_item)
        elif os.path.isdir(local_item):
            upload_directory(conn, local_item, remote_item)

def main():
    print("="*60)
    print("VOICE RESUME - VPS DEPLOYMENT")
    print("="*60)
    
    # Connect using Fabric
    print(f"\nConnecting to {VPS_IP}...")
    conn = Connection(
        host=VPS_IP,
        user=VPS_USER,
        connect_kwargs={"password": VPS_PASSWORD},
        connect_timeout=60
    )
    
    # Test connection
    result = conn.run("hostname", hide=True)
    print(f"Connected to: {result.stdout.strip()}")
    
    # Upload main Python files
    main_files = [
        'app.py', 'config.py', 'admin_routes.py', 'wsgi.py',
        '.env', 'requirements.txt'
    ]
    
    print("\n[1/6] Uploading main files...")
    for f in main_files:
        local_path = os.path.join(LOCAL_DIR, f)
        if os.path.exists(local_path):
            print(f"  {f}")
            conn.put(local_path, f"{APP_DIR}/{f}")
    
    # Upload directories
    directories = ['services', 'utils', 'templates']
    print("\n[2/6] Uploading directories...")
    for d in directories:
        local_path = os.path.join(LOCAL_DIR, d)
        if os.path.exists(local_path):
            print(f"  {d}/")
            upload_directory(conn, local_path, f"{APP_DIR}/{d}")
    
    # Fix environment file for production
    print("\n[3/6] Configuring environment...")
    conn.run("sed -i 's/SOCKETIO_ASYNC_MODE=threading/SOCKETIO_ASYNC_MODE=gevent/g' /home/voiceresume/app/.env", warn=True)
    conn.run("echo 'FLASK_ENV=production' >> /home/voiceresume/app/.env", warn=True)
    conn.run("chown -R voiceresume:voiceresume /home/voiceresume/app")
    conn.run("chmod 600 /home/voiceresume/app/.env")
    print("  Environment configured")
    
    # Create systemd service
    print("\n[4/6] Creating systemd service...")
    service = '''[Unit]
Description=Voice Resume Backend
After=network.target

[Service]
User=voiceresume
Group=voiceresume
WorkingDirectory=/home/voiceresume/app
Environment="PATH=/home/voiceresume/app/venv/bin"
EnvironmentFile=/home/voiceresume/app/.env
ExecStart=/home/voiceresume/app/venv/bin/gunicorn --bind 127.0.0.1:5000 --workers 4 --worker-class geventwebsocket.gunicorn.workers.GeventWebSocketWorker --timeout 120 app:app
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
'''
    conn.run(f"cat > /etc/systemd/system/voiceresume.service << 'SVCEOF'\n{service}\nSVCEOF")
    conn.run("systemctl daemon-reload")
    conn.run("systemctl enable voiceresume")
    print("  Service created")
    
    # Configure nginx
    print("\n[5/6] Configuring Nginx...")
    nginx_config = '''upstream voiceresume_backend {
    server 127.0.0.1:5000;
}

server {
    listen 80;
    server_name server.voiceresume.xyz 174.138.51.180;
    
    client_max_body_size 50M;
    
    location / {
        proxy_pass http://voiceresume_backend;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 120s;
    }
    
    location /socket.io/ {
        proxy_pass http://voiceresume_backend/socket.io/;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_read_timeout 86400;
    }
}
'''
    conn.run(f"cat > /etc/nginx/sites-available/voiceresume << 'NGXEOF'\n{nginx_config}\nNGXEOF")
    conn.run("ln -sf /etc/nginx/sites-available/voiceresume /etc/nginx/sites-enabled/")
    conn.run("rm -f /etc/nginx/sites-enabled/default", warn=True)
    conn.run("nginx -t")
    conn.run("systemctl reload nginx")
    print("  Nginx configured")
    
    # Start application
    print("\n[6/6] Starting application...")
    conn.run("systemctl restart voiceresume")
    time.sleep(5)
    
    # Check status
    result = conn.run("systemctl is-active voiceresume", warn=True, hide=True)
    status = result.stdout.strip()
    
    if status == "active":
        print(f"  ✓ Application is running!")
    else:
        print(f"  ✗ Application status: {status}")
        result = conn.run("journalctl -u voiceresume -n 20 --no-pager", warn=True)
        print(result.stdout)
    
    # Test health
    result = conn.run("curl -s http://127.0.0.1:5000/health", warn=True, hide=True)
    print(f"\n  Health check: {result.stdout}")
    
    conn.close()
    
    print("\n" + "="*60)
    print("DEPLOYMENT COMPLETE!")
    print("="*60)
    print(f"""
Your Voice Resume API is now live!

📍 API Base URL: http://{VPS_IP}
📍 Health Check: http://{VPS_IP}/health
📍 Admin Panel:  http://{VPS_IP}/admin/

Admin Credentials:
  Username: HamzaAkmal2026
  Password: Hamza@2026@ResumeAI

For HTTPS with your domain:
  1. Point DNS A record for server.voiceresume.xyz to {VPS_IP}
  2. Run: sudo certbot --nginx -d server.voiceresume.xyz
""")

if __name__ == "__main__":
    main()
