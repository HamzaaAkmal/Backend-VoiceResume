"""
Voice Service - Speech-to-Text and Text-to-Speech using Groq API
Handles all voice-related functionality for the Voice-to-CV experience
"""
import os
import sys
import uuid
import wave
import struct
from typing import Optional, Tuple
from groq import Groq
sys.path.append(os.path.dirname(os.path.dirname(__file__)))
from utils.settings_manager import settings_manager


class VoiceService:
    """
    Service for handling voice interactions using Groq's speech APIs.
    - STT: whisper-large-v3-turbo
    - TTS: canopylabs/orpheus-v1-english
    """
    
    def __init__(self, api_key: str = None):
        # Use provided API key or get from settings manager
        if api_key is None:
            api_key = settings_manager.get_groq_api_key()
            
        self.client = Groq(api_key=api_key)
        self.stt_model = "whisper-large-v3-turbo"
        self.tts_model = "canopylabs/orpheus-v1-english"
        
        # Available voices for TTS
        self.voices = {
            "male": ["troy", "austin", "daniel"],
            "female": ["autumn", "diana", "hannah"]
        }
        self.default_voice = "troy"
        
        # Setup temp folder
        self.temp_folder = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'temp')
        os.makedirs(self.temp_folder, exist_ok=True)
    
    def transcribe(self, audio_path: str, language: str = "en") -> Tuple[str, dict]:
        """
        Transcribe audio to text using Whisper Large V3 Turbo
        
        Args:
            audio_path: Path to the audio file (webm, wav, mp3, etc.)
            language: Language code (default: en)
            
        Returns:
            Tuple of (transcribed_text, metadata)
        """
        try:
            with open(audio_path, "rb") as audio_file:
                transcription = self.client.audio.transcriptions.create(
                    file=audio_file,
                    model=self.stt_model,
                    response_format="verbose_json",
                    language=language,
                    temperature=0.0
                )
            
            # Extract metadata for quality assessment
            metadata = {
                "duration": getattr(transcription, 'duration', 0),
                "language": getattr(transcription, 'language', language),
                "segments": []
            }
            
            # Get segment info if available
            if hasattr(transcription, 'segments') and transcription.segments:
                for seg in transcription.segments[:5]:  # First 5 segments
                    metadata["segments"].append({
                        "start": seg.get("start", 0),
                        "end": seg.get("end", 0),
                        "confidence": seg.get("avg_logprob", 0)
                    })
            
            return transcription.text.strip(), metadata
            
        except Exception as e:
            raise Exception(f"Transcription failed: {str(e)}")
    
    def synthesize(self, text: str, voice: str = None, 
                   emotion: str = None) -> str:
        """
        Convert text to speech using Orpheus TTS
        
        Args:
            text: Text to convert (supports vocal directions like [cheerful])
            voice: Voice name (troy, austin, daniel, autumn, diana, hannah)
            emotion: Optional emotion tag to prepend (cheerful, sad, excited, etc.)
            
        Returns:
            Path to the generated audio file
        """
        voice = voice or self.default_voice
        
        # Add emotion tag if specified
        if emotion:
            text = f"[{emotion}] {text}"
        
        # Handle text longer than 200 chars by chunking
        chunks = self._chunk_text(text, max_length=195)
        audio_files = []
        
        try:
            for chunk in chunks:
                # Generate speech using Groq Orpheus TTS (SDK 1.0.0+)
                response = self.client.audio.speech.create(
                    model=self.tts_model,
                    voice=voice,
                    input=chunk,
                    response_format="wav"
                )
                
                # Save audio chunk
                audio_path = os.path.join(self.temp_folder, f"tts_{uuid.uuid4()}.wav")
                
                # Groq SDK 1.0.0 has write_to_file method
                try:
                    if hasattr(response, 'write_to_file'):
                        response.write_to_file(audio_path)
                    elif hasattr(response, 'content'):
                        with open(audio_path, 'wb') as f:
                            f.write(response.content)
                    elif hasattr(response, 'read'):
                        with open(audio_path, 'wb') as f:
                            f.write(response.read())
                    else:
                        raise Exception(f"Unknown response type: {type(response)}")
                except Exception as write_err:
                    raise Exception(f"Failed to save audio: {write_err}. Response type: {type(response)}")
                
                # Verify file was created and has content
                if not os.path.exists(audio_path) or os.path.getsize(audio_path) == 0:
                    raise Exception(f"Audio file not created or empty: {audio_path}")
                
                audio_files.append(audio_path)
            
            # If single chunk, return directly
            if len(audio_files) == 1:
                return audio_files[0]
            
            # Concatenate multiple chunks
            return self._concatenate_audio(audio_files)
            
        except Exception as e:
            # Cleanup on error
            for f in audio_files:
                if os.path.exists(f):
                    os.remove(f)
            raise Exception(f"TTS synthesis failed: {str(e)}")
    
    def synthesize_with_variations(self, text: str, voice: str = None) -> str:
        """
        Synthesize speech with natural variations for a more human-like experience.
        Automatically adds appropriate vocal directions based on content.
        
        Args:
            text: Text to convert
            voice: Voice to use
            
        Returns:
            Path to generated audio file
        """
        voice = voice or self.default_voice
        
        # Analyze text and add appropriate emotion markers
        processed_text = self._add_natural_emotions(text)
        
        return self.synthesize(processed_text, voice)
    
    def _add_natural_emotions(self, text: str) -> str:
        """
        Add natural vocal directions to make speech more expressive.
        Orpheus supports: [cheerful], [sad], [excited], [calm], etc.
        """
        # Don't modify if already has directions
        if '[' in text and ']' in text:
            return text
        
        text_lower = text.lower()
        
        # Detect greeting patterns
        if any(word in text_lower for word in ['hey', 'hi', 'hello', 'welcome']):
            return f"[cheerful] {text}"
        
        # Detect congratulatory patterns
        if any(word in text_lower for word in ['great', 'excellent', 'amazing', 'wonderful', 'perfect']):
            return f"[excited] {text}"
        
        # Detect question patterns
        if text.strip().endswith('?'):
            return f"[friendly] {text}"
        
        # Default to calm, professional tone
        return text
    
    def _chunk_text(self, text: str, max_length: int = 195) -> list:
        """
        Split text into chunks at sentence boundaries.
        Preserves vocal directions at the start of each chunk if present.
        """
        if len(text) <= max_length:
            return [text]
        
        # Extract leading emotion tag if present
        emotion_tag = ""
        working_text = text
        if text.startswith('['):
            end_bracket = text.find(']')
            if end_bracket != -1:
                emotion_tag = text[:end_bracket + 1] + " "
                working_text = text[end_bracket + 1:].strip()
        
        chunks = []
        sentences = working_text.replace('!', '.').replace('?', '.').split('.')
        current_chunk = emotion_tag
        
        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue
            
            sentence_with_period = sentence + ". "
            
            if len(current_chunk) + len(sentence_with_period) <= max_length:
                current_chunk += sentence_with_period
            else:
                if current_chunk.strip():
                    chunks.append(current_chunk.strip())
                current_chunk = emotion_tag + sentence_with_period
        
        if current_chunk.strip():
            chunks.append(current_chunk.strip())
        
        return chunks if chunks else [text[:max_length]]
    
    def _concatenate_audio(self, audio_files: list) -> str:
        """
        Concatenate multiple WAV files into one.
        
        Args:
            audio_files: List of paths to WAV files
            
        Returns:
            Path to concatenated audio file
        """
        if not audio_files:
            raise ValueError("No audio files to concatenate")
        
        output_path = os.path.join(self.temp_folder, f"tts_concat_{uuid.uuid4()}.wav")
        
        # Read first file to get parameters
        with wave.open(audio_files[0], 'rb') as first:
            params = first.getparams()
            frames = [first.readframes(first.getnframes())]
        
        # Read remaining files
        for audio_file in audio_files[1:]:
            with wave.open(audio_file, 'rb') as wf:
                frames.append(wf.readframes(wf.getnframes()))
        
        # Write concatenated file
        with wave.open(output_path, 'wb') as output:
            output.setparams(params)
            for frame_data in frames:
                output.writeframes(frame_data)
        
        # Cleanup individual files
        for f in audio_files:
            if os.path.exists(f):
                os.remove(f)
        
        return output_path
    
    def cleanup_temp_files(self, max_age_seconds: int = 3600):
        """
        Clean up old temporary audio files.
        
        Args:
            max_age_seconds: Delete files older than this (default 1 hour)
        """
        import time
        current_time = time.time()
        
        for filename in os.listdir(self.temp_folder):
            filepath = os.path.join(self.temp_folder, filename)
            if os.path.isfile(filepath):
                file_age = current_time - os.path.getmtime(filepath)
                if file_age > max_age_seconds:
                    try:
                        os.remove(filepath)
                    except:
                        pass
    
    def get_available_voices(self) -> dict:
        """Return available TTS voices organized by gender."""
        return self.voices


