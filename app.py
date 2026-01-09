"""
Voice to Resume - Main Flask Application
AI-Powered CV Generation with Voice Interface
"""
import os
import sys
import json
import uuid
import zipfile
import tempfile
import subprocess
from datetime import datetime
from flask import Flask, render_template, request, jsonify, send_file, session
from flask_socketio import SocketIO, emit
from flask_cors import CORS

# Force UTF-8 encoding on Windows to avoid Unicode errors with RenderCV
if sys.platform == 'win32':
    import locale
    if sys.stdout.encoding != 'utf-8':
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    if sys.stderr.encoding != 'utf-8':
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    os.environ['PYTHONIOENCODING'] = 'utf-8'

from config import Config
from services.groq_service import GroqService
from services.cv_agent import CVAgent
from services.yaml_generator import YAMLGenerator
from services.cv_renderer import CVRenderer
from services.humanizer import ContentHumanizer
from services.voice_service import VoiceService, VoiceCallSession
from services.job_scraper import JobScraperService, JobKeywordsExtractor
from services.resume_parser import ResumeParserService
from services.cv_optimizer import CVOptimizerService
from services.cover_letter import CoverLetterService, OutreachMessageService
from services.data_sanitizer import DataSanitizer, sanitize_cv_data

app = Flask(__name__)
app.config.from_object(Config)
app.secret_key = os.getenv('SECRET_KEY', 'your-secret-key-change-this-in-production')
CORS(app)

# Socket.IO async mode:
# - Windows dev: default to 'threading' (no eventlet/gevent monkey-patching)
# - Linux prod: default to 'gevent' for WebSocket support behind gunicorn/nginx
socketio_async_mode = os.getenv('SOCKETIO_ASYNC_MODE')
if not socketio_async_mode:
    socketio_async_mode = 'threading' if sys.platform == 'win32' else 'gevent'

socketio = SocketIO(app, cors_allowed_origins="*", async_mode=socketio_async_mode)

# Register Admin Blueprint
from admin_routes import admin_bp
app.register_blueprint(admin_bp)

# Initialize settings manager
from utils.settings_manager import settings_manager
settings_manager.load_settings()

# Initialize services (they will use settings_manager internally)
groq_service = GroqService()  # Will auto-load API key from settings_manager
cv_agent = CVAgent(groq_service)
yaml_generator = YAMLGenerator()
cv_renderer = CVRenderer()
humanizer = ContentHumanizer(groq_service)
voice_service = VoiceService()  # Will auto-load API key from settings_manager

# Premium+ Services
job_scraper = JobScraperService(Config.EXA_API_KEY)
job_keywords_extractor = JobKeywordsExtractor(groq_service)
resume_parser = ResumeParserService(groq_service)
cv_optimizer = CVOptimizerService(groq_service)
cover_letter_service = CoverLetterService(groq_service)
outreach_message_service = OutreachMessageService(groq_service)

# Data Sanitizer - auto-fixes validation issues
data_sanitizer = DataSanitizer()

# Store active sessions
sessions = {}
voice_sessions = {}  # Separate storage for voice call sessions

@app.route('/health')
def health():
    """Health check endpoint for monitoring and load balancers"""
    return jsonify({
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "service": "voice-to-resume-api"
    }), 200

@app.route('/')
def index():
    """Main landing page"""
    return render_template('index.html')

@app.route('/form-mode')
def form_mode():
    """Manual form-based CV creation interface"""
    return render_template('form_mode.html')

@app.route('/preview')
def preview():
    """Real-time CV preview page"""
    return render_template('preview.html')

# ============== UTILITY ENDPOINTS ==============

