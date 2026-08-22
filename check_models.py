import os
import google.generativeai as genai
from dotenv import load_dotenv

# Load your .env file
load_dotenv()
api_key = os.getenv("GOOGLE_API_KEY")

if not api_key:
    print("ERROR: GOOGLE_API_KEY not found in your environment.")
    exit()

genai.configure(api_key=api_key)

print("Fetching available embedding models for your API key...\n")
try:
    models = genai.list_models()
    found = False
    
    for m in models:
        # We only care about models that support the "embedContent" method
        if 'embedContent' in m.supported_generation_methods:
            print(f"✅ Available Model Name: {m.name}")
            print(f"   Description: {m.description}")
            found = True
            
    if not found:
        print("❌ Your API key does not have access to ANY embedding models.")
        
except Exception as e:
    print(f"API Error: {e}")