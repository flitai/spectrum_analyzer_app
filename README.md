# spectrum_analyzer_app


* **采样与分帧**：以采样率 \$F\_s\$ 获取时域数据，按帧（长度 \$N\$）做短时FFT。
* **RBW 近似**：RBW ≈ \$(F\_s/N\_\text{FFT}) \times \text{ENBW}\$，ENBW 由窗函数决定（Hann/Hamming/Blackman/Rect）。
* **检测/平均**：支持 Sample、RMS平均、Max Hold、指数平滑（近似 **VBW**）。
* **显示**：显示单帧频谱（dBFS）与可选**瀑布图**；dBFS 做相对标尺（0 dBFS≈满幅正弦）。
* **信号源**：可混合噪声、CW、AM、FM、线性 Chirp、突发CW，表现逼真。

---

### A) 交互应用（推荐）：Streamlit 版（含瀑布图）

spectrum_analyzer_app.py

### 运行方法（macOS / Windows / Linux）

```bash
# 1) 建议新建虚拟环境（略）
# 2) 安装依赖
pip install streamlit numpy matplotlib

# 3) 启动
streamlit run spectrum_analyzer_app.py
```

打开浏览器（默认 [http://localhost:8501](http://localhost:8501) ）即可看到「实时频谱」和「瀑布图」。侧边栏可调：

* 采样率 Fs、FFT 大小（影响 **RBW**）
* 窗函数（Hann/Hamming/Blackman/Rect）
* 检测/平均模式：Sample / Max Hold / Average(RMS) / Exponential(VBW)
* **VBW（指数平滑带宽）**、刷新率
* 信号源开关与参数（噪声、CW、AM、FM、Chirp、突发）

> 标题会显示估算的 **RBW**，便于对照真实频谱仪的设置理解。

---

### B) 最小依赖：纯 Matplotlib 动画版

若不想装 Streamlit，也可跑一个最小实时谱线动画：

realtime_spectrum_matplotlib.py

```bash
pip install numpy matplotlib
python realtime_spectrum_matplotlib.py
```

---

## 和真实频谱仪的对应关系

* **RBW（分辨率带宽）**：本模拟用 `Fs/NFFT × ENBW` 近似（ENBW 取决于窗函数），NFFT 越大→RBW 越窄→能分开更近的谱线，但刷新更慢。
* **VBW（视频带宽）**：用**指数平滑**（EMA）实现，相当于“视频滤波/包络平滑”，可减小曲线抖动。
* **Detector（检测器）**：

  * *Sample*：原样显示单帧。
  * *Max Hold*：保留各频点历史最大值，便于抓峰。
  * *Average (RMS)*：简单多帧平均。
  * *Exponential (VBW)*：指数平均，拟合视频带宽。
* **幅度单位**：采用 **dBFS** 相对标尺，方便仿真（无需绝对校准到 dBm）。若你需要 dBm，我们可以再加上50Ω前端、电平校准参数。
* **瀑布图**：纵轴为时间帧，能直观看到随时间变化的频谱（如 Chirp 扫频轨迹、突发信号等）。

---

## 待实现：

1. **检波模式**：正峰值/负峰值/采样/准峰值（QP）；
2. **触发**与**零跨度**（Zero-Span）时域包络监视；
3. **中频带宽（IFBW）**与扫速的约束关系（Sweep Time 计算）；
4. **dBm 校准**：加入ADC满量程、电压参考、前端增益与 50Ω 参考阻抗；
5. **多迹线**与 **Marker/Delta** 测量工具。

