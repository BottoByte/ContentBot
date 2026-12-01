import os
import requests, json
import subprocess
import sys

from dotenv import load_dotenv

load_dotenv()

PIXABAY_API_KEY = os.getenv("PIXABAY_API_KEY")
if not PIXABAY_API_KEY:
    raise RuntimeError("PIXABAY_API_KEY not set. Add it to your .env file.")


QUERY = "space galaxy"
TARGET_W, TARGET_H = 1080, 1920
MAX_CLIPS = 3

def download_and_crop(clip_url: str, out_path: str) -> bool:
    """Stream download → center-crop to 9:16 → save (audio stripped)."""
    
    tmp = out_path + ".src.mp4"
    with requests.get(clip_url, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(chunk_size=1 << 20):
                f.write(chunk)
                
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-i", tmp,
        "-vf", f"crop=ih*9/16:ih,scale={TARGET_W}:{TARGET_H}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        "-an",
        out_path,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    
    try:
        import os; os.remove(tmp)
    except OSError:
        pass

    if result.returncode != 0:
        print(f"     ❌ ffmpeg failed: {result.stderr[:200]}")
        return False
    return True

def test_footage():
    
    params = {
        "key": PIXABAY_API_KEY,
        "q": QUERY,
        "per_page": 30,          # fetch extra so we can filter for vertical
        "safesearch": "true",
        "order": "popular",
    }
    
    print(f"🎬 Searching Pixabay for: {QUERY}...")
    r = requests.get("https://pixabay.com/api/videos/", params=params, timeout=30)
    r.raise_for_status()
    hits = r.json().get("hits", [])
    print(f"   raw hits: {len(hits)}")
    
    if not hits:
        print("❌ No videos found. Try a broader query like 'galaxy' or 'space'.")
        return
    hits.sort(key=lambda h: h.get("views", 0), reverse=True)
    
    downloaded = 0
    for hit in hits:
        if downloaded >= MAX_CLIPS:          
            break
        
        videos = hit.get("videos", {})
        src = None
        for q in ("large", "medium", "small", "tiny"):
            v = videos.get(q)
            if v and v.get("url"):
                src = v
                break
        if not src:
            continue
        
        print(f"  📥 id={hit['id']} views={hit.get('views', 0)} "
              f"{src['width']}x{src['height']} "
              f"({src.get('size', 0) // 1024} KB) → cropping to 9:16")
        
        out_path = f"clip_{downloaded}.mp4"
        if download_and_crop(src["url"], out_path):
            print(f"     ↳ saved {out_path}")
            downloaded += 1
           
    print(f"\n✅ SUCCESS! Downloaded + cropped {downloaded} vertical clips.")

if __name__ == "__main__":
    test_footage()