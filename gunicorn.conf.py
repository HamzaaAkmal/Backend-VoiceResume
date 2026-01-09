# Gunicorn Configuration for Voice Resume Backend
# Production configuration for VPS deployment at server.voiceresume.xyz

import multiprocessing
import os

# ============== Server Socket ==============
bind = "127.0.0.1:5000"
backlog = 2048

# ============== Worker Configuration ==============
# Use gevent workers for WebSocket support (Socket.IO)
workers = multiprocessing.cpu_count() * 2 + 1
worker_class = "geventwebsocket.gunicorn.workers.GeventWebSocketWorker"
worker_connections = 1000
threads = 1  # Only relevant for gthread workers

# ============== Timeouts ==============
# Increased timeouts for PDF generation (can take 30-60s)
timeout = 120
graceful_timeout = 30
keepalive = 5

# ============== Process Naming ==============
proc_name = "voiceresume"

# ============== Server Mechanics ==============
daemon = False
pidfile = "/home/voiceresume/app/gunicorn.pid"
umask = 0o002
user = "voiceresume"
group = "voiceresume"
tmp_upload_dir = None

# ============== Logging ==============
accesslog = "/home/voiceresume/app/logs/access.log"
errorlog = "/home/voiceresume/app/logs/error.log"
loglevel = "info"
capture_output = True
enable_stdio_inheritance = True

# Access log format
access_log_format = '%(h)s %(l)s %(u)s %(t)s "%(r)s" %(s)s %(b)s "%(f)s" "%(a)s" %(D)s'

# ============== Performance & Security ==============
# Restart workers periodically to prevent memory leaks
max_requests = 1000
max_requests_jitter = 50

# Limit request sizes
limit_request_line = 4094
limit_request_fields = 100
limit_request_field_size = 8190

# ============== Environment ==============
raw_env = [
    "FLASK_ENV=production",
    "PYTHONUNBUFFERED=1",
]

# ============== Hooks ==============
def on_starting(server):
    """Called just before the master process is initialized."""
    pass

def on_reload(server):
    """Called to recycle workers during a reload via SIGHUP."""
    pass

def worker_int(worker):
    """Called when a worker received SIGINT or SIGQUIT."""
    pass

def pre_fork(server, worker):
    """Called just before a worker is forked."""
    pass

def post_fork(server, worker):
    """Called just after a worker has been forked."""
    pass

def post_worker_init(worker):
    """Called just after a worker has initialized the application."""
    pass

def worker_exit(server, worker):
    """Called just after a worker has been exited, in the master process."""
    pass
