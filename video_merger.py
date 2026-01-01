import ffmpeg

def merge_audio_into_video(video_path, audio_path):
    output = "static/output.mp4"
    video = ffmpeg.input(video_path)
    audio = ffmpeg.input(audio_path)
    ffmpeg.output(video.video, audio.audio, output, vcodec='copy', acodec='aac', shortest=None).run(overwrite_output=True)
    return output