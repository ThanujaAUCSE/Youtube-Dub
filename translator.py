from googletrans import Translator
translator = Translator()

def translate_text(text, src, tgt):
    return translator.translate(text, src=src, dest=tgt).text