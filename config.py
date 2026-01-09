"""
Configuration settings for Voice to Resume application
"""
import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    SECRET_KEY = os.getenv('SECRET_KEY', 'dev-secret-key')
    GROQ_API_KEY = os.getenv('GROQ_API_KEY')
    EXA_API_KEY = os.getenv('EXA_API_KEY', '8de8a467-e109-4c6d-a4af-89a4642fc387')
    
    # Groq Models
    WHISPER_MODEL = "whisper-large-v3-turbo"  # Fast multilingual transcription
    TTS_MODEL = "canopylabs/orpheus-v1-english"  # Expressive English TTS
    LLM_MODEL = "moonshotai/kimi-k2-instruct-0905"  # For conversation AI
    
    # TTS Voices available
    TTS_VOICES = {
        "male": ["troy", "austin", "daniel"],
        "female": ["autumn", "diana", "hannah"]
    }
    DEFAULT_VOICE = "troy"
    
    # RenderCV Templates
    CV_TEMPLATES = [
        "classic",
        "sb2nov",
        "moderncv",
        "engineeringresumes",
        "rendercv"
    ]
    
    # File paths
    UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'uploads')
    OUTPUT_FOLDER = os.path.join(os.path.dirname(__file__), 'outputs')
    TEMP_FOLDER = os.path.join(os.path.dirname(__file__), 'temp')
    
    # Ensure folders exist
    for folder in [UPLOAD_FOLDER, OUTPUT_FOLDER, TEMP_FOLDER]:
        os.makedirs(folder, exist_ok=True)
