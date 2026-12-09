"""
reel_maker.py - stitches carousel images and music into a 9:16 Reel.
Compatible with MoviePy v1.x and v2.x.
"""
import os
import sys
from datetime import date
import music

try:
    from moviepy import ImageClip, AudioFileClip, concatenate_videoclips, CompositeVideoClip, ColorClip
    MOVIEPY_V2 = True
except ImportError:
    from moviepy.editor import ImageClip, AudioFileClip, concatenate_videoclips, CompositeVideoClip, ColorClip
    MOVIEPY_V2 = False


def make_reel(day_str):
    day = date.fromisoformat(day_str)
    folder = os.path.join("output", day_str)
    
    # 1. Get images
    images = [os.path.join(folder, f) for f in sorted(os.listdir(folder)) if f.endswith(".jpg")]
    if not images:
        sys.exit(f"No images found in {folder}")
        
    # 2. Pick music
    print("Selecting music...")
    track = music.pick(day, mood="uplifting") 
    print(f"Using: {track['title']} by {track['artist']}")
    
    # 3. Build video clips (3 seconds per image)
    clips = []
    for img in images:
        if MOVIEPY_V2:
            bg = ColorClip(size=(1080, 1920), color=(15, 15, 20)).with_duration(3)
            fg = ImageClip(img).with_duration(3)
            if fg.w > 1080:
                fg = fg.resized(width=1080)
            fg = fg.with_position(("center", "center"))
        else:
            bg = ColorClip(size=(1080, 1920), color=(15, 15, 20)).set_duration(3)
            fg = ImageClip(img).set_duration(3)
            if fg.w > 1080:
                fg = fg.resize(width=1080)
            fg = fg.set_position(("center", "center"))
            
        clip = CompositeVideoClip([bg, fg])
        clips.append(clip)
        
    video = concatenate_videoclips(clips, method="compose")
    
    # 4. Add Audio
    audio_path = track["path"]
    start_sec = track["start"]
    if MOVIEPY_V2:
        audio = AudioFileClip(audio_path).subclipped(start_sec, start_sec + video.duration)
        video = video.with_audio(audio)
    else:
        audio = AudioFileClip(audio_path).subclip(start_sec, start_sec + video.duration)
        video = video.set_audio(audio)
    
    # 5. Export
    out_path = os.path.join(folder, "reel.mp4")
    print(f"Rendering video to {out_path}... (this may take a few minutes)")
    if MOVIEPY_V2:
        video.write_videofile(out_path, fps=24, codec="libx264", audio_codec="aac")
    else:
        video.write_videofile(out_path, fps=24, codec="libx264", audio_codec="aac")
    print("Done!")
    
    # 6. Save credit line to caption.txt
    cap_path = os.path.join(folder, "caption.txt")
    if os.path.exists(cap_path):
        caption = open(cap_path, encoding="utf-8-sig").read().strip()
        with open(cap_path, "w", encoding="utf-8") as f:
            f.write(caption + f"\n\n{track['credit']}")
        print("Credit line appended to caption.txt")


if __name__ == "__main__":
    d = sys.argv[1] if len(sys.argv) > 1 else date.today().isoformat()
    make_reel(d)