@app.route('/api/sanitize-cv-data', methods=['POST'])
def sanitize_cv_data_endpoint():
    """
    Sanitize CV data - fix common validation issues automatically.
    This can be called before generating CV to preview/apply fixes.
    """
    data = request.json
    cv_data = data.get('cv_data', {})
    
    if not cv_data:
        return jsonify({'error': 'No CV data provided'}), 400
    
    try:
        sanitized_data, fixes_applied, warnings = sanitize_cv_data(cv_data)
        
        return jsonify({
            'success': True,
            'sanitized_data': sanitized_data,
            'fixes_applied': fixes_applied,
            'warnings': warnings,
            'total_fixes': len(fixes_applied),
            'total_warnings': len(warnings)
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ============== API ENDPOINTS ==============

@app.route('/api/start-session', methods=['POST'])
def start_session():
    """Start a new CV creation session"""
    session_id = str(uuid.uuid4())
    sessions[session_id] = {
        'id': session_id,
        'created_at': datetime.now().isoformat(),
        'cv_data': {},
        'conversation_history': [],
        'current_question': 0,
        'status': 'active'
    }
    
    # Get the first question from the agent
    intro, first_question = cv_agent.start_conversation()
    sessions[session_id]['conversation_history'].append({
        'role': 'assistant',
        'content': f"{intro}\n\n{first_question}"
    })
    
    return jsonify({
        'session_id': session_id,
        'message': intro,
        'question': first_question
    })

@app.route('/api/transcribe', methods=['POST'])
def transcribe_audio():
    """Transcribe audio to text using Groq Whisper"""
    if 'audio' not in request.files:
        return jsonify({'error': 'No audio file provided'}), 400
    
    audio_file = request.files['audio']
    
    # Save temp file
    temp_path = os.path.join(Config.TEMP_FOLDER, f"{uuid.uuid4()}.webm")
    audio_file.save(temp_path)
    
    try:
        transcription = groq_service.transcribe_audio(temp_path)
        return jsonify({'text': transcription})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)

# ============== VOICE API ENDPOINTS (Form Mode Voice Features) ==============

# Voice call endpoints removed - now using section-specific voice in form mode

@app.route('/api/voice/set-voice', methods=['POST'])
def set_voice():
    """Set the AI voice for a session"""
    data = request.json
    session_id = data.get('session_id')
    voice = data.get('voice', Config.DEFAULT_VOICE)
    
    if session_id not in voice_sessions:
        return jsonify({'error': 'Invalid session'}), 400
    
    voice_sessions[session_id]['voice'] = voice
    return jsonify({'success': True, 'voice': voice})

@app.route('/api/voice/transcribe', methods=['POST'])
def voice_transcribe():
    """Transcribe user's voice input"""
    if 'audio' not in request.files:
        return jsonify({'error': 'No audio file provided'}), 400
    
    session_id = request.form.get('session_id')
    if session_id not in voice_sessions:
        return jsonify({'error': 'Invalid session'}), 400
    
    audio_file = request.files['audio']
    temp_path = os.path.join(Config.TEMP_FOLDER, f"voice_{uuid.uuid4()}.webm")
    audio_file.save(temp_path)
    
    try:
        # Update call state
        voice_sessions[session_id]['call_state'] = 'processing'
        
        # Transcribe
        text, metadata = voice_service.transcribe(temp_path)
        
        return jsonify({
            'text': text,
            'metadata': metadata
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        voice_sessions[session_id]['call_state'] = 'idle'
        if os.path.exists(temp_path):
            os.remove(temp_path)

# Voice process endpoint removed - using section-specific extraction instead

@app.route('/api/voice/speak', methods=['POST'])
def voice_speak():
    """Convert AI response to speech"""
    data = request.json
    text = data.get('text', '')
    session_id = data.get('session_id')
    
    if not text:
        return jsonify({'error': 'No text provided'}), 400
    
    # Get voice from session if available
    voice = Config.DEFAULT_VOICE
    if session_id and session_id in voice_sessions:
        voice = voice_sessions[session_id].get('voice', Config.DEFAULT_VOICE)
        voice_sessions[session_id]['call_state'] = 'speaking'
    
    print(f"[TTS] Generating speech for: {text[:100]}... (voice: {voice})")
    
    audio_path = None
    try:
        # Debug: Check what's available in Groq client
        print(f"[TTS DEBUG] Groq client.audio attributes: {dir(groq_service.client.audio)}")
        
        # Try different API approaches
        try:
            # Try approach 1: client.audio.speech.create()
            if hasattr(groq_service.client.audio, 'speech'):
                print("[TTS] Trying client.audio.speech.create()")
                response = groq_service.client.audio.speech.create(
                    model=Config.TTS_MODEL,
                    voice=voice,
                    input=text,
                    response_format="wav"
                )
            # Try approach 2: client.audio.create()
            elif hasattr(groq_service.client.audio, 'create'):
                print("[TTS] Trying client.audio.create()")
                response = groq_service.client.audio.create(
                    model=Config.TTS_MODEL,
                    voice=voice,
                    input=text,
                    response_format="wav"
                )
            else:
                raise Exception(f"Groq SDK doesn't support TTS. Available audio methods: {[m for m in dir(groq_service.client.audio) if not m.startswith('_')]}")
            
            # Save response
            audio_path = os.path.join(Config.TEMP_FOLDER, f"tts_{uuid.uuid4()}.wav")
            
            if hasattr(response, 'write_to_file'):
                response.write_to_file(audio_path)
            elif hasattr(response, 'content'):
                with open(audio_path, 'wb') as f:
                    f.write(response.content)
            elif hasattr(response, 'read'):
                with open(audio_path, 'wb') as f:
                    f.write(response.read())
            else:
                raise Exception(f"Unknown response type: {type(response)}, attributes: {dir(response)}")
            
        except Exception as api_err:
            print(f"[TTS] Groq TTS API error: {api_err}")
            # Fallback: Return error message as JSON suggesting upgrade
            raise Exception(f"Groq SDK TTS not available. Please upgrade: pip install --upgrade groq. Error: {api_err}")
        
        # Verify file exists and has content
        if not os.path.exists(audio_path):
            raise Exception(f"Audio file not found: {audio_path}")
        
        file_size = os.path.getsize(audio_path)
        if file_size == 0:
            raise Exception(f"Audio file is empty: {audio_path}")
        
        print(f"[TTS] Audio file verified: {file_size} bytes")
        
        # Send file
        return send_file(
            audio_path, 
            mimetype='audio/wav',
            as_attachment=False,
            download_name='speech.wav'
        )
    except Exception as e:
        import traceback
        print(f"[TTS ERROR] {str(e)}")
        traceback.print_exc()
        
        # Cleanup failed audio file if it exists
        if audio_path and os.path.exists(audio_path):
            try:
                os.remove(audio_path)
            except:
                pass
        
        return jsonify({'error': f'TTS failed: {str(e)}'}), 500
    finally:
        if session_id and session_id in voice_sessions:
            voice_sessions[session_id]['call_state'] = 'idle'

@app.route('/api/voice/get-state', methods=['GET'])
def get_voice_state():
    """Get current state of a voice session"""
    session_id = request.args.get('session_id')
    
    if session_id not in voice_sessions:
        return jsonify({'error': 'Invalid session'}), 400
    
    session_data = voice_sessions[session_id]
    
    return jsonify({
        'session_id': session_id,
        'cv_data': session_data['cv_data'],
        'call_state': session_data['call_state'],
        'question_index': session_data['question_index'],
        'status': session_data['status']
    })

@app.route('/api/voice/update-cv', methods=['POST'])
def update_voice_cv():
    """Update CV data from form edits during voice session"""
    data = request.json
    session_id = data.get('session_id')
    cv_data = data.get('cv_data', {})
    
    if session_id not in voice_sessions:
        return jsonify({'error': 'Invalid session'}), 400
    
    voice_sessions[session_id]['cv_data'] = cv_data
    return jsonify({'success': True, 'cv_data': cv_data})

# Voice call end endpoint removed

@app.route('/api/voice/generate-cv', methods=['POST'])
def generate_voice_cv():
    """Generate CV from voice session data"""
    data = request.json
    session_id = data.get('session_id')
    cv_data = data.get('cv_data')  # Allow override from form
    one_page = data.get('one_page', False)
    design_options = data.get('design_options', {})
    
    # Use session data if no override provided
    if not cv_data and session_id in voice_sessions:
        cv_data = voice_sessions[session_id]['cv_data']
    
    if not cv_data:
        return jsonify({'error': 'No CV data available'}), 400
    
    try:
        # Humanize content
        humanized_data = humanizer.humanize_cv_content(cv_data)
        
        # Generate YAML
        yaml_content = yaml_generator.generate(humanized_data, one_page=one_page, design_options=design_options)
        
        # Generate CVs in all templates
        output_dir = os.path.join(Config.OUTPUT_FOLDER, str(uuid.uuid4()))
        os.makedirs(output_dir, exist_ok=True)
        
        generated_files = cv_renderer.generate_all_templates(yaml_content, output_dir)
        
        # Create ZIP file
        import tempfile
        temp_zip_dir = tempfile.mkdtemp()
        zip_path = os.path.join(temp_zip_dir, f"voice_cv_{uuid.uuid4()}.zip")
        
        with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for file_path in generated_files:
                if os.path.exists(file_path):
                    zipf.write(file_path, os.path.basename(file_path))
        
        return send_file(zip_path, as_attachment=True, download_name='my_voice_cv.zip')
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500

@app.route('/api/voice/transcribe-bulk', methods=['POST'])
def transcribe_bulk_audio():
    """Transcribe a complete voice message (1-2 minutes)"""
    try:
        if 'audio' not in request.files:
            return jsonify({'error': 'No audio file provided'}), 400
        
        audio_file = request.files['audio']
        
        # Save temporarily
        temp_path = os.path.join(Config.UPLOAD_FOLDER, f"voice_msg_{uuid.uuid4()}.webm")
        audio_file.save(temp_path)
        
        # Transcribe using voice service - returns (text, metadata) tuple
        transcript, metadata = voice_service.transcribe(temp_path)
        
        # Clean up
        if os.path.exists(temp_path):
            os.remove(temp_path)
        
        return jsonify({
            'text': transcript,
            'success': True,
            'metadata': metadata
        })
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500

@app.route('/api/voice/extract-cv-data', methods=['POST'])
def extract_cv_data_from_transcript():
    """Extract structured CV data from voice message transcript"""
    try:
        data = request.json
        transcript = data.get('transcript', '')
        
        if not transcript:
            return jsonify({'error': 'No transcript provided'}), 400
        
        # Use CV agent to extract structured data
        extraction_prompt = f"""Extract all CV/resume information from the following transcript into a structured format.
Include all details mentioned for: personal info (name, email, phone, location, linkedin, github, website), 
summary/headline, education (degree, institution, graduation year, GPA), work experiences (position, company, dates, achievements),
projects (name, description, technologies, URL), and skills (technical, soft, languages).

If multiple experiences, projects, or education entries are mentioned, include all of them as separate entries.

Transcript:
{transcript}

Return the data as a JSON object with this structure:
{{
    "personal_info": {{"name": "...", "email": "...", "phone": "...", "location": "...", "linkedin": "...", "github": "...", "website": "...", "title": "..."}},
    "summary": "...",
    "education": [{{"degree": "...", "institution": "...", "graduation_year": "...", "gpa": "...", "details": "..."}}],
    "experiences": [{{"position": "...", "company": "...", "start_date": "...", "end_date": "...", "highlights": ["...", "..."]}}],
    "projects": [{{"name": "...", "description": "...", "url": "..."}}],
    "skills": {{"technical": ["..."], "soft": ["..."], "languages": ["..."]}}
}}

Return ONLY valid JSON, no markdown formatting."""
        
        # Call LLM to extract data using existing groq_service instance
        extracted_json = groq_service.chat_completion(
            messages=[{"role": "user", "content": extraction_prompt}],
            temperature=0.1,  # Low temperature for consistent extraction
            max_tokens=4000
        )
        
        # Clean up markdown if present
        extracted_json = extracted_json.strip()
        if extracted_json.startswith('```'):
            extracted_json = extracted_json.split('```')[1]
            if extracted_json.startswith('json'):
                extracted_json = extracted_json[4:]
        extracted_json = extracted_json.strip()
        
        # Parse JSON
        import json
        cv_data = json.loads(extracted_json)
        
        return jsonify(cv_data)
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500

@app.route('/api/voice/extract-section-data', methods=['POST'])
def extract_section_data_from_transcript():
    """Extract structured data for a specific section from voice transcript"""
    try:
        data = request.json
        transcript = data.get('transcript', '')
        section = data.get('section', '')
        
        if not transcript or not section:
            return jsonify({'error': 'Missing transcript or section'}), 400
        
        # Section-specific extraction prompts
        prompts = {
            'personal': f"""Extract personal information from this transcript:
{transcript}

Return JSON: {{"personal_info": {{"name": "...", "title": "...", "email": "...", "phone": "...", "location": "...", "linkedin": "...", "github": "...", "website": "..."}}}}""",
            
            'summary': f"""Extract a professional summary from this transcript:
{transcript}

Return JSON: {{"summary": "..."}}""",
            
            'education': f"""Extract all education information from this transcript. Include ALL mentioned education entries.
For dates, use YYYY-MM format (e.g., "2020-09" for September 2020).

Transcript: {transcript}

Return JSON: {{"education": [{{"institution": "...", "degree": "...", "area": "...", "location": "...", "start_date": "YYYY-MM", "end_date": "YYYY-MM", "gpa": "...", "highlights": ["...", "..."]}}]}}""",
            
            'experience': f"""Extract all work experience from this transcript. Include ALL mentioned jobs/positions.
For dates, use YYYY-MM format (e.g., "2020-09" for September 2020). If currently working, use "Present" for end_date.

Transcript: {transcript}

Return JSON: {{"experiences": [{{"company": "...", "position": "...", "location": "...", "start_date": "YYYY-MM", "end_date": "YYYY-MM or Present", "highlights": ["...", "..."]}}]}}""",
            
            'projects': f"""Extract all projects from this transcript. Include ALL mentioned projects.
For dates, use YYYY-MM format (e.g., "2020-09" for September 2020).

Transcript: {transcript}

Return JSON: {{"projects": [{{"name": "...", "url": "...", "start_date": "YYYY-MM", "end_date": "YYYY-MM", "description": "...", "highlights": ["...", "..."]}}]}}""",
            
            'skills': f"""Extract skills from this transcript. Categorize into technical, soft, and languages.
Return as comma-separated strings or arrays.

Transcript: {transcript}

Return JSON: {{"skills": {{"technical": ["..."], "soft": ["..."], "languages": ["..."]}}}}"""
        }
        
        prompt = prompts.get(section, f"Extract {section} information from: {transcript}")
        prompt += "\n\nReturn ONLY valid JSON, no markdown formatting."
        
        # Call LLM
        extracted_json = groq_service.chat_completion(
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            max_tokens=2000
        )
        
        # Clean up markdown
        extracted_json = extracted_json.strip()
        if extracted_json.startswith('```'):
            extracted_json = extracted_json.split('```')[1]
            if extracted_json.startswith('json'):
                extracted_json = extracted_json[4:]
        extracted_json = extracted_json.strip()
        
        # Parse JSON
        import json
        section_data = json.loads(extracted_json)
        
        return jsonify(section_data)
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500

# ============== ORIGINAL API ENDPOINTS ==============

@app.route('/api/speak', methods=['POST'])
def text_to_speech():
    """Convert text to speech using Groq Orpheus"""
    data = request.json
    text = data.get('text', '')
    voice = data.get('voice', Config.DEFAULT_VOICE)
    
    if not text:
        return jsonify({'error': 'No text provided'}), 400
    
    try:
        audio_path = groq_service.text_to_speech(text, voice)
        return send_file(audio_path, mimetype='audio/wav')
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/chat', methods=['POST'])
def chat():
    """Process user response and get next question"""
    data = request.json
    session_id = data.get('session_id')
    user_message = data.get('message', '')
    
    if session_id not in sessions:
        return jsonify({'error': 'Invalid session'}), 400
    
    session_data = sessions[session_id]
    
    # Add user message to history
    session_data['conversation_history'].append({
        'role': 'user',
        'content': user_message
    })
    
    # Process with CV agent
    response = cv_agent.process_response(
        user_message,
        session_data['conversation_history'],
        session_data['cv_data']
    )
    
    # Update session data
    session_data['cv_data'] = response['cv_data']
    session_data['current_question'] = response['question_number']
    
    # Add assistant response to history
    session_data['conversation_history'].append({
        'role': 'assistant',
        'content': response['message']
    })
    
    return jsonify({
        'message': response['message'],
        'is_complete': response['is_complete'],
        'cv_data': response['cv_data'],
        'question_number': response['question_number']
    })

@app.route('/api/generate-yaml', methods=['POST'])
def generate_yaml():
    """Generate YAML from CV data"""
    data = request.json
    cv_data = data.get('cv_data', {})
    
    try:
        yaml_content = yaml_generator.generate(cv_data)
        return jsonify({'yaml': yaml_content})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/preview-yaml', methods=['POST'])
def preview_yaml():
    """Generate live preview of CV from YAML"""
    data = request.json
    yaml_content = data.get('yaml', '')
    template = data.get('template', 'classic')
    
    try:
        preview_data = cv_renderer.generate_preview(yaml_content, template)
        return jsonify(preview_data)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/generate-cv', methods=['POST'])
def generate_cv():
    """Generate CV with selected template and return PDF"""
    data = request.json
    cv_data = data.get('cv_data', {})
    template = data.get('template', 'classic')  # Get selected template
    one_page = data.get('one_page', False)
    design_options = data.get('design_options', {})
    
    # Template name mapping
    TEMPLATE_DISPLAY_NAMES = {
        'classic': 'Professional Classic',
        'sb2nov': 'Modern Minimal',
        'moderncv': 'Executive Modern',
        'engineeringresumes': 'Tech Professional'
    }
    
    try:
        print("\n" + "="*60)
        print("CV GENERATION REQUEST")
        print("="*60)
        print(f"Received cv_data keys: {list(cv_data.keys()) if cv_data else 'None'}")
        print(f"Selected template: {template} ({TEMPLATE_DISPLAY_NAMES.get(template, template)})")
        
        # Validate required data
        if not cv_data:
            print("ERROR: No cv_data provided")
            return jsonify({'error': 'No CV data provided'}), 400
        
        # Validate personal_info exists
        if 'personal_info' not in cv_data:
            print("ERROR: Missing personal_info in cv_data")
            return jsonify({'error': 'Missing personal information'}), 400
        
        # Validate template
        valid_templates = ['classic', 'sb2nov', 'moderncv', 'engineeringresumes']
        if template not in valid_templates:
            print(f"ERROR: Invalid template '{template}'")
            return jsonify({'error': f'Invalid template. Choose from: {", ".join(valid_templates)}'}), 400
            
        print(f"Personal info: {cv_data.get('personal_info', {}).get('name', 'No name')}")
        
        # SANITIZE DATA - Auto-fix common validation issues (phone, email, dates, etc.)
        print("Step 0: Sanitizing data (auto-fixing validation issues)...")
        sanitized_data, fixes_applied, warnings = sanitize_cv_data(cv_data)
        if fixes_applied:
            print(f"  Applied {len(fixes_applied)} auto-fixes:")
            for fix in fixes_applied:
                print(f"    ✓ {fix}")
        if warnings:
            print(f"  Warnings ({len(warnings)}):")
            for warn in warnings:
                print(f"    ⚠ {warn}")
        cv_data = sanitized_data
        
        # Humanize content to avoid AI detection
        print("Step 1: Humanizing content...")
        humanized_data = humanizer.humanize_cv_content(cv_data)
        
        # Generate YAML with design options
        print("Step 2: Generating YAML...")
        yaml_content = yaml_generator.generate(humanized_data, one_page=one_page, design_options=design_options)
        print(f"YAML generated: {len(yaml_content)} characters")
        
        # Debug: Print the actual YAML to see what's being generated
        print("\n--- GENERATED YAML (first 1000 chars) ---")
        print(yaml_content[:1000])
        print("--- END YAML PREVIEW ---\n")
        
        # Save YAML for debugging
        debug_yaml_path = os.path.join(Config.OUTPUT_FOLDER, 'debug_last_generated.yaml')
        with open(debug_yaml_path, 'w', encoding='utf-8') as f:
            f.write(yaml_content)
        print(f"Debug: Full YAML saved to {debug_yaml_path}")
        
        # Generate PDF for selected template only
        print(f"Step 3: Generating PDF for {template} template...")
        output_dir = os.path.join(Config.OUTPUT_FOLDER, str(uuid.uuid4()))
        os.makedirs(output_dir, exist_ok=True)
        print(f"Output directory: {output_dir}")
        
        # Extract name for filename
        name = cv_data.get('personal_info', {}).get('name', 'Resume')
        safe_name = "".join(c for c in name if c.isalnum() or c in ' _-').strip()
        safe_name = safe_name.replace(' ', '_') or 'CV'
        
        output_path = os.path.join(output_dir, f'{safe_name}_{template}.pdf')
        result = cv_renderer.generate_pdf_with_thumbnail(yaml_content, output_path, template)
        
        if not result or not result.get('pdf_path'):
            print(f"ERROR: Failed to generate {template} template!")
            return jsonify({'error': f'Failed to generate {TEMPLATE_DISPLAY_NAMES.get(template, template)} template. Check server logs for details.'}), 500
        
        pdf_path = result['pdf_path']
        thumbnail_path = result.get('thumbnail_path')
        
        print(f"✓ Successfully generated {template} template: {pdf_path}")
        if thumbnail_path:
            print(f"✓ Thumbnail saved: {thumbnail_path}")
        
        # Get file size
        file_size = os.path.getsize(pdf_path) if os.path.exists(pdf_path) else 0
        
        print("="*60 + "\n")
        
        # Return PDF directly
        return send_file(
            pdf_path, 
            as_attachment=True, 
            download_name=f'{safe_name}_{TEMPLATE_DISPLAY_NAMES.get(template, template).replace(" ", "_")}.pdf',
            mimetype='application/pdf'
        )
    except Exception as e:
        import traceback
        print("\n" + "="*60)
        print("ERROR IN CV GENERATION")
        print("="*60)
        print(f"Exception: {str(e)}")
        traceback.print_exc()
        print("="*60 + "\n")
        return jsonify({'error': str(e)}), 500


@app.route('/api/generate-cv-with-metadata', methods=['POST'])
def generate_cv_with_metadata():
    """Generate CV with selected template and return PDF with metadata for storage"""
    data = request.json
    cv_data = data.get('cv_data', {})
    template = data.get('template', 'classic')
    one_page = data.get('one_page', False)
    design_options = data.get('design_options', {})
    
    # Template name mapping
    TEMPLATE_DISPLAY_NAMES = {
        'classic': 'Professional Classic',
        'sb2nov': 'Modern Minimal',
        'moderncv': 'Executive Modern',
        'engineeringresumes': 'Tech Professional'
    }
    
    try:
        print("\n" + "="*60)
        print("CV GENERATION WITH METADATA REQUEST")
        print("="*60)
        print(f"Selected template: {template}")
        
        # Validate
        if not cv_data:
            return jsonify({'error': 'No CV data provided'}), 400
        if 'personal_info' not in cv_data:
            return jsonify({'error': 'Missing personal information'}), 400
        
        valid_templates = ['classic', 'sb2nov', 'moderncv', 'engineeringresumes']
        if template not in valid_templates:
            return jsonify({'error': f'Invalid template'}), 400
        
        # SANITIZE DATA - Auto-fix common validation issues
        print("Sanitizing data (auto-fixing validation issues)...")
        sanitized_data, fixes_applied, warnings = sanitize_cv_data(cv_data)
        if fixes_applied:
            print(f"  Applied {len(fixes_applied)} auto-fixes:")
            for fix in fixes_applied:
                print(f"    ✓ {fix}")
        cv_data = sanitized_data
        
        # Humanize and generate YAML
        humanized_data = humanizer.humanize_cv_content(cv_data)
        yaml_content = yaml_generator.generate(humanized_data, one_page=one_page, design_options=design_options)
        
        # Generate PDF
        output_dir = os.path.join(Config.OUTPUT_FOLDER, str(uuid.uuid4()))
        os.makedirs(output_dir, exist_ok=True)
        
        name = cv_data.get('personal_info', {}).get('name', 'Resume')
        safe_name = "".join(c for c in name if c.isalnum() or c in ' _-').strip()
        safe_name = safe_name.replace(' ', '_') or 'CV'
        
        output_path = os.path.join(output_dir, f'{safe_name}_{template}.pdf')
        result = cv_renderer.generate_pdf_with_thumbnail(yaml_content, output_path, template)
        
        if not result or not result.get('pdf_path'):
            return jsonify({'error': f'Failed to generate template'}), 500
        
        pdf_path = result['pdf_path']
        thumbnail_path = result.get('thumbnail_path')
        
        # Read PDF and encode as base64
        import base64
        with open(pdf_path, 'rb') as f:
            pdf_base64 = base64.b64encode(f.read()).decode('utf-8')
        
        file_size = os.path.getsize(pdf_path)
        
        # Read PNG thumbnail if available
        thumbnail_base64 = None
        if thumbnail_path and os.path.exists(thumbnail_path):
            with open(thumbnail_path, 'rb') as f:
                thumbnail_base64 = base64.b64encode(f.read()).decode('utf-8')
            print(f"✓ Thumbnail encoded: {os.path.getsize(thumbnail_path)} bytes")
        
        return jsonify({
            'success': True,
            'pdf_base64': pdf_base64,
            'thumbnail_base64': thumbnail_base64,
            'filename': f'{safe_name}_{template}.pdf',
            'file_size': file_size,
            'template': template,
            'template_display_name': TEMPLATE_DISPLAY_NAMES.get(template, template)
        })
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500

@app.route('/api/form-submit', methods=['POST'])
def form_submit():
    """Handle form-based CV submission"""
    data = request.json
    
    try:
        # SANITIZE DATA - Auto-fix common validation issues
        sanitized_data, fixes_applied, warnings = sanitize_cv_data(data)
        if fixes_applied:
            print(f"Form submit: Applied {len(fixes_applied)} auto-fixes")
        
        # Humanize content
        humanized_data = humanizer.humanize_cv_content(sanitized_data)
        
        # Generate YAML
        yaml_content = yaml_generator.generate(humanized_data)
        
        return jsonify({
            'yaml': yaml_content,
            'cv_data': humanized_data,
            'fixes_applied': fixes_applied  # Let frontend know what was fixed
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/enhance-summary', methods=['POST'])
def enhance_summary():
    """Rewrite professional summary using AI to fix wording and grammar"""
    data = request.json
    summary = data.get('summary', '')
    name = data.get('name', 'Professional')
    title = data.get('title', 'your role')
    
    if not summary:
        return jsonify({'error': 'No summary provided'}), 400
    
    try:
        # Create rewrite prompt
        prompt = f"""Rewrite this professional summary with correct wording and grammar. Keep the same meaning and content.

Original Summary:
"{summary}"

Context:
- Role: {title}

Your Task:
1. Fix any grammar or spelling mistakes
2. Improve word choice and sentence structure
3. Make it flow naturally and sound professional
4. Keep the SAME content and meaning - don't add new information
5. Don't add numbers or metrics unless they were in the original
6. Remove AI clichés like "passionate", "dedicated", "results-driven", "team player"
7. Keep it the same length (2-4 sentences)
8. Sound natural and human-written

Return ONLY the rewritten summary, nothing else."""

        system_prompt = """You are an expert editor who rewrites professional summaries to fix grammar, wording, and make them sound natural.

Rules:
- Fix grammar and spelling
- Improve sentence structure
- Keep the same meaning and content
- Don't add new information
- Remove AI clichés
- Sound natural and professional"""

        enhanced = groq_service.chat_completion(
            [{"role": "user", "content": prompt}],
            system_prompt=system_prompt,
            temperature=0.5,
            max_tokens=300
        )
        
        # Clean up the response
        enhanced = enhanced.strip().strip('"').strip("'")
        
        return jsonify({'enhanced_summary': enhanced})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/humanize', methods=['POST'])
def humanize_text():
    """Humanize text to avoid AI detection"""
    data = request.json
    text = data.get('text', '')
    
    try:
        humanized = humanizer.humanize_text(text)
        return jsonify({'text': humanized})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ============== PREMIUM+ API ENDPOINTS ==============

@app.route('/api/premium/scrape-job', methods=['POST'])
def scrape_job_url():
    """Scrape job description from URL using Exa AI"""
    data = request.json
    url = data.get('url', '')
    
    if not url:
        return jsonify({'error': 'No URL provided'}), 400
    
    try:
        print(f"\n[Premium+] Scraping job URL: {url}")
        result = job_scraper.scrape_job_url(url)
        
        if not result['success']:
            return jsonify({'error': result.get('error', 'Failed to scrape URL')}), 400
        
        # Extract keywords from the job description
        if result.get('description'):
            keywords = job_keywords_extractor.extract_keywords(result['description'])
            result['keywords'] = keywords
        
        print(f"[Premium+] Successfully scraped: {result.get('title', 'Unknown')}")
        return jsonify(result)
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500

@app.route('/api/premium/extract-keywords', methods=['POST'])
def extract_job_keywords():
    """Extract keywords and requirements from job description text"""
    data = request.json
    job_description = data.get('job_description', '')
    
    if not job_description:
        return jsonify({'error': 'No job description provided'}), 400
    
    try:
        print(f"\n[Premium+] Extracting keywords from job description")
        keywords = job_keywords_extractor.extract_keywords(job_description)
        return jsonify({'success': True, 'keywords': keywords})
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/premium/parse-resume', methods=['POST'])
def parse_resume_file():
    """Parse uploaded resume file (PDF/DOCX)"""
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400
    
    file = request.files['file']
    
    if not file.filename:
        return jsonify({'error': 'No file selected'}), 400
    
    # Check file extension
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in ['.pdf', '.docx', '.doc']:
        return jsonify({'error': 'Unsupported file format. Please use PDF or DOCX.'}), 400
    
    try:
        # Save file temporarily
        temp_path = os.path.join(Config.UPLOAD_FOLDER, f"resume_{uuid.uuid4()}{ext}")
        file.save(temp_path)
        
        print(f"\n[Premium+] Parsing resume file: {file.filename}")
        
        # Parse and extract data
        result = resume_parser.parse_and_extract(temp_path)
        
        # Clean up temp file
        if os.path.exists(temp_path):
            os.remove(temp_path)
        
        if not result['success']:
            return jsonify({'error': result.get('error', 'Failed to parse resume')}), 400
        
        return jsonify({
            'success': True,
            'data': result['data'],
            'raw_text': result.get('raw_text', '')[:500] + '...' if result.get('raw_text') else ''
        })
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500

@app.route('/api/premium/optimize-cv', methods=['POST'])
def optimize_cv():
    """Optimize CV based on job description"""
    data = request.json
    resume_data = data.get('resume_data', {})
    job_description = data.get('job_description', '')
    job_keywords = data.get('job_keywords', {})
    template = data.get('template', 'classic')
    output_language = data.get('language', 'english')
    one_page = data.get('one_page', False)
    design_options = data.get('design_options', {})
    
    if not resume_data:
        return jsonify({'error': 'No resume data provided'}), 400
    
    if not job_description:
        return jsonify({'error': 'No job description provided'}), 400
    
    # If keywords not provided, extract them
    if not job_keywords:
        job_keywords = job_keywords_extractor.extract_keywords(job_description)
    
    try:
        print(f"\n[Premium+] Optimizing CV for job")
        print(f"Template: {template}")
        
        # SANITIZE INPUT DATA FIRST - Auto-fix common validation issues
        print("[Premium+] Step 0: Sanitizing input data...")
        sanitized_resume, fixes_applied, warnings = sanitize_cv_data(resume_data)
        if fixes_applied:
            print(f"  Applied {len(fixes_applied)} auto-fixes to input:")
            for fix in fixes_applied:
                print(f"    ✓ {fix}")
        if warnings:
            for warn in warnings:
                print(f"    ⚠ {warn}")
        resume_data = sanitized_resume
        
        # Optimize the resume
        optimize_result = cv_optimizer.optimize_resume(
            resume_data,
            job_description,
            job_keywords,
            output_language
        )
        
        if not optimize_result['success']:
            return jsonify({'error': optimize_result.get('error', 'Failed to optimize resume')}), 400
        
        optimized_data = optimize_result['data']
        
        # SANITIZE OPTIMIZED DATA - Fix any issues introduced during optimization
        print("[Premium+] Sanitizing optimized data...")
        sanitized_optimized, fixes_applied2, warnings2 = sanitize_cv_data(optimized_data)
        if fixes_applied2:
            print(f"  Applied {len(fixes_applied2)} auto-fixes to optimized data:")
            for fix in fixes_applied2:
                print(f"    ✓ {fix}")
        optimized_data = sanitized_optimized
        
        # Calculate match score
        match_score = cv_optimizer.calculate_match_score(optimized_data, job_keywords)
        
        # Get improvements list
        improvements = cv_optimizer.get_improvement_suggestions(
            resume_data, optimized_data, job_keywords
        )
        
        # Generate PDF
        print("[Premium+] Generating optimized PDF...")
        
        # Humanize content
        humanized_data = humanizer.humanize_cv_content(optimized_data)
        
        # Generate YAML
        yaml_content = yaml_generator.generate(humanized_data, one_page=one_page, design_options=design_options)
        
        # Generate PDF
        output_dir = os.path.join(Config.OUTPUT_FOLDER, f"optimized_{uuid.uuid4()}")
        os.makedirs(output_dir, exist_ok=True)
        
        name = optimized_data.get('personal_info', {}).get('name', 'Resume')
        safe_name = "".join(c for c in name if c.isalnum() or c in ' _-').strip()
        safe_name = safe_name.replace(' ', '_') or 'CV'
        
        output_path = os.path.join(output_dir, f'{safe_name}_optimized_{template}.pdf')
        result = cv_renderer.generate_pdf_with_thumbnail(yaml_content, output_path, template)
        
        if not result or not result.get('pdf_path'):
            return jsonify({'error': 'Failed to generate PDF'}), 500
        
        # Read PDF as base64
        import base64
        pdf_path = result['pdf_path']
        thumbnail_path = result.get('thumbnail_path')
        
        with open(pdf_path, 'rb') as f:
            pdf_base64 = base64.b64encode(f.read()).decode('utf-8')
        
        thumbnail_base64 = None
        if thumbnail_path and os.path.exists(thumbnail_path):
            with open(thumbnail_path, 'rb') as f:
                thumbnail_base64 = base64.b64encode(f.read()).decode('utf-8')
        
        file_size = os.path.getsize(pdf_path)
        
        print(f"[Premium+] CV optimized successfully. Match score: {match_score}%")
        
        return jsonify({
            'success': True,
            'optimized_data': optimized_data,
            'match_score': match_score,
            'improvements': improvements,
            'job_keywords': job_keywords,
            'pdf_base64': pdf_base64,
            'thumbnail_base64': thumbnail_base64,
            'filename': f'{safe_name}_optimized_{template}.pdf',
            'file_size': file_size,
            'template': template,
            'yaml_content': yaml_content
        })
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500

@app.route('/api/premium/generate-cover-letter', methods=['POST'])
def generate_cover_letter():
    """Generate a cover letter based on resume and job description"""
    data = request.json
    resume_data = data.get('resume_data', {})
    job_description = data.get('job_description', '')
    output_language = data.get('language', 'english')
    generate_pdf = data.get('generate_pdf', True)
    
    if not resume_data:
        return jsonify({'error': 'No resume data provided'}), 400
    
    if not job_description:
        return jsonify({'error': 'No job description provided'}), 400
    
    try:
        print(f"\n[Premium+] Generating cover letter")
        
        # Generate cover letter
        result = cover_letter_service.generate_cover_letter(
            resume_data,
            job_description,
            output_language
        )
        
        if not result['success']:
            return jsonify({'error': result.get('error', 'Failed to generate cover letter')}), 400
        
        response_data = {
            'success': True,
            'content': result['content'],
            'word_count': result['word_count'],
            'language': result['language']
        }
        
        # Generate PDF if requested
        if generate_pdf:
            print("[Premium+] Generating cover letter PDF...")
            
            output_dir = os.path.join(Config.OUTPUT_FOLDER, f"cover_letter_{uuid.uuid4()}")
            os.makedirs(output_dir, exist_ok=True)
            
            name = resume_data.get('personal_info', {}).get('name', 'Cover_Letter')
            safe_name = "".join(c for c in name if c.isalnum() or c in ' _-').strip()
            safe_name = safe_name.replace(' ', '_') or 'Cover_Letter'
            
            output_path = os.path.join(output_dir, f'{safe_name}_Cover_Letter.pdf')
            
            pdf_result = cover_letter_service.generate_cover_letter_pdf(
                result['content'],
                name,
                output_path
            )
            
            if pdf_result['success']:
                import base64
                with open(pdf_result['pdf_path'], 'rb') as f:
                    response_data['pdf_base64'] = base64.b64encode(f.read()).decode('utf-8')
                response_data['filename'] = f'{safe_name}_Cover_Letter.pdf'
                response_data['file_size'] = pdf_result['file_size']
        
        print("[Premium+] Cover letter generated successfully")
        return jsonify(response_data)
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500

@app.route('/api/premium/generate-outreach', methods=['POST'])
def generate_outreach_message():
    """Generate LinkedIn or email outreach message"""
    data = request.json
    resume_data = data.get('resume_data', {})
    job_description = data.get('job_description', '')
    message_type = data.get('message_type', 'linkedin')  # 'linkedin' or 'cold_email'
    recipient_name = data.get('recipient_name')
    company_name = data.get('company_name')
    output_language = data.get('language', 'english')
    
    if not resume_data:
        return jsonify({'error': 'No resume data provided'}), 400
    
    if not job_description:
        return jsonify({'error': 'No job description provided'}), 400
    
    try:
        print(f"\n[Premium+] Generating {message_type} outreach message")
        
        if message_type == 'linkedin':
            result = outreach_message_service.generate_linkedin_message(
                resume_data,
                job_description,
                recipient_name,
                output_language
            )
        else:
            result = outreach_message_service.generate_cold_email(
                resume_data,
                job_description,
                recipient_name,
                company_name,
                output_language
            )
        
        if not result['success']:
            return jsonify({'error': result.get('error', 'Failed to generate message')}), 400
        
        print("[Premium+] Outreach message generated successfully")
        return jsonify({
            'success': True,
            **result
        })
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500

# ============== WEBSOCKET EVENTS ==============

@socketio.on('connect')
def handle_connect():
    """Handle client connection"""
    emit('connected', {'status': 'connected'})

@socketio.on('start_voice_session')
def handle_start_voice_session():
    """Start a voice-based CV session"""
    session_id = str(uuid.uuid4())
    sessions[session_id] = {
        'id': session_id,
        'created_at': datetime.now().isoformat(),
        'cv_data': {},
        'conversation_history': [],
        'current_question': 0,
        'status': 'active'
    }
    
    intro, first_question = cv_agent.start_conversation()
    sessions[session_id]['conversation_history'].append({
        'role': 'assistant',
        'content': f"{intro}\n\n{first_question}"
    })
    
    emit('session_started', {
        'session_id': session_id,
        'message': intro,
        'question': first_question
    })

@socketio.on('voice_input')
def handle_voice_input(data):
    """Handle real-time voice input"""
    session_id = data.get('session_id')
    audio_data = data.get('audio')  # Base64 encoded audio
    
    if session_id not in sessions:
        emit('error', {'message': 'Invalid session'})
        return
    
    # Process voice input (in a real implementation, you'd decode and transcribe)
    emit('processing', {'status': 'transcribing'})

@socketio.on('update_yaml')
def handle_update_yaml(data):
    """Handle real-time YAML updates for preview"""
    yaml_content = data.get('yaml', '')
    template = data.get('template', 'classic')
    
    try:
        preview_data = cv_renderer.generate_preview(yaml_content, template)
        emit('preview_updated', preview_data)
    except Exception as e:
        emit('preview_error', {'error': str(e)})

if __name__ == '__main__':
    print("🚀 Voice to Resume - Starting server...")
    print("📍 Open http://localhost:5000 in your browser")
    print("👨‍💼 Admin Panel: http://localhost:5000/admin/")
    print("🔑 Default admin credentials: HamzaAkmal2026 / Hamza@2026@ResumeAI")
    socketio.run(app, debug=True, host='0.0.0.0', port=5000)
