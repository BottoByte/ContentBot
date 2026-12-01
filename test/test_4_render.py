import os
import subprocess
import sys
from PIL import Image, ImageDraw, ImageFont

FONT_PATH = "C:/Windows/Fonts/arialbd.ttf"
TARGET_W, TARGET_H = 1080, 1920


def ffprobe_duration(path: str) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", path],
        capture_output=True, text=True, check=True,
    )
    return float(out.stdout.strip())


def render_text_png(text: str, path: str = "overlay.png"):
    """Bake the caption into a transparent PNG (auto-fits font size)."""
    W, H = TARGET_W - 80, 1200
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    font_size = 70
    while font_size >= 30:
        font = ImageFont.truetype(FONT_PATH, font_size)
        line_h = int(font_size * 1.3)
        words, lines, line = text.split(), [], ""
        for w in words:
            test = (line + " " + w).strip()
            if draw.textlength(test, font=font) <= W - 40:
                line = test
            else:
                lines.append(line); line = w
        if line:
            lines.append(line)
        total_h = line_h * len(lines)
        if total_h <= H - 60:
            break
        font_size -= 4

    y = (H - total_h) // 2
    for ln in lines:
        tw = draw.textlength(ln, font=font)
        x = (W - tw) // 2
        for dx in range(-3, 4):        # stroke
            for dy in range(-3, 4):
                draw.text((x + dx, y + dy), ln, font=font, fill="black")
        draw.text((x, y), ln, font=font, fill="white")
        y += line_h

    img.save(path)


def test_render():
    for item in ["script.txt", "audio.mp3"]:
        if not os.path.exists(item):
            print(f"❌ Missing {item}!")
            sys.exit(1)

    clip_files = sorted(
        f for f in os.listdir(".")
        if f.startswith("clip_") and f.endswith(".mp4")
    )
    if not clip_files:
        print("❌ No clip_ files found.")
        sys.exit(1)

    print("🎥 Assembling video via ffmpeg...")

    # 1) durations
    audio_duration = ffprobe_duration("audio.mp3")
    total_footage = sum(ffprobe_duration(f) for f in clip_files)
    n_cycles = int(audio_duration / total_footage) + 1
    print(f"   audio={audio_duration:.2f}s footage={total_footage:.2f}s cycles={n_cycles}")

    # 2) build the concat playlist (absolute paths + repeat N times)
    with open("clips.txt", "w", encoding="utf-8") as f:
        for _ in range(n_cycles):
            for c in clip_files:
                f.write(f"file '{os.path.abspath(c)}'\n")

    # 3) bake the caption PNG from script.txt
    with open("script.txt", encoding="utf-8") as f:
        render_text_png(f.read().strip())
    print("   overlay.png baked from script.txt")

    # 4) single ffmpeg pass: concat → trim → overlay → encode → mux audio
    filter_complex = (
        f"[0:v]trim=0:{audio_duration},setpts=PTS-STARTPTS[bg];"
        f"[1:v]format=rgba[ov];"
        f"[bg][ov]overlay=(W-w)/2:(H-h)/2:shortest=1,format=yuv420p[v]"
    )
    cmd = [
        "ffmpeg", "-y", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", "clips.txt",
        "-loop", "1", "-i", "overlay.png",
        "-i", "audio.mp3",
        "-filter_complex", filter_complex,
        "-map", "[v]", "-map", "2:a",
        "-t", str(audio_duration),
        "-r", "30",
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "23",
        "-c:a", "aac", "-strict", "-2", "-b:a", "128k",
        "-movflags", "+faststart",
        "final_video.mp4",
    ]

    print("⏳ Rendering with ffmpeg (should be 5–15 s)...")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print("❌ ffmpeg failed:")
        print(result.stderr[:2000])
        sys.exit(1)
    print("✅ SUCCESS! final_video.mp4 is ready.")


if __name__ == "__main__":
    test_render()