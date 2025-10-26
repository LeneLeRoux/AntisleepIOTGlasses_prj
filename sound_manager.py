import sys
from pathlib import Path
import settings

class SoundManager:
    def __init__(self, mode=None, file_path=None, volume=100):
        self.mode = mode or settings.SOUND_MODE
        self.file_path = Path(file_path or settings.SOUND_FILE_PATH)
        self.volume = volume  # placeholder; Windows doesn't change system volume

    def play(self):
        # Prefer a WAV/beep on Windows
        if sys.platform.startswith("win"):
            if self.mode == "beep":
                import winsound
                winsound.Beep(settings.BEEP_FREQ, settings.BEEP_MS)
            elif self.mode == "file":
                # Try playsound first; fall back to winsound for WAV
                try:
                    from playsound import playsound
                    playsound(str(self.file_path))
                except Exception:
                    import winsound
                    winsound.PlaySound(str(self.file_path), winsound.SND_FILENAME)
            else:
                import winsound
                winsound.MessageBeep()
        else:
            # Cross-platform fallback (mac/linux): requires playsound
            try:
                from playsound import playsound
                playsound(str(self.file_path))
            except Exception:
                print("\a")  # terminal bell

    def test_sound(self):
        print(f"Testing sound: mode={self.mode}, file={self.file_path}")
        self.play()

if __name__ == "__main__":
    SoundManager().test_sound()
