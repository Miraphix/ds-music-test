# 斯拉夫风格 MIDI 音乐

使用 [mido](https://mido.readthedocs.io/) 库编写的一首斯拉夫风格（俄罗斯民间舞曲）MIDI 乐曲，程序运行时生成 `.mid` 文件并直接播放。

## 音乐设计

- **风格**：斯拉夫民间舞曲（模仿《卡林卡》式的跳跃动机 + 霍帕克舞曲节奏）
- **调式**：D 和声小调（导音 C♯ 升高，带有典型的东欧民间色彩）
- **节拍/速度**：2/4 拍，140 BPM
- **曲式**：前奏 → A 段 → A' 段（加三度平行副旋律）→ B 段（副歌）→ B' 段 → A 尾段 → 尾声
- **配器**（MIDI 音色）：
  - 旋律：手风琴（Accordion，GM 21）
  - 和声副旋律：三度平行（小提琴音色，GM 40）
  - 伴奏：拨弦琶音（吉他音色，GM 24）
  - 低音：声学贝斯（GM 32）
  - 打击乐：低音鼓 + 小军鼓 + 铃鼓（GM 通道 9）

## 运行

```bash
pip install -r requirements.txt

python main.py            # 生成 slavic_dance.mid 并直接播放
python main.py --no-play  # 只生成文件，不播放
python main.py -f out.mid # 指定输出文件名
```

播放优先级：`pygame.midi` 实时合成播放（Windows 使用系统自带的 Microsoft GS Wavetable Synth）→ 失败时回退到操作系统默认 MIDI 播放器打开文件。

## 输出

程序在当前目录生成 `slavic_dance.mid`（Type 1 多轨 MIDI 文件），可用任意支持 MIDI 的播放器或 DAW 打开。
