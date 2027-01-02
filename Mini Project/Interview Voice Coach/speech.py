"""Speech adapter and simple, deterministic delivery metrics."""
import io
import re
import tempfile
import threading
import wave
from pathlib import Path

MAX_SECONDS = 120
MAX_WAV_BYTES = 16_000 * 2 * MAX_SECONDS + 65_536
VOICES = {
    "Neerja · Indian English": "en-IN-NeerjaNeural",
    "Prabhat · Indian English": "en-IN-PrabhatNeural",
}
FILLERS = ("you know", "i mean", "kind of", "sort of", "um", "uh", "erm", "actually", "basically")
TOKEN = re.compile(r"\b[\w]+(?:['’-][\w]+)*\b", re.UNICODE)

def check_wav(data):
    """Return actual duration; reject oversized or wrongly formatted audio."""
    if not isinstance(data, bytes) or not data or len(data) > MAX_WAV_BYTES:
        raise ValueError("Record a WAV answer of at most two minutes.")
    try:
        with wave.open(io.BytesIO(data), "rb") as reader:
            if (reader.getframerate(), reader.getsampwidth(), reader.getnchannels()) != (16000, 2, 1):
                raise ValueError("Record a 16 kHz, 16-bit, mono WAV.")
            frames = reader.getnframes()
            duration = frames / 16000
            if not 0.2 <= duration <= MAX_SECONDS:
                raise ValueError("Record an answer between 0.2 and 120 seconds.")
            if len(reader.readframes(frames)) != frames * 2:
                raise ValueError("The WAV recording is incomplete.")
            return duration
    except (wave.Error, EOFError, OSError) as exc:
        raise ValueError("That recording is not a valid WAV.") from exc

def speaking_stats(transcript, duration=None):
    """Count words and filler phrases without using an AI model."""
    tokens = [word.lower() for word in TOKEN.findall(transcript)]
    counts = {}
    i = 0
    # Walk the words once; match longer filler phrases before single words.
    patterns = [(f, f.split()) for f in FILLERS]
    while i < len(tokens):
        match = next(((f, parts) for f, parts in patterns if tokens[i:i + len(parts)] == parts), None)
        if match:
            label, parts = match
            counts[label] = counts.get(label, 0) + 1
            i += len(parts)
        else:
            i += 1
    return {
        "words": len(tokens),
        "seconds": round(duration, 1) if duration is not None and duration > 0 else None,
        "words_per_minute": round(len(tokens) * 60 / duration) if duration is not None and duration > 0 else None,
        "fillers": counts,
        "filler_count": sum(counts.values()),
    }

def _get_sdk(sdk=None):
    if sdk is not None:
        return sdk
    try:
        import azure.cognitiveservices.speech as speechsdk
        return speechsdk
    except ImportError as exc:
        raise RuntimeError("Azure Speech SDK is not installed. See README.") from exc

def _speech_config(settings, sdk):
    cfg = sdk.SpeechConfig(subscription=settings.speech_key, region=settings.region)
    cfg.speech_recognition_language = "en-IN"
    return cfg

def speak(question, voice, settings, sdk=None):
    """Explicitly requested synthesis; return MP3 bytes, not a played sound."""
    if voice not in VOICES.values():
        raise ValueError("Choose one of the listed coaching voices.")
    sdk = _get_sdk(sdk)
    cfg = _speech_config(settings, sdk)
    cfg.speech_synthesis_voice_name = voice
    cfg.set_speech_synthesis_output_format(sdk.SpeechSynthesisOutputFormat.Audio16Khz32KBitRateMonoMp3)
    speaker = sdk.SpeechSynthesizer(speech_config=cfg, audio_config=None)
    result = speaker.speak_text_async(question).get()
    if result.reason != sdk.ResultReason.SynthesizingAudioCompleted or not result.audio_data:
        raise RuntimeError("Speech synthesis did not complete. Check your Speech setup.")
    return bytes(result.audio_data)

def transcribe_wav(data, settings, sdk=None):
    """Recognize a complete recording, including pauses, using Speech SDK events."""
    duration = check_wav(data)
    sdk = _get_sdk(sdk)
    cfg = _speech_config(settings, sdk)
    sentences = []
    finished = threading.Event()
    failed = []
    lock = threading.Lock()

    def recognized(event):
        if event.result.reason == sdk.ResultReason.RecognizedSpeech:
            text = (event.result.text or "").strip()
            if text:
                with lock:
                    sentences.append(text)

    def canceled(event):
        if getattr(event, "reason", None) != sdk.CancellationReason.EndOfStream:
            failed.append(True)
        finished.set()

    def stopped(_event):
        finished.set()

    # The SDK needs a file path. TemporaryDirectory removes our own WAV on exit.
    with tempfile.TemporaryDirectory(prefix="voice-coach-") as folder:
        path = Path(folder) / "answer.wav"
        path.write_bytes(data)
        audio = sdk.audio.AudioConfig(filename=str(path))
        recognizer = sdk.SpeechRecognizer(speech_config=cfg, audio_config=audio)
        recognizer.recognized.connect(recognized)
        recognizer.canceled.connect(canceled)
        recognizer.session_stopped.connect(stopped)
        recognizer.start_continuous_recognition_async().get()
        try:
            # No recognize_once: it would stop at the candidate's first pause.
            if not finished.wait(timeout=duration + 35):
                raise RuntimeError("Recognition timed out. Please try a shorter answer.")
            if failed:
                raise RuntimeError("Speech recognition was interrupted. Please check Speech setup.")
        finally:
            recognizer.stop_continuous_recognition_async().get()
            # Explicitly release the native SDK file handle before Windows cleanup.
            del recognizer
            del audio
    with lock:
        transcript = " ".join(sentences)
    if not transcript:
        raise ValueError("No speech was recognized. Try another recording or the typing mode.")
    return transcript, duration