class VoiceCallSession:
    """
    Manages a single voice call session for CV creation.
    Handles turn-taking, audio queuing, and state management.
    """
    
    def __init__(self, session_id: str, voice_service: VoiceService):
        self.session_id = session_id
        self.voice_service = voice_service
        self.state = "idle"  # idle, listening, processing, speaking
        self.voice = voice_service.default_voice
        self.audio_queue = []
        self.pending_audio = None
    
    def set_voice(self, voice: str):
        """Set the AI voice for this session."""
        if voice in self.voice_service.voices["male"] + self.voice_service.voices["female"]:
            self.voice = voice
    
    def process_user_speech(self, audio_path: str) -> str:
        """
        Process user's speech input.
        
        Args:
            audio_path: Path to user's audio file
            
        Returns:
            Transcribed text
        """
        self.state = "processing"
        try:
            text, metadata = self.voice_service.transcribe(audio_path)
            return text
        finally:
            self.state = "idle"
    
    def generate_ai_speech(self, text: str) -> str:
        """
        Generate AI speech response.
        
        Args:
            text: Text for AI to speak
            
        Returns:
            Path to audio file
        """
        self.state = "speaking"
        try:
            audio_path = self.voice_service.synthesize_with_variations(text, self.voice)
            return audio_path
        finally:
            self.state = "idle"
    
    def get_state(self) -> dict:
        """Get current session state."""
        return {
            "session_id": self.session_id,
            "state": self.state,
            "voice": self.voice
        }
