"""
Admin Panel Routes for Resume Builder AI
Provides dashboard, database management, and API configuration
"""

from flask import Blueprint, render_template, request, jsonify, session, redirect, url_for
from functools import wraps
from datetime import datetime, timedelta
import os
import json
from supabase import create_client, Client
from config import Config
from utils.settings_manager import settings_manager

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')

# Admin credentials (in production, use proper user management)
ADMIN_USERNAME = os.getenv('ADMIN_USERNAME', 'HamzaAkmal2026')
ADMIN_PASSWORD = os.getenv('ADMIN_PASSWORD', 'Hamza@2026@ResumeAI')

# Supabase client
supabase: Client = create_client(
    os.getenv('SUPABASE_URL'),
    os.getenv('SUPABASE_SERVICE_KEY')  # Use service key for admin access
)

def admin_required(f):
    """Decorator to require admin login"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('admin_logged_in'):
            return redirect(url_for('admin.login'))
        return f(*args, **kwargs)
    return decorated_function


@admin_bp.route('/login', methods=['GET', 'POST'])
def login():
    """Admin login page"""
    if request.method == 'POST':
        data = request.json
        username = data.get('username')
        password = data.get('password')
        
        # Debug logging
        print(f"🔐 Login attempt - Username: '{username}'")
        print(f"🔐 Expected - Username: '{ADMIN_USERNAME}', Password length: {len(ADMIN_PASSWORD) if ADMIN_PASSWORD else 0}")
        print(f"🔐 Match - Username: {username == ADMIN_USERNAME}, Password: {password == ADMIN_PASSWORD}")
        
        if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
            session['admin_logged_in'] = True
            session['admin_username'] = username
            return jsonify({'success': True})
        else:
            return jsonify({'success': False, 'error': 'Invalid credentials'}), 401
    
    return render_template('admin_login.html')


@admin_bp.route('/logout')
def logout():
    """Admin logout"""
    session.pop('admin_logged_in', None)
    session.pop('admin_username', None)
    return redirect(url_for('admin.login'))


@admin_bp.route('/')
@admin_required
def dashboard():
    """Main admin dashboard"""
    return render_template('admin_dashboard.html')


@admin_bp.route('/api/stats')
@admin_required
def get_stats():
    """Get database statistics"""
    try:
        stats = {}
        
        # Get total resumes
        resumes = supabase.table('resumes').select('id', count='exact').execute()
        stats['total_resumes'] = resumes.count if hasattr(resumes, 'count') else 0
        
        # Get total downloads
        downloads = supabase.table('downloads').select('id', count='exact').execute()
        stats['total_downloads'] = downloads.count if hasattr(downloads, 'count') else 0
        
        # Get total users
        try:
            users = supabase.table('profiles').select('id', count='exact').execute()
            stats['total_users'] = users.count if hasattr(users, 'count') else 0
        except:
            stats['total_users'] = 0
        
        # Get resumes created today
        today = datetime.utcnow().date().isoformat()
        resumes_today = supabase.table('resumes')\
            .select('id', count='exact')\
            .gte('created_at', today)\
            .execute()
        stats['resumes_today'] = resumes_today.count if hasattr(resumes_today, 'count') else 0
        
        # Get recent resumes
        recent_resumes = supabase.table('resumes')\
            .select('id,title,created_at,template_id')\
            .order('created_at', desc=True)\
            .limit(10)\
            .execute()
        stats['recent_resumes'] = recent_resumes.data if recent_resumes.data else []
        
        # Get template distribution
        template_stats = {}
        all_resumes = supabase.table('resumes').select('template_id').execute()
        if all_resumes.data:
            for resume in all_resumes.data:
                template = resume.get('template_id', 'unknown')
                template_stats[template] = template_stats.get(template, 0) + 1
        stats['template_distribution'] = template_stats
        
        return jsonify(stats)
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@admin_bp.route('/database')
@admin_required
def database_viewer():
    """Database viewer page"""
    return render_template('admin_database.html')


@admin_bp.route('/api/tables')
@admin_required
def get_tables():
    """Get list of all tables"""
    tables = [
        {'name': 'resumes', 'description': 'User resumes'},
        {'name': 'downloads', 'description': 'Download history'},
        {'name': 'profiles', 'description': 'User profiles'},
    ]
    return jsonify(tables)


@admin_bp.route('/api/table/<table_name>')
@admin_required
def get_table_data(table_name):
    """Get data from specific table"""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 50, type=int)
        
        # Calculate offset
        offset = (page - 1) * per_page
        
        # Get data with pagination
        response = supabase.table(table_name)\
            .select('*')\
            .range(offset, offset + per_page - 1)\
            .execute()
        
        # Get total count
        count_response = supabase.table(table_name).select('id', count='exact').execute()
        total = count_response.count if hasattr(count_response, 'count') else len(response.data)
        
        return jsonify({
            'data': response.data,
            'total': total,
            'page': page,
            'per_page': per_page,
            'total_pages': (total + per_page - 1) // per_page
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@admin_bp.route('/api/table/<table_name>/<record_id>', methods=['GET', 'PUT', 'DELETE'])
@admin_required
def manage_record(table_name, record_id):
    """CRUD operations on specific record"""
    try:
        if request.method == 'GET':
            # Get single record
            response = supabase.table(table_name)\
                .select('*')\
                .eq('id', record_id)\
                .single()\
                .execute()
            return jsonify(response.data)
        
        elif request.method == 'PUT':
            # Update record
            data = request.json
            response = supabase.table(table_name)\
                .update(data)\
                .eq('id', record_id)\
                .execute()
            return jsonify({'success': True, 'data': response.data})
        
        elif request.method == 'DELETE':
            # Delete record
            supabase.table(table_name)\
                .delete()\
                .eq('id', record_id)\
                .execute()
            return jsonify({'success': True})
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@admin_bp.route('/settings')
@admin_required
def settings():
    """API settings page"""
    return render_template('admin_settings.html')


@admin_bp.route('/api/settings', methods=['GET', 'POST'])
@admin_required
def manage_settings():
    """Get or update API settings"""
    try:
        if request.method == 'GET':
            # Load current settings from settings manager
            current_settings = settings_manager.load_settings()
            
            # Return settings with masked API keys for display
            api_key = current_settings.get('groq_api_key', '')
            supabase_key = current_settings.get('supabase_key', '')
            
            response = {
                'groq_api_key': api_key,  # Show full key for editing
                'groq_api_key_masked': api_key[:10] + '...' + api_key[-4:] if len(api_key) > 14 else api_key,
                'groq_model': current_settings.get('groq_model', 'moonshotai/kimi-k2-instruct-0905'),
                'supabase_url': current_settings.get('supabase_url', ''),
                'supabase_key': supabase_key,  # Show full key for editing
                'supabase_key_masked': supabase_key[:10] + '...' + supabase_key[-4:] if len(supabase_key) > 14 else supabase_key,
                'last_updated': current_settings.get('last_updated', '')
            }
            return jsonify(response)
        
        elif request.method == 'POST':
            # Update settings
            data = request.json
            
            # Save settings using settings manager
            if settings_manager.save_settings(data):
                return jsonify({'success': True, 'message': 'Settings updated successfully. Changes will take effect immediately for new requests.'})
            else:
                return jsonify({'error': 'Failed to save settings'}), 500
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@admin_bp.route('/api/settings/test', methods=['POST'])
@admin_required
def test_api_connection():
    """Test API connections using current settings"""
    try:
        results = {}
        
        # Get current settings
        current_settings = settings_manager.load_settings()
        
        # Test Groq API
        try:
            from groq import Groq
            api_key = current_settings.get('groq_api_key')
            model = current_settings.get('groq_model', 'moonshotai/kimi-k2-instruct-0905')
            
            if not api_key:
                results['groq'] = {'status': 'error', 'message': 'No API key configured'}
            else:
                client = Groq(api_key=api_key)
                response = client.chat.completions.create(
                    messages=[{"role": "user", "content": "test"}],
                    model=model,
                    max_tokens=10
                )
                results['groq'] = {
                    'status': 'success', 
                    'message': f'Groq API connected successfully using model: {model}'
                }
        except Exception as e:
            results['groq'] = {'status': 'error', 'message': str(e)}
        
        # Test Supabase
        try:
            response = supabase.table('resumes').select('id').limit(1).execute()
            results['supabase'] = {'status': 'success', 'message': 'Supabase connected successfully'}
        except Exception as e:
            results['supabase'] = {'status': 'error', 'message': str(e)}
        
        return jsonify(results)
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@admin_bp.route('/api/models')
@admin_required
def get_available_models():
    """Get list of available AI models"""
    models = {
        'groq': [
            'llama-3.3-70b-versatile',
            'llama-3.1-70b-versatile',
            'llama-3.1-8b-instant',
            'mixtral-8x7b-32768',
            'gemma2-9b-it',
            'moonshotai/kimi-k2-instruct-0905'
        ]
    }
    return jsonify(models)


@admin_bp.route('/logs')
@admin_required
def view_logs():
    """View application logs"""
    return render_template('admin_logs.html')


@admin_bp.route('/api/logs')
@admin_required
def get_logs():
    """Get application logs"""
    try:
        log_file = 'app.log'
        lines = request.args.get('lines', 100, type=int)
        
        if os.path.exists(log_file):
            with open(log_file, 'r') as f:
                all_lines = f.readlines()
                recent_lines = all_lines[-lines:]
                return jsonify({'logs': recent_lines})
        else:
            return jsonify({'logs': ['No log file found']})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
