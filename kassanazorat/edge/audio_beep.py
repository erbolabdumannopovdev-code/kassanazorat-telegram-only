"""Scanner beep frequency detector (privacy-safe: no speech recorded or saved, only boolean beep signal)."""

from typing import Dict

import numpy as np


class ScannerBeepDetector:
    def __init__(
        self,
        enabled: bool = True,
        sample_rate: int = 16000,
        min_freq_hz: float = 2000.0,
        max_freq_hz: float = 4500.0,
        energy_ratio_threshold: float = 0.28,
    ):
        self.enabled = enabled
        self.sample_rate = sample_rate
        self.min_freq_hz = min_freq_hz
        self.max_freq_hz = max_freq_hz
        self.energy_ratio_threshold = energy_ratio_threshold

    def detect_beep(self, pcm_samples: np.ndarray) -> Dict[str, object]:
        if not self.enabled or pcm_samples is None or len(pcm_samples) < 64:
            return {"beep_detected": False, "peak_hz": 0.0, "enabled": self.enabled}

        mono = np.asarray(pcm_samples, dtype=np.float32)
        windowed = mono * np.hanning(len(mono))
        spectrum = np.abs(np.fft.rfft(windowed))
        freqs = np.fft.rfftfreq(len(windowed), d=1.0 / float(self.sample_rate))

        total_energy = float(np.sum(spectrum**2)) + 1e-9
        band_mask = (freqs >= self.min_freq_hz) & (freqs <= self.max_freq_hz)
        band_spectrum = spectrum[band_mask]
        if len(band_spectrum) == 0:
            return {"beep_detected": False, "peak_hz": 0.0, "enabled": True}

        band_energy = float(np.sum(band_spectrum**2))
        ratio = band_energy / total_energy
        peak_idx = int(np.argmax(band_spectrum))
        peak_hz = float(freqs[band_mask][peak_idx])

        return {
            "beep_detected": bool(ratio >= self.energy_ratio_threshold),
            "peak_hz": round(peak_hz, 1),
            "band_energy_ratio": round(ratio, 3),
            "enabled": True,
        }
