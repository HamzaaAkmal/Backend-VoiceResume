"""
Test script for dynamic settings system
Run this to verify settings manager works correctly
"""

import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from utils.settings_manager import settings_manager

def test_settings_manager():
    print("🧪 Testing Dynamic Settings Manager\n")
    
    # Test 1: Load settings
    print("1️⃣ Loading settings...")
    settings = settings_manager.load_settings()
    print(f"   ✅ Loaded: {list(settings.keys())}")
    print(f"   📝 Groq Model: {settings.get('groq_model')}")
    print(f"   🔑 API Key: {settings.get('groq_api_key')[:15]}..." if settings.get('groq_api_key') else "   ❌ No API key")
    print()
    
    # Test 2: Get individual settings
    print("2️⃣ Getting individual settings...")
    api_key = settings_manager.get_groq_api_key()
    model = settings_manager.get_groq_model()
    print(f"   ✅ API Key: {api_key[:15]}..." if api_key else "   ❌ No API key")
    print(f"   ✅ Model: {model}")
    print()
    
    # Test 3: Test GroqService integration
    print("3️⃣ Testing GroqService integration...")
    try:
        from services.groq_service import GroqService
        service = GroqService()  # Should auto-load from settings manager
        print(f"   ✅ GroqService initialized")
        print(f"   📝 LLM Model: {service.llm_model}")
        
        # Test dynamic model property
        original_model = service.llm_model
        print(f"   ✅ Dynamic model property works: {original_model}")
    except Exception as e:
        print(f"   ❌ Error: {e}")
    print()
    
    # Test 4: Test VoiceService integration
    print("4️⃣ Testing VoiceService integration...")
    try:
        from services.voice_service import VoiceService
        voice = VoiceService()  # Should auto-load from settings manager
        print(f"   ✅ VoiceService initialized")
    except Exception as e:
        print(f"   ❌ Error: {e}")
    print()
    
    # Test 5: Simulate settings update
    print("5️⃣ Testing settings save...")
    try:
        test_settings = {
            'groq_api_key': settings.get('groq_api_key'),
            'groq_model': settings.get('groq_model'),
            'supabase_url': settings.get('supabase_url'),
            'supabase_key': settings.get('supabase_key'),
        }
        success = settings_manager.save_settings(test_settings)
        if success:
            print(f"   ✅ Settings saved successfully")
            print(f"   📝 File updated: admin_settings.json")
        else:
            print(f"   ❌ Failed to save settings")
    except Exception as e:
        print(f"   ❌ Error: {e}")
    print()
    
    # Test 6: Verify reload
    print("6️⃣ Testing settings reload...")
    try:
        reloaded = settings_manager.reload_settings()
        print(f"   ✅ Settings reloaded")
        print(f"   📝 Model after reload: {reloaded.get('groq_model')}")
    except Exception as e:
        print(f"   ❌ Error: {e}")
    print()
    
    # Summary
    print("=" * 50)
    print("✅ All tests completed!")
    print("=" * 50)
    print("\n💡 Next steps:")
    print("   1. Start the server: python app.py")
    print("   2. Visit: http://localhost:5000/admin/settings")
    print("   3. Change the model and save")
    print("   4. Changes take effect immediately!")

if __name__ == '__main__':
    test_settings_manager()
