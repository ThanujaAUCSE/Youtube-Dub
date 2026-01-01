from faster_whisper import WhisperModel

def transcribe_audio(audio_path):
    model = WhisperModel("base")

    segments, info = model.transcribe(audio_path)

    transcription = ""
    for segment in segments:
        transcription += segment.text + " "

    return transcription.strip()
