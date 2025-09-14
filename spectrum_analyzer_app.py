# -*- coding: utf-8 -*-
"""
Real‑Time Spectrum Analyzer (Simulator)

Run:
  pip install streamlit numpy matplotlib
  streamlit run spectrum_analyzer_app.py
"""
import numpy as np
import streamlit as st
import time
from math import pi

st.set_page_config(page_title="Real‑Time Spectrum Analyzer (Sim)", layout="wide")

def dbfs(x):
    with np.errstate(divide="ignore"):
        return 10.0 * np.log10(np.maximum(x, 1e-30))

def enbw(window):
    N = len(window)
    return (np.sum(window**2) / (np.sum(window)**2)) * N

def make_window(kind, N):
    if kind == "Hann":
        return np.hanning(N)
    elif kind == "Hamming":
        return np.hamming(N)
    elif kind == "Blackman":
        return np.blackman(N)
    else:
        return np.ones(N)

def ema_update(prev, new, alpha):
    if prev is None:
        return new.copy()
    return alpha * new + (1.0 - alpha) * prev

class SignalGen:
    def __init__(self, Fs, block_len):
        self.Fs = Fs
        self.block_len = block_len
        self.time = 0.0
        self.phase_cw = 0.0
        self.phase_fm = 0.0
        self.phase_am = 0.0
        self.phase_burst = 0.0
        self.phase_chirp = 0.0

    def next_block(self, cfg):
        N = self.block_len
        t = (np.arange(N) / self.Fs) + self.time
        x = np.zeros(N, dtype=np.float64)

        if cfg["enable_noise"]:
            sigma = np.sqrt(10 ** (cfg["noise_power_dbfs"] / 10.0))
            x += np.random.normal(0.0, sigma, N)

        if cfg["enable_cw"]:
            f = cfg["cw_freq"]
            a = 10 ** (cfg["cw_amp_dbfs"] / 20.0)
            x += a * np.sin(2 * pi * f * t + self.phase_cw)

        if cfg["enable_am"]:
            fc = cfg["am_fc"]
            fm = cfg["am_fm"]
            m = np.clip(cfg["am_index"], 0.0, 1.0)
            a = 10 ** (cfg["am_amp_dbfs"] / 20.0)
            x += a * (1 + m * np.sin(2 * pi * fm * t)) * np.sin(2 * pi * fc * t + self.phase_am)

        if cfg["enable_fm"]:
            fc = cfg["fm_fc"]
            fm = cfg["fm_fm"]
            beta = cfg["fm_beta"]
            a = 10 ** (cfg["fm_amp_dbfs"] / 20.0)
            phi = 2 * pi * (fc * t + (beta * np.sin(2 * pi * fm * t) / (2 * pi)))
            x += a * np.sin(phi + self.phase_fm)

        if cfg["enable_chirp"]:
            f0 = cfg["chirp_f0"]
            f1 = cfg["chirp_f1"]
            dur = cfg["chirp_dur"]
            a = 10 ** (cfg["chirp_amp_dbfs"] / 20.0)
            k = (f1 - f0) / max(dur, 1e-12)
            t_rel = (t - np.floor(self.time / dur) * dur)
            phi = 2 * pi * (f0 * t_rel + 0.5 * k * (t_rel**2))
            x += a * np.sin(phi + self.phase_chirp)

        if cfg["enable_burst"]:
            f = cfg["burst_fc"]
            a = 10 ** (cfg["burst_amp_dbfs"] / 20.0)
            period = cfg["burst_period"]
            duty = np.clip(cfg["burst_duty"], 0.0, 1.0)
            gate = (((t % period) / period) < duty).astype(np.float64)
            x += gate * a * np.sin(2 * pi * f * t + self.phase_burst)

        self.time += N / self.Fs
        return x

def spectrum_block(x, window, nfft, Fs):
    N = len(x)
    w = make_window(window, N)
    xw = x * w
    X = np.fft.rfft(xw, n=nfft)
    cg = np.sum(w) / N
    X = X / (cg * N)
    P = (np.abs(X) ** 2)
    freqs = np.fft.rfftfreq(nfft, d=1.0 / Fs)
    return freqs, P

