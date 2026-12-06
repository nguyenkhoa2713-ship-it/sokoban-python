"""Âm thanh tổng hợp bằng code (không cần file âm thanh). Lỗi mixer -> im lặng, game vẫn chạy."""
import array
import math

RATE = 44100


def _tone(freq, dur, vol=0.4, decay=6.0, wave="sine", slide=0.0):
    n = int(RATE * dur)
    out = array.array("h")
    phase = 0.0
    for i in range(n):
        t = i / RATE
        f = freq + slide * t
        phase += 2 * math.pi * f / RATE
        s = math.sin(phase)
        if wave == "square":
            s = 1.0 if s >= 0 else -1.0
            s *= 0.5
        env = math.exp(-decay * t / dur) * min(1.0, i / 80)
        out.append(int(max(-1, min(1, s * env * vol)) * 32767))
    return out


def _seq(notes):
    out = array.array("h")
    for n in notes:
        out.extend(_tone(*n[:2], **(n[2] if len(n) > 2 else {})))
    return out


def _music():
    """Vòng arpeggio ngũ cung ~ 9 giây, âm lượng nhỏ."""
    scale = [261.63, 293.66, 329.63, 392.0, 440.0, 523.25]
    pattern = [0, 2, 4, 2, 3, 5, 4, 2, 0, 3, 2, 1, 0, 2, 3, 1]
    out = array.array("h")
    for k in pattern:
        out.extend(_tone(scale[k] / 2, 0.56, vol=0.5, decay=3.0))
    return out


class Audio:
    def __init__(self, pygame):
        self.pg = pygame
        self.ok = False
        self.muted = False
        self.sounds = {}
        self.music = None
        self.music_ch = None
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(RATE, -16, 1, 512)
            mk = lambda arr, vol=1.0: self._make(arr, vol)  # noqa: E731
            self.sounds = {
                "move": mk(_tone(180, 0.035, 0.25, 8, "square"), 0.35),
                "push": mk(_tone(95, 0.11, 0.7, 5, "sine", slide=-120), 0.9),
                "undo": mk(_tone(420, 0.09, 0.4, 5, "sine", slide=-1500), 0.6),
                "click": mk(_tone(660, 0.05, 0.4, 7), 0.5),
                "place": mk(_seq([(523, 0.07, dict(vol=0.35, decay=4)), (784, 0.11, dict(vol=0.35, decay=4))]), 0.6),
                "win": mk(_seq([(523, 0.13), (659, 0.13), (784, 0.13), (1047, 0.35, dict(decay=3))]), 0.8),
                "lose": mk(_seq([(392, 0.18), (330, 0.18), (262, 0.4, dict(decay=3))]), 0.7),
            }
            self.music = self._make(_music(), 0.12)
            self.ok = True
        except Exception:      # không có thiết bị âm thanh, v.v.
            self.ok = False

    def _make(self, arr, vol):
        snd = self.pg.mixer.Sound(buffer=arr.tobytes())
        snd.set_volume(vol)
        return snd

    def play(self, name):
        if self.ok and not self.muted:
            try:
                self.sounds[name].play()
            except Exception:
                pass

    def start_music(self):
        if self.ok and not self.muted and self.music and self.music_ch is None:
            try:
                self.music_ch = self.music.play(loops=-1)
            except Exception:
                pass

    def toggle_mute(self):
        self.muted = not self.muted
        if self.ok:
            try:
                if self.muted:
                    self.pg.mixer.stop()
                    self.music_ch = None
                else:
                    self.start_music()
            except Exception:
                pass
        return self.muted
