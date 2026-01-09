"""
Dynamic Settings Manager
Loads settings from admin_settings.json with fallback to environment variables
"""
import os
import json
from typing import Dict, Any

class SettingsManager:
    _instance = None
    _settings_file = 'admin_settings.json'
    _cached_settings = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(SettingsManager, cls).__new__(cls)
        return cls._instance
    
    def load_settings(self) -> Dict[str, Any]:
        """Load settings from file or environment variables"""
        try:
            # Try to load from admin_settings.json first
            if os.path.exists(self._settings_file):
                with open(self._settings_file, 'r') as f:
                    file_settings = json.load(f)
                    # Cache the settings
                    self._cached_settings = {
                        'groq_api_key': file_settings.get('groq_api_key') or os.getenv('GROQ_API_KEY', ''),
                        'groq_model': file_settings.get('groq_model') or os.getenv('GROQ_MODEL', 'moonshotai/kimi-k2-instruct-0905'),
                        'supabase_url': file_settings.get('supabase_url') or os.getenv('SUPABASE_URL', ''),
                        'supabase_key': file_settings.get('supabase_key') or os.getenv('SUPABASE_ANON_KEY', ''),
                    }
                    return self._cached_settings
        except Exception as e:
            print(f"Error loading settings file: {e}")
        
        # Fallback to environment variables
        self._cached_settings = {
            'groq_api_key': os.getenv('GROQ_API_KEY', ''),
            'groq_model': os.getenv('GROQ_MODEL', 'moonshotai/kimi-k2-instruct-0905'),
            'supabase_url': os.getenv('SUPABASE_URL', ''),
            'supabase_key': os.getenv('SUPABASE_ANON_KEY', ''),
        }
        return self._cached_settings
    
    def get_groq_api_key(self) -> str:
        """Get current Groq API key"""
        if not self._cached_settings:
            self.load_settings()
        return self._cached_settings.get('groq_api_key', '')
    
    def get_groq_model(self) -> str:
        """Get current Groq model"""
        if not self._cached_settings:
            self.load_settings()
        return self._cached_settings.get('groq_model', 'moonshotai/kimi-k2-instruct-0905')
    
    def get_supabase_url(self) -> str:
        """Get current Supabase URL"""
        if not self._cached_settings:
            self.load_settings()
        return self._cached_settings.get('supabase_url', '')
    
    def get_supabase_key(self) -> str:
        """Get current Supabase key"""
        if not self._cached_settings:
            self.load_settings()
        return self._cached_settings.get('supabase_key', '')
    
    def save_settings(self, settings: Dict[str, Any]) -> bool:
        """Save settings to file and update cache"""
        try:
            # Add timestamp
            settings['last_updated'] = __import__('datetime').datetime.now().isoformat()
            
            # Save to file
            with open(self._settings_file, 'w') as f:
                json.dump(settings, f, indent=2)
            
            # Update cache
            self._cached_settings = settings
            
            # Update environment variables for current session
            if settings.get('groq_api_key'):
                os.environ['GROQ_API_KEY'] = settings['groq_api_key']
            if settings.get('groq_model'):
                os.environ['GROQ_MODEL'] = settings['groq_model']
            if settings.get('supabase_url'):
                os.environ['SUPABASE_URL'] = settings['supabase_url']
            if settings.get('supabase_key'):
                os.environ['SUPABASE_ANON_KEY'] = settings['supabase_key']
            
            return True
        except Exception as e:
            print(f"Error saving settings: {e}")
            return False
    
    def reload_settings(self):
        """Force reload settings from file"""
        self._cached_settings = None
        return self.load_settings()


# Global instance
settings_manager = SettingsManager()