# Sidebar
st.sidebar.title("配置")
Fs = st.sidebar.number_input("采样率 Fs (Hz)", min_value=10000, max_value=10000000, value=1000000, step=10000)
nfft = st.sidebar.selectbox("FFT大小 (RBW 近似由 Fs/NFFT 决定)", options=[1024, 2048, 4096, 8192, 16384], index=2)
block_len = nfft
window_kind = st.sidebar.selectbox("窗函数", options=["Hann", "Hamming", "Blackman", "Rect"])
avg_kind = st.sidebar.selectbox("检测器/平均", options=["Sample", "Max Hold", "Average (RMS)", "Exponential (VBW)"])
vbw_hz = st.sidebar.number_input("VBW (Hz, 仅Exponential)", min_value=1, max_value=200000, value=10000, step=1000)
refresh_hz = st.sidebar.slider("刷新率 (Hz)", min_value=1, max_value=30, value=10)
waterfall = st.sidebar.checkbox("显示瀑布图", value=True)
hold_reset = st.sidebar.button("清除 Max Hold")

st.sidebar.markdown("---")
st.sidebar.subheader("信号源")
enable_noise = st.sidebar.checkbox("加性白噪声", value=True)
noise_power_dbfs = st.sidebar.slider("噪声功率 (dBFS/Hz 转换已折算到每bin)", min_value=-160, max_value=-60, value=-120)

col1, col2 = st.sidebar.columns(2)
with col1:
    enable_cw = st.checkbox("CW", value=True)
    cw_freq = st.number_input("CW 频率 (Hz)", min_value=0, max_value=4000000, value=100000, step=1000)
    cw_amp_dbfs = st.slider("CW 幅度 (dBFS)", min_value=-120, max_value=0, value=-20)
with col2:
    enable_am = st.checkbox("AM", value=True)
    am_fc = st.number_input("AM 载波 (Hz)", min_value=0, max_value=4000000, value=300000, step=1000)
    am_fm = st.number_input("AM 调制 (Hz)", min_value=1, max_value=100000, value=1000, step=100)
    am_index = st.slider("AM 调制度 m", min_value=0.0, max_value=1.0, value=0.5, step=0.05)
    am_amp_dbfs = st.slider("AM 幅度 (dBFS)", min_value=-120, max_value=0, value=-30)

col3, col4 = st.sidebar.columns(2)
with col3:
    enable_fm = st.checkbox("FM", value=True)
    fm_fc = st.number_input("FM 载波 (Hz)", min_value=0, max_value=4000000, value=500000, step=1000)
    fm_fm = st.number_input("FM 调制 (Hz)", min_value=1, max_value=100000, value=2000, step=100)
    fm_beta = st.slider("FM 调频指数 β", min_value=0.0, max_value=10.0, value=2.0, step=0.1)
    fm_amp_dbfs = st.slider("FM 幅度 (dBFS)", min_value=-120, max_value=0, value=-35)
with col4:
    enable_chirp = st.checkbox("Chirp", value=True)
    chirp_f0 = st.number_input("Chirp f0 (Hz)", min_value=0, max_value=4000000, value=50000, step=1000)
    chirp_f1 = st.number_input("Chirp f1 (Hz)", min_value=0, max_value=4000000, value=900000, step=1000)
    chirp_dur = st.number_input("Chirp 时长 (s)", min_value=0.01, max_value=10.0, value=2.0, step=0.01)
    chirp_amp_dbfs = st.slider("Chirp 幅度 (dBFS)", min_value=-120, max_value=0, value=-40)

col5, col6 = st.sidebar.columns(2)
with col5:
    enable_burst = st.checkbox("突发 CW", value=False)
    burst_fc = st.number_input("突发载波 (Hz)", min_value=0, max_value=4000000, value=700000, step=1000)
with col6:
    burst_period = st.number_input("突发周期 (s)", min_value=0.01, max_value=5.0, value=0.5, step=0.01)
    burst_duty = st.slider("占空比", min_value=0.0, max_value=1.0, value=0.2, step=0.01)
burst_amp_dbfs = st.sidebar.slider("突发幅度 (dBFS)", min_value=-120, max_value=0, value=-25)

win = make_window(window_kind, nfft)
enbw_bins = enbw(win)
rbw_hz = (Fs / nfft) * enbw_bins

if avg_kind == "Exponential (VBW)":
    alpha = 1.0 - np.exp(-2.0 * np.pi * vbw_hz / max(refresh_hz, 1e-6))
