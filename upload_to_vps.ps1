# Quick Upload Script for Voice Resume Backend
# Run this from your LOCAL Windows machine to upload files to VPS

# VPS Configuration
$VPS_IP = "YOUR_VPS_IP_HERE"  # Replace with your VPS IP
$VPS_USER = "voiceresume"     # Or root for initial setup
$APP_DIR = "/home/voiceresume/app"

# Files to exclude from upload
$EXCLUDE = @(
    "__pycache__",
    "*.pyc",
    "venv",
    ".git",
    "outputs/*",
    "temp/*",
    "uploads/*",
    "*.log",
    ".env"  # Don't upload local .env, configure on server
)

Write-Host "================================================" -ForegroundColor Blue
Write-Host "  Voice Resume Backend - Upload to VPS          " -ForegroundColor Blue
Write-Host "================================================" -ForegroundColor Blue
Write-Host ""

# Check if scp is available
if (-not (Get-Command scp -ErrorAction SilentlyContinue)) {
    Write-Host "Error: scp not found. Install OpenSSH or use WinSCP." -ForegroundColor Red
    exit 1
}

# Get current directory
$SOURCE_DIR = Get-Location

Write-Host "Source: $SOURCE_DIR" -ForegroundColor Yellow
Write-Host "Target: $VPS_USER@$VPS_IP`:$APP_DIR" -ForegroundColor Yellow
Write-Host ""

# Confirm upload
$confirm = Read-Host "Proceed with upload? (y/n)"
if ($confirm -ne "y") {
    Write-Host "Upload cancelled." -ForegroundColor Red
    exit 0
}

# Upload main files
Write-Host "Uploading files..." -ForegroundColor Green

# Upload Python files
scp *.py ${VPS_USER}@${VPS_IP}:${APP_DIR}/

# Upload requirements
scp requirements.txt ${VPS_USER}@${VPS_IP}:${APP_DIR}/

# Upload configuration files
scp gunicorn.conf.py ${VPS_USER}@${VPS_IP}:${APP_DIR}/
scp nginx.voiceresume.conf ${VPS_USER}@${VPS_IP}:${APP_DIR}/
scp voiceresume.service ${VPS_USER}@${VPS_IP}:${APP_DIR}/
scp deploy.sh ${VPS_USER}@${VPS_IP}:${APP_DIR}/
scp .env.production.example ${VPS_USER}@${VPS_IP}:${APP_DIR}/
scp VPS_DEPLOYMENT.md ${VPS_USER}@${VPS_IP}:${APP_DIR}/

# Upload services directory
scp -r services ${VPS_USER}@${VPS_IP}:${APP_DIR}/

# Upload utils directory
scp -r utils ${VPS_USER}@${VPS_IP}:${APP_DIR}/

# Upload templates directory
scp -r templates ${VPS_USER}@${VPS_IP}:${APP_DIR}/

Write-Host ""
Write-Host "================================================" -ForegroundColor Green
Write-Host "  Upload Complete!                              " -ForegroundColor Green
Write-Host "================================================" -ForegroundColor Green
Write-Host ""
Write-Host "Next steps on VPS:" -ForegroundColor Yellow
Write-Host "1. SSH to server: ssh $VPS_USER@$VPS_IP"
Write-Host "2. Run deployment: cd $APP_DIR && sudo ./deploy.sh"
Write-Host "3. Configure .env file"
Write-Host ""
