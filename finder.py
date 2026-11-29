import os
import feedparser
import urllib.request
import urllib.parse
import json
from datetime import datetime, timedelta

# --- CONFIGURATION ---
DISCORD_WEBHOOK_URL = os.getenv("DISCORD_WEBHOOK_URL")
YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY")
NICHES = ["AI tools", "personal finance tips", "stoic motivation", "excel tricks"]
DAYS_LOOKBACK = 7

# --- WEBHOOK FUNCTION ---
def send_to_discord(title, url, source, metrics):
    payload = {
        "embeds": [{
            "title": f"🔥 {title}",
            "description": (
                f"Source: {source}\n"
                f"Metrics: {metrics}\n"
                f"[Watch Here]({url})"
            ),
            "color": 3066993,
            "timestamp": datetime.utcnow().isoformat() + "Z"
        }]
    }

    discord_request(payload)

# --- TEST FUNCTION ---
def test_discord_connection():
    print("🚀 Testing Discord connection...")

    payload = {
        "content": "✅ Connection Successful! Your GitHub Automation is working."
    }

    discord_request(payload)

    print("✅ Discord connection successful!")
    
def discord_request(payload):
    if not DISCORD_WEBHOOK_URL:
        raise ValueError("DISCORD_WEBHOOK_URL secret is missing!")

    if not DISCORD_WEBHOOK_URL.startswith(
        "https://discord.com/api/webhooks/"
    ):
        raise ValueError("Discord webhook URL format looks incorrect!")

    req = urllib.request.Request(
        DISCORD_WEBHOOK_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    try:
        with urllib.request.urlopen(req, timeout=20) as response:
            print(f"Discord response: HTTP {response.status}")

    except urllib.error.HTTPError as e:
        print(f"❌ Discord HTTP Error: {e.code}")
        print(f"Discord response: {e.read().decode('utf-8', errors='replace')}")
        raise

    except urllib.error.URLError as e:
        print(f"❌ Connection error: {e.reason}")
        raise

def check_reddit_rss():
    print("\n--- Checking Reddit ---")
    subreddits = ["youtubeshorts", "TikTokCringe", "shorts"]
    for sub in subreddits:
        url = f"https://www.reddit.com/r/{sub}/top/.rss?t=week"
        feed = feedparser.parse(url)
        print(f"Found {len(feed.entries)} entries in r/{sub}")
        for entry in feed.entries[:5]: 
            if any(niche.lower() in entry.title.lower() for niche in NICHES):
                print(f"  -> Match found: {entry.title}")
                send_to_discord(entry.title, entry.link, f"r/{sub}", "High Upvotes (Reddit Top)")

def check_youtube_shorts():
    print("\n--- Checking YouTube ---")
    if not YOUTUBE_API_KEY:
        print("⚠️ YOUTUBE_API_KEY is missing! Skipping YouTube.")
        return
    
    for niche in NICHES:
        print(f"Searching YouTube for: '{niche}'")
        search_url = (
            f"https://www.googleapis.com/youtube/v3/search?part=snippet"
            f"&q={urllib.parse.quote(niche)}&type=video&videoDuration=short"
            f"&order=viewCount&publishedAfter={(datetime.utcnow() - timedelta(days=DAYS_LOOKBACK)).isoformat()}Z"
            f"&maxResults=5&key={YOUTUBE_API_KEY}"
        )
        req = urllib.request.urlopen(search_url)
        data = json.loads(req.read())
        items = data.get("items", [])
        print(f"  Found {len(items)} videos.")
        
        for item in items:
            video_id = item["id"]["videoId"]
            title = item["snippet"]["title"]
            url = f"https://www.youtube.com/watch?v={video_id}"
            
            stats_url = f"https://www.googleapis.com/youtube/v3/videos?part=statistics&id={video_id}&key={YOUTUBE_API_KEY}"
            stats_req = urllib.request.urlopen(stats_url)
            stats_data = json.loads(stats_req.read())
            
            if stats_data["items"]:
                stats = stats_data["items"][0]["statistics"]
                views = int(stats.get("viewCount", 0))
                likes = int(stats.get("likeCount", 0))
                
                # Calculate ratio safely
                like_ratio = (likes / views) if views > 0 else 0
                
                print(f"    -> '{title}' | Views: {views} | Likes: {likes} | Ratio: {like_ratio:.2%}")
                
                # Filter: > 50k views and > 4% like ratio
                if views > 50000 and like_ratio > 0.04:
                    print(f"       ✅ PASSED FILTERS! Sending to Discord.")
                    send_to_discord(title, url, "YouTube Shorts", f"Views: {views:,} | Likes: {likes:,}")
                else:
                    print(f"       ❌ Skipped (Needs >50k views & >4% ratio)")

if __name__ == "__main__":
    # 1. TEST THE WEBHOOK FIRST
    test_discord_connection()
    
    # 2. RUN THE SCANNERS
    check_reddit_rss()
    check_youtube_shorts()
    
    print("\n🏁 Scan complete.")