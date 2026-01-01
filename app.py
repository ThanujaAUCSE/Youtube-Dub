import os
import subprocess
import ffmpeg
import yt_dlp
import whisper
import torch
import time
import threading
import json
import google.generativeai as genai
from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
from pydub import AudioSegment
from gtts import gTTS

# Initialize Flask app
app = Flask(__name__)
CORS(app)
UPLOAD_FOLDER = 'downloads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# Global dictionary to store task status
tasks = {}

# --- Configuration ---
GEMINI_API_KEY = "AIzaSyCmzayoGaLZ2iV5iyOBjSp-oQ7aj_Mt7L8"  # Replace with your Gemini API key
if not GEMINI_API_KEY or GEMINI_API_KEY == "YOUR_GEMINI_API_KEY":
    raise ValueError("GEMINI_API_KEY is not set. Please set your API key.")
genai.configure(api_key=GEMINI_API_KEY)

WHISPER_MODEL = "base"  # You can use "small", "medium", or "large"

# --- Core Processing Functions ---
def translate_text_with_gemini(text, target_lang_code):
    """Translates text using Gemini AI."""
    try:
        model = genai.GenerativeModel('gemini-1.5-flash')
        prompt = f"Translate the following text to {target_lang_code}. Only provide the translated text, do not add any additional commentary or quotes: {text}"
        response = model.generate_content(prompt)
        if response.text:
            return response.text.strip()
        else:
            raise Exception("Gemini returned no text for translation.")
    except Exception as e:
        print(f"Gemini translation error: {e}")
        raise e

def process_dubbing_task(task_id, youtube_url, source_lang, target_lang, voice_cloning):
    try:
        tasks[task_id]['status'] = 'processing'
        tasks[task_id]['steps'][0]['status'] = 'processing'
        tasks[task_id]['message'] = 'Downloading video from YouTube...'

        video_path = os.path.join(app.config['UPLOAD_FOLDER'], f"{task_id}.mp4")
        audio_path = os.path.join(app.config['UPLOAD_FOLDER'], f"{task_id}.wav")

        ydl_opts = {
        'format': 'bestvideo+bestaudio/best',
        'merge_output_format': 'mp4',  # ensures final file is MP4
        'outtmpl': video_path,
        'noplaylist': True,
    }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([youtube_url])

        ffmpeg.input(video_path).output(audio_path, acodec='pcm_s16le', ac=1, ar='16k').run(overwrite_output=True)
        tasks[task_id]['steps'][0]['status'] = 'completed'
        tasks[task_id]['steps'][1]['status'] = 'completed'

        tasks[task_id]['message'] = 'Transcribing speech...'
        tasks[task_id]['steps'][2]['status'] = 'processing'
        device = "cuda" if torch.cuda.is_available() else "cpu"
        model = whisper.load_model(WHISPER_MODEL, device=device)
        transcription_result = model.transcribe(audio_path, language=source_lang)
        original_text = transcription_result["text"]
        tasks[task_id]['steps'][2]['status'] = 'completed'

        tasks[task_id]['message'] = 'Translating transcription with Gemini...'
        tasks[task_id]['steps'][3]['status'] = 'processing'
        translated_text = translate_text_with_gemini(original_text, target_lang)
        tasks[task_id]['steps'][3]['status'] = 'completed'

        tasks[task_id]['message'] = 'Generating new audio with gTTS...'
        tasks[task_id]['steps'][4]['status'] = 'processing'
        dubbed_audio_path = os.path.join(app.config['UPLOAD_FOLDER'], f"dubbed_{task_id}.mp3")

        tts = gTTS(text=translated_text, lang=target_lang)
        tts.save(dubbed_audio_path)
        tasks[task_id]['steps'][4]['status'] = 'completed'

        # Step 6: Merge audio with video
        tasks[task_id]['message'] = 'Merging audio with video...'
        tasks[task_id]['steps'][5]['status'] = 'processing'
        final_video_path = os.path.join(app.config['UPLOAD_FOLDER'], f"dubbed_{task_id}.mp4")

        # Load inputs
        input_video = ffmpeg.input(video_path)
        input_audio = ffmpeg.input(dubbed_audio_path)

        # Replace audio in video
        ffmpeg.output(
            input_video['v'],  # get video stream only
            input_audio['a'],  # get audio stream only
            final_video_path,
            vcodec='copy',
            acodec='aac',
            strict='experimental'
        ).run(overwrite_output=True)

        tasks[task_id]['steps'][5]['status'] = 'completed'

        tasks[task_id]['message'] = 'Finalizing video...'
        tasks[task_id]['steps'][6]['status'] = 'processing'
        tasks[task_id]['steps'][6]['status'] = 'completed'

        # Cleanup
        os.remove(video_path)
        os.remove(audio_path)
        os.remove(dubbed_audio_path)

        tasks[task_id]['final_video_path'] = final_video_path
        tasks[task_id]['message'] = 'Dubbing completed successfully!'
        tasks[task_id]['status'] = 'completed'

    except Exception as e:
        print(f"Error in dubbing process: {e}")
        tasks[task_id]['message'] = f'An error occurred: {str(e)}'
        tasks[task_id]['status'] = 'error'
        for step in tasks[task_id]['steps']:
            if step['status'] != 'completed':
                step['status'] = 'error'

# --- API Endpoints ---
@app.route('/api/dub_video', methods=['POST'])
def dub_video():
    data = request.json
    youtube_url = data.get('youtubeUrl')
    source_lang = data.get('sourceLanguage')
    target_lang = data.get('targetLanguage')
    voice_cloning = data.get('voiceCloning')

    if not youtube_url:
        return jsonify({"error": "No YouTube URL provided."}), 400

    task_id = str(int(time.time()))

    tasks[task_id] = {
        'status': 'pending',
        'message': 'Starting dubbing process...',
        'steps': [
            {'id': 'download', 'name': 'Download Video', 'description': 'Downloading video from YouTube', 'status': 'pending'},
            {'id': 'extract', 'name': 'Extract Audio', 'description': 'Extracting audio track from video', 'status': 'pending'},
            {'id': 'transcribe', 'name': 'Transcribe Speech', 'description': 'Converting speech to text using Whisper AI', 'status': 'pending'},
            {'id': 'translate', 'name': 'Translate Text', 'description': 'Translating transcription to target language', 'status': 'pending'},
            {'id': 'synthesize', 'name': 'Voice Synthesis', 'description': 'Generating new audio with cloned voice', 'status': 'pending'},
            {'id': 'merge', 'name': 'Merge Audio', 'description': 'Replacing original audio in video', 'status': 'pending'},
            {'id': 'finalize', 'name': 'Finalize', 'description': 'Preparing final dubbed video', 'status': 'pending'}
        ],
        'final_video_path': None
    }

    thread = threading.Thread(target=process_dubbing_task, args=(task_id, youtube_url, source_lang, target_lang, voice_cloning))
    thread.start()

    return jsonify({"task_id": task_id}), 202

@app.route('/api/status/<task_id>', methods=['GET'])
def get_status(task_id):
    task = tasks.get(task_id)
    if not task:
        return jsonify({"error": "Task not found."}), 404
    return jsonify(task)

@app.route('/api/download/<filename>', methods=['GET'])
def download_file(filename):
    full_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    if not os.path.exists(full_path):
        return jsonify({"error": "File not found."}), 404
    return send_file(full_path, as_attachment=True)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)