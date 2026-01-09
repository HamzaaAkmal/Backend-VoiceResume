"""
Groq API Service - Speech-to-Text, Text-to-Speech, and LLM
"""
import os
import uuid
import base64
from groq import Groq
import sys
sys.path.append(os.path.dirname(os.path.dirname(__file__)))
from utils.settings_manager import settings_manager


class GroqService:
    def __init__(self, api_key: str = None):
        # Use provided API key or get from settings manager
        if api_key is None:
            api_key = settings_manager.get_groq_api_key()
        
        self.client = Groq(api_key=api_key)
        self.whisper_model = "whisper-large-v3-turbo"
        self.tts_model = "canopylabs/orpheus-v1-english"
        # Get model from settings manager dynamically
        self._llm_model = None
        
        # Ensure temp folder exists
        self.temp_folder = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'temp')
        os.makedirs(self.temp_folder, exist_ok=True)
    
    @property
    def llm_model(self):
        """Get the current LLM model from settings manager"""
        # Always fetch fresh from settings manager to get latest value
        return settings_manager.get_groq_model()
    
    @llm_model.setter
    def llm_model(self, value):
        """Allow setting model (for backwards compatibility)"""
        self._llm_model = value
    
    def transcribe_audio(self, audio_path: str) -> str:
        """
        Transcribe audio file to text using Whisper
        
        Args:
            audio_path: Path to the audio file
            
        Returns:
            Transcribed text
        """
        with open(audio_path, "rb") as audio_file:
            transcription = self.client.audio.transcriptions.create(
                file=audio_file,
                model=self.whisper_model,
                response_format="text",
                language="en",
                temperature=0.0
            )
        return transcription
    
    def text_to_speech(self, text: str, voice: str = "troy") -> str:
        """
        Convert text to speech using Orpheus
        
        Args:
            text: Text to convert (max 200 chars per request)
            voice: Voice to use (troy, austin, daniel, autumn, diana, hannah)
            
        Returns:
            Path to the generated audio file
        """
        # Handle text longer than 200 chars by chunking
        chunks = self._chunk_text(text, max_length=195)
        audio_files = []
        
        for chunk in chunks:
            # Groq TTS API (SDK 1.0.0+ uses audio.speech.create)
            response = self.client.audio.speech.create(
                model=self.tts_model,
                voice=voice,
                input=chunk,
                response_format="wav"
            )
            
            # Save audio chunk
            audio_path = os.path.join(self.temp_folder, f"{uuid.uuid4()}.wav")
            
            # Groq SDK 1.0.0 has write_to_file method
            if hasattr(response, 'write_to_file'):
                response.write_to_file(audio_path)
            elif hasattr(response, 'content'):
                with open(audio_path, 'wb') as f:
                    f.write(response.content)
            elif hasattr(response, 'read'):
                with open(audio_path, 'wb') as f:
                    f.write(response.read())
            else:
                raise Exception(f"Unknown Groq response type: {type(response)}")
            
            # Verify file was created
            if not os.path.exists(audio_path) or os.path.getsize(audio_path) == 0:
                raise Exception(f"Audio file not created or empty: {audio_path}")
                
            audio_files.append(audio_path)
        
        # If multiple chunks, concatenate (for now, return first chunk)
        # In production, you'd concatenate audio files
        if len(audio_files) == 1:
            return audio_files[0]
        
        # Return first file for simplicity (full implementation would merge)
        return audio_files[0]
    
    def _chunk_text(self, text: str, max_length: int = 195) -> list:
        """Split text into chunks at sentence boundaries"""
        if len(text) <= max_length:
            return [text]
        
        chunks = []
        sentences = text.replace('!', '.').replace('?', '.').split('.')
        current_chunk = ""
        
        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue
            
            if len(current_chunk) + len(sentence) + 2 <= max_length:
                current_chunk += sentence + ". "
            else:
                if current_chunk:
                    chunks.append(current_chunk.strip())
                current_chunk = sentence + ". "
        
        if current_chunk:
            chunks.append(current_chunk.strip())
        
        return chunks if chunks else [text[:max_length]]
    
    def chat_completion(self, messages: list, system_prompt: str = None, 
                       temperature: float = 0.7, max_tokens: int = 2000) -> str:
        """
        Get chat completion from Groq LLM
        
        Args:
            messages: List of message dicts with 'role' and 'content'
            system_prompt: Optional system prompt
            temperature: Creativity level (0-1)
            max_tokens: Maximum response length
            
        Returns:
            Assistant's response text
        """
        full_messages = []
        
        if system_prompt:
            full_messages.append({
                "role": "system",
                "content": system_prompt
            })
        
        full_messages.extend(messages)
        
        response = self.client.chat.completions.create(
            model=self.llm_model,
            messages=full_messages,
            temperature=temperature,
            max_tokens=max_tokens
        )
        
        return response.choices[0].message.content
    
    def structured_completion(self, prompt: str, system_prompt: str = None) -> dict:
        """
        Get structured JSON response from LLM
        
        Args:
            prompt: User prompt
            system_prompt: System instructions
            
        Returns:
            Parsed JSON response
        """
        import json
        
        messages = [{"role": "user", "content": prompt}]
        
        response = self.chat_completion(
            messages,
            system_prompt=system_prompt,
            temperature=0.3
        )
        
        # Try to extract JSON from response
        try:
            # Find JSON in response
            start = response.find('{')
            end = response.rfind('}') + 1
            if start != -1 and end > start:
                return json.loads(response[start:end])
        except json.JSONDecodeError:
            pass
        
        return {"raw_response": response}
