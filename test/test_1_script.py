import os
from dotenv import load_dotenv
from google import genai

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if not GEMINI_API_KEY:
    raise RuntimeError("GEMINI_API_KEY not set. Add it to your .env file.")

TOPIC = "3 mind-blowing facts about black holes"
WORKING_FILE = "working_models.txt"

client = genai.Client(api_key=GEMINI_API_KEY)

def test_available_models():
    
    models = [
        m.name for m in client.models.list()
        if m.supported_actions and 'generateContent' in m.supported_actions
    ]
    candidates = [m.replace("models/", "") for m in models]
    
    working = []
    
    for name in candidates:
        try:
            r = client.models.generate_content(
                model=name,
                contents="Reply with the single word: ok",
            )
            print(f"✅ {name} -> {r.text.strip()[:40]!r}")
            working.append(name)
        except Exception as e:
            print(f"❌ {name} -> {type(e).__name__}: {str(e)[:120]}")
    with open(WORKING_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(working))
    print(f"\n💾 {len(working)} working model(s) saved to {WORKING_FILE}")
    
def pick_model() -> str:
    """Prefer 3.5-flash, then any flash, then whatever's on disk."""
    if os.path.exists(WORKING_FILE):
        with open(WORKING_FILE, encoding="utf-8") as f:
            cached = [ln.strip() for ln in f if ln.strip()]
        if "gemini-3.5-flash" in cached:
            return "gemini-3.5-flash"
        for name in cached:
            if "flash" in name and "image" not in name:
                return name
        if cached:
            return cached[0]
        
    return "gemini-3.5-flash"
            
def test_script():
    model = pick_model()
    prompt = (
        f"Write a highly engaging, viral 30-second short-form video script about: {TOPIC}. "
        "Format: Exactly 3 sentences. Hook the viewer immediately. Output ONLY the raw text."
    )
    
    print(f"🧠 Asking Gemini to write about: {TOPIC}...")
    response = client.models.generate_content(model=model, contents=prompt)
    script_text = response.text.strip()
    
    print(f"\n✅ SUCCESS! Generated Script:\n{script_text}")
    
    with open("script.txt", "w") as f:
        f.write(script_text)
    print("💾 Saved to script.txt")

if __name__ == "__main__":
    #test_available_models()
    test_script()