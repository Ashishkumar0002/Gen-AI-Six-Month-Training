import io
import unittest
import wave
from types import SimpleNamespace
from unittest.mock import Mock
from config import Settings
from speech import check_wav, speaking_stats, speak, transcribe_wav
from coach import AnswerFeedback, STAR, get_feedback, offline_feedback

def wav_bytes(seconds=1, rate=16000, channels=1, width=2):
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as handle:
        handle.setparams((channels, width, rate, 0, "NONE", "not compressed"))
        handle.writeframes(b"\0" * int(seconds * rate * channels * width))
    return buffer.getvalue()

class Event:
    def connect(self, callback):
        self.callback = callback
    def emit(self, value):
        self.callback(value)

class SpeechMock:
    ResultReason = SimpleNamespace(RecognizedSpeech="speech", SynthesizingAudioCompleted="audio")
    CancellationReason = SimpleNamespace(EndOfStream="done")
    SpeechSynthesisOutputFormat = SimpleNamespace(Audio16Khz32KBitRateMonoMp3="format")
    audio = SimpleNamespace(AudioConfig=lambda **kw: SimpleNamespace(**kw))
    class SpeechConfig:
        def __init__(self, **kwargs):
            pass
        def set_speech_synthesis_output_format(self, fmt):
            pass
    class SpeechSynthesizer:
        def __init__(self, **kwargs):
            pass
        def speak_text_async(self, question):
            return SimpleNamespace(get=lambda: SimpleNamespace(reason="audio", audio_data=b"mock-mp3"))
    class SpeechRecognizer:
        def __init__(self, **kwargs):
            self.recognized = Event()
            self.canceled = Event()
            self.session_stopped = Event()
        def start_continuous_recognition_async(self):
            def get():
                self.recognized.emit(SimpleNamespace(result=SimpleNamespace(reason="speech", text="First sentence.")))
                self.recognized.emit(SimpleNamespace(result=SimpleNamespace(reason="nonspeech", text="")))
                self.recognized.emit(SimpleNamespace(result=SimpleNamespace(reason="speech", text="Second sentence.")))
                self.session_stopped.emit(None)
            return SimpleNamespace(get=get)
        def stop_continuous_recognition_async(self):
            return SimpleNamespace(get=lambda: None)

SETTINGS = Settings("https://sample.openai.azure.com", "dummy", "sample", "eastus2", "dummy")

class VoiceCoachTests(unittest.TestCase):
    def test_wav_duration(self):
        self.assertEqual(check_wav(wav_bytes()), 1)

    def test_invalid_wav(self):
        for data in (b"not wav", wav_bytes(rate=8000), wav_bytes(channels=2), wav_bytes(width=1), wav_bytes(seconds=0.1)):
            with self.subTest(size=len(data)), self.assertRaises(ValueError):
                check_wav(data)

    def test_filler_boundaries(self):
        metrics = speaking_stats("Um, I mean, I built a project. You know, actually I checked.", 60)
        self.assertEqual(metrics["filler_count"], 4)
        self.assertEqual(metrics["fillers"]["i mean"], 1)
        self.assertEqual(metrics["words_per_minute"], metrics["words"])
        self.assertEqual(speaking_stats("Human", None)["filler_count"], 0)

    def test_no_fake_typed_pace(self):
        self.assertIsNone(speaking_stats("A typed answer.")["words_per_minute"])

    def test_offline_no_invented_claims(self):
        result = offline_feedback("Describe a project", "I built a small Python app.", speaking_stats("I built a small Python app."))
        self.assertIsInstance(result, AnswerFeedback)
        self.assertIn("I built a small Python app.", result.stronger_answer)
        self.assertFalse(result.star.result)

    def test_blank_feedback_rejected(self):
        with self.assertRaises(ValueError):
            offline_feedback("Question?", " ", speaking_stats(" "))

    def test_mock_speak(self):
        audio = speak("Question?", "en-IN-NeerjaNeural", SETTINGS, sdk=SpeechMock)
        self.assertEqual(audio, b"mock-mp3")

    def test_continuous_recognition_keeps_both_sentences(self):
        text, duration = transcribe_wav(wav_bytes(), SETTINGS, sdk=SpeechMock)
        self.assertEqual(text, "First sentence. Second sentence.")
        self.assertEqual(duration, 1)

    def test_foundry_structured_response_mock(self):
        fake_client = Mock()
        expected = AnswerFeedback(score=4, star=STAR(situation=False, task=True, action=True, result=False),
            strengths=["Specific action"], improvements=["Add real result"], stronger_answer="I tested a feature.",
            follow_up_question="What did your test show?")
        fake_client.responses.parse.return_value = SimpleNamespace(output_parsed=expected)
        self.assertEqual(get_feedback("Question?", "I tested a feature.", speaking_stats("I tested a feature."), SETTINGS, fake_client), expected)
        self.assertEqual(fake_client.responses.parse.call_count, 1)
        self.assertEqual(fake_client.responses.parse.call_args.kwargs["text_format"], AnswerFeedback)

if __name__ == "__main__":
    unittest.main()