else:
    alpha = None

if "gen" not in st.session_state or st.session_state.get("Fs") != Fs or st.session_state.get("N") != nfft:
    st.session_state["gen"] = SignalGen(Fs, nfft)
    st.session_state["Fs"] = Fs
    st.session_state["N"] = nfft
    st.session_state["avg_spec"] = None
    st.session_state["max_hold"] = None
    st.session_state["water"] = None

if hold_reset:
    st.session_state["max_hold"] = None

gen = st.session_state["gen"]

cfg = dict(
    enable_noise=enable_noise,
    noise_power_dbfs=noise_power_dbfs / 10.0 / (Fs / nfft),
    enable_cw=enable_cw,
    cw_freq=cw_freq,
    cw_amp_dbfs=cw_amp_dbfs,
    enable_am=enable_am,
    am_fc=am_fc,
    am_fm=am_fm,
    am_index=am_index,
    am_amp_dbfs=am_amp_dbfs,
    enable_fm=enable_fm,
    fm_fc=fm_fc,
    fm_fm=fm_fm,
    fm_beta=fm_beta,
    fm_amp_dbfs=fm_amp_dbfs,
    enable_chirp=enable_chirp,
    chirp_f0=chirp_f0,
    chirp_f1=chirp_f1,
    chirp_dur=chirp_dur,
    chirp_amp_dbfs=chirp_amp_dbfs,
    enable_burst=enable_burst,
    burst_fc=burst_fc,
    burst_period=burst_period,
    burst_duty=burst_duty,
    burst_amp_dbfs=burst_amp_dbfs,
)

st.title("实时频谱仪仿真 (Spectrum Analyzer Simulator)")
st.caption("RBW ≈ Fs/NFFT × ENBW；VBW ≈ 指数平滑；幅度单位为相对 dBFS（0 dBFS ≈ 满幅正弦）。")

spec_placeholder = st.empty()
water_placeholder = st.empty() if waterfall else None

iterations = int(refresh_hz * 3)

for _ in range(iterations):
    x = gen.next_block(cfg)
    freqs, P = spectrum_block(x, window_kind, nfft, Fs)

    if avg_kind == "Average (RMS)":
        st.session_state["avg_spec"] = ema_update(st.session_state["avg_spec"], P, alpha=1.0/8.0)
        P_used = st.session_state["avg_spec"]
    elif avg_kind == "Exponential (VBW)":
        st.session_state["avg_spec"] = ema_update(st.session_state["avg_spec"], P, alpha=alpha)
        P_used = st.session_state["avg_spec"]
    else:
        P_used = P

    if avg_kind == "Max Hold":
        if st.session_state["max_hold"] is None:
            st.session_state["max_hold"] = P.copy()
        else:
            st.session_state["max_hold"] = np.maximum(st.session_state["max_hold"], P)
        P_used = st.session_state["max_hold"]

    PdB = dbfs(P_used)

    import matplotlib.pyplot as plt

    fig1 = plt.figure(figsize=(10, 4))
    plt.plot(freqs, PdB)
    plt.xlabel("Frequency (Hz)")
    plt.ylabel("Amplitude (dBFS)")
    plt.title(f"Spectrum | Fs={Fs/1e6:.2f} MHz, NFFT={nfft}, RBW≈{rbw_hz:.0f} Hz ({window_kind})")
    plt.grid(True)
    spec_placeholder.pyplot(fig1, clear_figure=True)

    if waterfall:
        H = st.session_state["water"]
        row = PdB[None, :]
        if H is None:
            H = row
        else:
            H = np.concatenate([H, row], axis=0)
            if H.shape[0] > 200:
                H = H[-200:, :]
        st.session_state["water"] = H

        fig2 = plt.figure(figsize=(10, 4))
        extent = [freqs[0], freqs[-1], 0, H.shape[0]]
        plt.imshow(H, aspect='auto', origin='lower', extent=extent)
        plt.xlabel("Frequency (Hz)")
        plt.ylabel("Time (frames)")
        plt.title("Waterfall (dBFS)")
        plt.tight_layout()
        water_placeholder.pyplot(fig2, clear_figure=True)

    time.sleep(1.0 / max(refresh_hz, 1))
