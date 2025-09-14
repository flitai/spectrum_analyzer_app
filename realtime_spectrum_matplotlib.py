# -*- coding: utf-8 -*-
"""
Minimal real-time spectrum demo (matplotlib).

Run:
  pip install numpy matplotlib
  python realtime_spectrum_matplotlib.py
"""
import numpy as np
import matplotlib.pyplot as plt
import time
from math import pi

# Config
Fs = 1_000_000  # sample rate
NFFT = 4096     # FFT size (RBW ~ Fs/NFFT)
refresh_hz = 20
win = np.hanning(NFFT)
cg = win.sum()/NFFT

# Signals config
CW_FREQ = 100_000
CW_AMP = 10 ** (-20/20)  # -20 dBFS
FM_FC = 500_000
FM_FM = 2000
FM_BETA = 2.0
FM_AMP = 10 ** (-35/20)
NOISE_PSD = 10 ** (-120/10)  # relative

def dbfs(x):
    with np.errstate(divide="ignore"):
        return 10*np.log10(np.maximum(x, 1e-30))

def gen_block(t0, N):
    t = t0 + np.arange(N)/Fs
    x = np.zeros(N)
    # Noise
    sigma = np.sqrt(NOISE_PSD)
    x += np.random.normal(0.0, sigma, N)
    # CW
    x += CW_AMP*np.sin(2*pi*CW_FREQ*t)
    # FM
    phi = 2*pi*(FM_FC*t + (FM_BETA*np.sin(2*pi*FM_FM*t)/(2*pi)))
    x += FM_AMP*np.sin(phi)
    return x

fig = plt.figure(figsize=(10,4))
ax = plt.gca()
line, = ax.plot([], [])
ax.set_xlim(0, Fs/2)
ax.set_ylim(-180, 10)
ax.set_xlabel("Frequency (Hz)")
ax.set_ylabel("Amplitude (dBFS)")
ax.set_title(f"Spectrum | Fs={Fs/1e6:.2f} MHz, NFFT={NFFT}")
ax.grid(True)

t_abs = 0.0
freqs = np.fft.rfftfreq(NFFT, 1.0/Fs)

while True:
    x = gen_block(t_abs, NFFT)
    t_abs += NFFT/Fs
    X = np.fft.rfft(win*x, n=NFFT)
    X = X/(cg*NFFT)
    P = np.abs(X)**2
    line.set_data(freqs, dbfs(P))
    plt.pause(1.0/max(refresh_hz,1))
