from gtts import gTTS
import uuid

def synthesize_audio(text, lang):
    fname = f"temp/{uuid.uuid4()}.mp3"
    tts = gTTS(text, lang=lang)
    tts.save(fname)
    return fname