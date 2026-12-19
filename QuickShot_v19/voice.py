import io
import wave
import threading
import numpy as np

SAMPLE_RATE = 16000


class VoiceRecorder:
    def __init__(self, sample_rate: int = SAMPLE_RATE):
        self.sample_rate = sample_rate
        self.recording = False
        self._frames = []
        self._stream = None
        self._lock = threading.Lock()

    def start(self):
        import sounddevice as sd
        with self._lock:
            if self.recording:
                return
            self._frames = []
            self.recording = True

            def _cb(indata, frames, time_info, status):
                if self.recording:
                    self._frames.append(indata.copy())

            self._stream = sd.InputStream(
                samplerate=self.sample_rate, channels=1, dtype="int16", callback=_cb
            )
            self._stream.start()

    def stop_and_transcribe(self, language: str = "de-DE") -> tuple:
        with self._lock:
            if not self.recording:
                return False, ""
            self.recording = False
            stream = self._stream
            self._stream = None
            frames = list(self._frames)
            self._frames = []

        if stream is not None:
            try:
                stream.stop()
                stream.close()
            except Exception:
                pass

        if not frames:
            return False, "Keine Sprache erkannt."
        audio_np = np.concatenate(frames, axis=0)
        if audio_np.shape[0] < int(self.sample_rate * 0.25):
            return False, "Aufnahme zu kurz."

        wav_buf = io.BytesIO()
        with wave.open(wav_buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(self.sample_rate)
            wf.writeframes(audio_np.tobytes())
        wav_buf.seek(0)

        try:
            import speech_recognition as sr
            rec = sr.Recognizer()
            with sr.AudioFile(wav_buf) as src:
                audio_data = rec.record(src)
            return True, rec.recognize_google(audio_data, language=language).strip()
        except Exception:
            return False, "Sprache nicht verstanden."
