import os
import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv("GOOGLE_API_KEY")

genai.configure(api_key=api_key)

print("Fetching available AI Chat models for your API key...\n")
try:
    models = genai.list_models()
    found = False
    
    for m in models:
        # Notice we are checking for "generateContent" this time instead of "embedContent"
        if 'generateContent' in m.supported_generation_methods:
            print(f"✅ Available Model Name: {m.name}")
            found = True
            
    if not found:
        print("❌ Your API key does not have access to ANY text generation models.")
        
except Exception as e:
    print(f"API Error: {e}")