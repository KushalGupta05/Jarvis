"""Native Windows speech through Qt. No remote synthesis or temporary files."""

from PyQt6.QtTextToSpeech import QTextToSpeech


class TextToSpeech:
    def __init__(self, parent):
        self.engine = (
            QTextToSpeech("sapi", parent) if "sapi" in QTextToSpeech.availableEngines() else None
        )
        self.default = self.engine.voice() if self.engine else None

    def voices(self):
        return (
            {voice.name(): voice for voice in self.engine.availableVoices()} if self.engine else {}
        )

    def speak(self, text, voice):
        if self.engine is None:
            return
        self.stop()
        self.engine.setVoice(self.voices().get(voice, self.default))
        self.engine.say(text[:1200])

    def stop(self):
        if self.engine:
            self.engine.stop()
