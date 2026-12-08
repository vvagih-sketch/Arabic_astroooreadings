"""
reel_maker.py - stitches carousel images and music into a 9:16 Reel.
Requires: pip install moviepy==1.0.3
"""
import os
import sys
from datetime import date
from moviepy.editor import ImageClip, AudioFileClip, concatenate_videoclips, CompositeVideoClip, ColorClip
import music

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
        # Create a 9:16 dark vertical background
        bg = ColorClip(size=(1080, 1920), color=(15, 15, 20)).set_duration(3)
        
        # Load the image and resize it to fit the width (1080px)
        fg = ImageClip(img).set_duration(3)
        if fg.w > 1080:
            fg = fg.resize(width=1080)
            
        # Center the image on the background
        fg = fg.set_position(("center", "center"))
        
        # Combine the background and the image so no edges are cropped
        clip = CompositeVideoClip([bg, fg])
        clips.append(clip)
        
    video = concatenate_videoclips(clips, method="compose")
    
    # 4. Add Audio
    audio = AudioFileClip(track["path"]).subclip(track["start"], track["start"] + video.duration)
    video = video.set_audio(audio)
    
    # 5. Export
    out_path = os.path.join(folder, "reel.mp4")
    print(f"Rendering video to {out_path}... (this may take a few minutes)")
    video.write_videofile(out_path, fps=24, codec="libx264", audio_codec="aac")
    print("Done!")
    
    # 6. Save the credit line to caption.txt for prepare.py
    cap_path = os.path.join(folder, "caption.txt")
    if os.path.exists(cap_path):
        caption = open(cap_path, encoding="utf-8-sig").read().strip()
        with open(cap_path, "w", encoding="utf-8") as f:
            f.write(caption + f"\n\n{track['credit']}")
        print("Credit line appended to caption.txt")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("Usage: python reel_maker.py YYYY-MM-DD")
    make_reel(sys.argv[1])