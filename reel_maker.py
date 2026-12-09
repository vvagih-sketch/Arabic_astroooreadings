"""
reel_maker.py - stitches the carousel images and music into a 9:16 slideshow Reel.
Compatible with MoviePy v1.x and v2.x.   Usage: python reel_maker.py YYYY-MM-DD

Fixes vs the previous version:
  * only carousel_*.jpg are used (reels.py also leaves reel_cover.jpg in the folder, which was being added as an extra slide)
  * music shorter than start+video length is looped instead of crashing
  * audio fades in/out, video is yuv420p + faststart (Instagram friendly)
  * never overwrites the reel.mp4 that reels.py made: if it exists, this one is saved as reel_slideshow.mp4
  * the credit line is added to caption.txt only once
"""
import os
import re
import sys
from datetime import date

import music

try:
    from moviepy import ImageClip, AudioFileClip, concatenate_videoclips, CompositeVideoClip, ColorClip, concatenate_audioclips
    from moviepy import afx
    MOVIEPY_V2 = True
except ImportError:
    from moviepy.editor import ImageClip, AudioFileClip, concatenate_videoclips, CompositeVideoClip, ColorClip, concatenate_audioclips
    MOVIEPY_V2 = False

RW, RH = 1080, 1920
SECONDS_PER_IMAGE = 3


def _dur(clip, t):
    return clip.with_duration(t) if MOVIEPY_V2 else clip.set_duration(t)


def _pos(clip, p):
    return clip.with_position(p) if MOVIEPY_V2 else clip.set_position(p)


def _fit_width(clip, w):
    return clip.resized(width=w) if MOVIEPY_V2 else clip.resize(width=w)


def _sub(clip, a, b):
    return clip.subclipped(a, b) if MOVIEPY_V2 else clip.subclip(a, b)


def build_audio(path, start, length):
    """Music clip of exactly `length` seconds, looped if the file is too short, with fades."""
    src = AudioFileClip(path)
    start = start if start < src.duration - 1 else 0
    part = _sub(src, start, src.duration)
    pieces, got = [part], part.duration
    while got < length:                                   # loop from the beginning of the file
        pieces.append(src)
        got += src.duration
    audio = concatenate_audioclips(pieces) if len(pieces) > 1 else part
    audio = _sub(audio, 0, length)
    if MOVIEPY_V2:
        return audio.with_effects([afx.AudioFadeIn(0.5), afx.AudioFadeOut(1.2)])
    return audio.audio_fadein(0.5).audio_fadeout(1.2)


def make_reel(day_str):
    day = date.fromisoformat(day_str)
    folder = os.path.join("output", day_str)

    # 1. Get images (carousel slides only, in order)
    images = [os.path.join(folder, f) for f in sorted(os.listdir(folder))
              if f.lower().endswith(".jpg") and f.startswith("carousel_")]
    if not images:
        sys.exit(f"No carousel_*.jpg images found in {folder}. Run designer.py first.")

    # 2. Pick music
    print("Selecting music...")
    track = music.pick(day, mood="uplifting")
    print(f"Using: {track['title']} by {track['artist']}")

    # 3. Build video clips
    clips = []
    for img in images:
        bg = _dur(ColorClip(size=(RW, RH), color=(15, 15, 20)), SECONDS_PER_IMAGE)
        fg = _dur(ImageClip(img), SECONDS_PER_IMAGE)
        if fg.w != RW:
            fg = _fit_width(fg, RW)
        fg = _pos(fg, ("center", "center"))
        clips.append(CompositeVideoClip([bg, fg]))
    video = concatenate_videoclips(clips, method="compose")

    # 4. Audio
    audio = build_audio(track["path"], track["start"], video.duration)
    video = video.with_audio(audio) if MOVIEPY_V2 else video.set_audio(audio)

    # 5. Export (do not clobber the reel that reels.py made)
    made_by_reels = os.path.exists(os.path.join(folder, "reel_script.json")) and os.path.exists(os.path.join(folder, "reel.mp4"))
    out_path = os.path.join(folder, "reel_slideshow.mp4" if made_by_reels else "reel.mp4")
    print(f"Rendering video to {out_path}... (this may take a few minutes)")
    video.write_videofile(out_path, fps=24, codec="libx264", audio_codec="aac", preset="medium",
                          ffmpeg_params=["-pix_fmt", "yuv420p", "-movflags", "+faststart"])
    print("Done!")

    # 6. Credit line -> caption.txt (once)
    cap_path = os.path.join(folder, "caption.txt")
    if os.path.exists(cap_path):
        with open(cap_path, encoding="utf-8-sig") as f:
            caption = f.read().strip()
        if track["credit"] not in caption:
            with open(cap_path, "w", encoding="utf-8") as f:
                f.write(caption + f"\n\n{track['credit']}")
            print("Credit line appended to caption.txt")


if __name__ == "__main__":
    a = sys.argv[1:]
    d = next((x for x in a if re.fullmatch(r"\d{4}-\d{2}-\d{2}", x)), date.today().isoformat())
    make_reel(d)
