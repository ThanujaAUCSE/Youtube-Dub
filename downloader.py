import yt_dlp
import os
import ffmpeg

def download_video(url):
    os.makedirs("temp", exist_ok=True)
    opts = {
        "outtmpl": "temp/video.%(ext)s",
        "format": "bestvideo+bestaudio"
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url)
    ext = info["ext"]
    video_file = f"temp/video.{ext}"
    audio_file = "temp/audio.mp3"
    ffmpeg.input(video_file).output(audio_file, acodec="mp3").run(overwrite_output=True)
    return video_file, audio_file
