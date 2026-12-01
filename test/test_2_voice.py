import asyncio
import edge_tts
import os

VOICE = "en-US-GuyNeural" # Try "en-US-JennyNeural" for a female voice

async def test_voice():
    if not os.path.exists("script.txt"):
        print("❌ script.txt not found! Run test_1_script.py first.")
        return

    with open("script.txt", "r") as f:
        text = f.read()

    print(f"🎙️ Generating voiceover for: {text[:30]}...")
    communicate = edge_tts.Communicate(text, VOICE)
    await communicate.save("audio.mp3")
    
    file_size = os.path.getsize("audio.mp3")
    print(f"✅ SUCCESS! Audio saved as audio.mp3 ({file_size} bytes)")

if __name__ == "__main__":
    asyncio.run(test_voice())