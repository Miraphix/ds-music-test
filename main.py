#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""斯拉夫风格 MIDI 音乐：生成 .mid 文件并直接播放。

用法:
    python main.py             # 生成 slavic_dance.mid 并播放
    python main.py --no-play   # 只生成文件，不播放
    python main.py -f out.mid  # 指定输出文件名
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import mido
from mido import Message, MetaMessage, MidiFile, MidiTrack

# ---------------------------------------------------------------------------
# 音乐参数
# ---------------------------------------------------------------------------
BPM = 140
TICKS_PER_BEAT = 480
EIGHTH = TICKS_PER_BEAT // 2          # 八分音符的 tick 数（2/4 拍每小节 = 4 个八分）
DEFAULT_OUTPUT = "slavic_dance.mid"

# 音名 -> MIDI 编号
N = {
    "Bb2": 46, "A2": 45, "C3": 48, "D3": 50, "E3": 52, "F3": 53, "G3": 55, "A3": 57, "Bb3": 58,
    "C4": 60, "C#4": 61, "D4": 62, "E4": 64, "F4": 65, "G4": 67, "A4": 69, "Bb4": 70,
    "B4": 71, "C5": 72, "C#5": 73, "D5": 74, "E5": 76, "F5": 77, "G5": 79, "A5": 81,
    "Bb5": 82,
}

# D 和声小调音阶（用于三度平行副旋律的音级换算）
SCALE = ["D4", "E4", "F4", "G4", "A4", "Bb4", "C#5",
         "D5", "E5", "F5", "G5", "A5", "Bb5"]


def third_down(name: str) -> str:
    """取和声小调音阶内下方三度的音。"""
    idx = SCALE.index(name)
    return SCALE[idx - 3]


# 旋律：每个元素为 (音名, 八分音符数)，每小节 4 个八分（2/4 拍）
MELODY_A = [
    [("D5", 1), ("F5", 1), ("A5", 1), ("F5", 1)],   # 卡林卡式跳跃动机
    [("D5", 1), ("F5", 1), ("A5", 1), ("F5", 1)],
    [("G5", 1), ("F5", 1), ("E5", 1), ("D5", 1)],
    [("C#5", 1), ("D5", 1), ("E5", 1), ("D5", 1)],
    [("D5", 1), ("F5", 1), ("A5", 1), ("F5", 1)],
    [("A5", 1), ("G5", 1), ("F5", 1), ("E5", 1)],
    [("F5", 1), ("E5", 1), ("D5", 1), ("C#5", 1)],
    [("D5", 4)],                                    # 长音收束
]
MELODY_B = [
    [("F5", 1), ("A5", 1), ("A5", 1), ("G5", 1)],   # 副歌：更密集的上行跳跃
    [("F5", 1), ("E5", 1), ("D5", 1), ("C#5", 1)],
    [("D5", 1), ("F5", 1), ("F5", 1), ("E5", 1)],
    [("D5", 1), ("C#5", 1), ("D5", 1), ("E5", 1)],
    [("F5", 1), ("A5", 1), ("A5", 1), ("G5", 1)],
    [("F5", 1), ("E5", 1), ("D5", 1), ("C#5", 1)],
    [("D5", 1), ("D5", 1), ("C#5", 1), ("D5", 1)],
    [("D5", 4)],
]

# 和弦进行（每小节一个和弦）
CHORDS_A = ["Dm", "Dm", "Bb", "A", "Dm", "Dm", "Bb", "A"]
CHORDS_B = ["Dm", "Dm", "Bb", "A", "Dm", "Dm", "A", "Dm"]

# 拨弦琶音（每小节 4 个八分音符）
ARPEGGIO = {
    "Dm": ["D3", "F3", "A3", "F3"],
    "Bb": ["Bb2", "D3", "F3", "D3"],
    "A":  ["A2", "E3", "A3", "E3"],
}
BASS_ROOT = {"Dm": "D3", "Bb": "Bb2", "A": "A2"}   # 低音每小节弹两个四分根音

# 打击乐：每小节的 (音符, 八分位置, 力度)；位置 0-3
DRUM_PATTERN = [
    (36, 0, 88),   # 低音鼓
    (38, 1, 66),   # 小军鼓
    (36, 2, 88),
    (38, 3, 66),
    (54, 0, 40),   # 铃鼓
    (54, 2, 40),
]

# GM 音色
ACCORDION, VIOLIN, GUITAR, ACOUSTIC_BASS = 21, 40, 24, 32

# ---------------------------------------------------------------------------
# 事件生成辅助：以绝对 tick 为游标，自动转成 delta time
# ---------------------------------------------------------------------------
class Voice:
    """向一条轨道追加音符事件，维护 delta-time 游标。"""

    def __init__(self, track: MidiTrack):
        self.track = track
        # 上一条消息的绝对 tick：继承轨道上已有的进度，支持多次追加
        self.last = sum(m.time for m in track)

    def _emit(self, msg_type: str, *, tick: int, **kw) -> None:
        self.track.append(Message(msg_type, time=tick - self.last, **kw))
        self.last = tick

    def note(self, pitch: int, dur_eighths: int, vel: int, channel: int,
             gap: float = 0.12) -> None:
        """弹一个音符；gap 为音符尾部留白比例，制造拨弦/跳跃感。"""
        dur = int(dur_eighths * EIGHTH)
        on_tick = self.last
        off_tick = on_tick + int(dur * (1 - gap))
        end_tick = on_tick + dur
        self._emit("note_on", tick=on_tick, note=pitch, velocity=vel, channel=channel)
        self._emit("note_off", tick=off_tick, note=pitch, velocity=0, channel=channel)
        self.last = end_tick

    def rest(self, dur_eighths: int) -> None:
        self.last += int(dur_eighths * EIGHTH)

    def program(self, program: int, channel: int) -> None:
        """在轨道开头设置音色；轨道已有内容时跳过（避免负 delta time）。"""
        if not self.track:
            self._emit("program_change", tick=0, program=program, channel=channel)


def add_melody(track: MidiTrack, section, channel: int, program: int,
               vel: int, harmony: bool = False, intro_bars: int = 0) -> Voice:
    """写入一段旋律；harmony=True 时生成下方三度平行副旋律（小提琴音色）。

    返回 Voice 以便调用方继续追加音符（如尾声长音）。
    """
    v = Voice(track)
    v.program(program, channel)
    hv = None
    if harmony:
        hv = Voice(track)
        hv.program(VIOLIN, channel + 1)
    if intro_bars:
        v.rest(intro_bars * 4)  # 前奏休止
        if hv:
            hv.rest(intro_bars * 4)
    for bar in section:
        for name, dur in bar:
            pitch = N[name]
            v.note(pitch, dur, vel, channel)
            if hv:
                hv.note(N[third_down(name)], dur, int(vel * 0.72), channel + 1, gap=0.16)
    return v


def add_accompaniment(track: MidiTrack, chord_section, channel: int) -> None:
    """拨弦琶音伴奏。"""
    v = Voice(track)
    v.program(GUITAR, channel)
    for chord in chord_section:
        for name in ARPEGGIO[chord]:
            v.note(N[name], 1, 58, channel, gap=0.30)


def add_bass(track: MidiTrack, chord_section, channel: int) -> None:
    v = Voice(track)
    v.program(ACOUSTIC_BASS, channel)
    for chord in chord_section:
        root = N[BASS_ROOT[chord]]
        v.note(root, 2, 82, channel, gap=0.25)
        v.note(root - 12, 2, 74, channel, gap=0.25)  # 低八度，增加舞曲律动


def add_drums(track: MidiTrack, num_bars: int) -> None:
    v = Voice(track)
    ch = 9  # 打击乐通道
    v.program(0, ch)
    # 按八分位置分组，同一位置先全部 note_on 再全部 note_off，保证 delta 非负
    by_pos: dict[int, list[tuple[int, int]]] = {}
    for note, pos, vel in DRUM_PATTERN:
        by_pos.setdefault(pos, []).append((note, vel))
    for bar in range(num_bars):
        bar_start = bar * 4 * EIGHTH
        for pos in sorted(by_pos):
            base = bar_start + pos * EIGHTH
            off = base + int(EIGHTH * 0.95)
            for note, vel in by_pos[pos]:
                v._emit("note_on", tick=base, note=note, velocity=vel, channel=ch)
            for note, _ in by_pos[pos]:
                v._emit("note_off", tick=off, note=note, velocity=0, channel=ch)


# ---------------------------------------------------------------------------
# 乐曲结构
# ---------------------------------------------------------------------------
def build_midi() -> MidiFile:
    mid = MidiFile(ticks_per_beat=TICKS_PER_BEAT, type=1)

    # ---- 轨道 0：元数据 ----
    t0 = MidiTrack()
    t0.append(MetaMessage("track_name", name="Slavic Dance", time=0))
    t0.append(MetaMessage("time_signature", numerator=2, denominator=4, time=0))
    t0.append(MetaMessage("set_tempo", tempo=mido.bpm2tempo(BPM), time=0))
    t0.append(MetaMessage("end_of_track", time=0))
    mid.tracks.append(t0)

    # 结构：前奏 2 小节 + A + A' + B + B' + A 尾段 + 尾声 1 小节
    n_bars = 2 + 8 + 8 + 8 + 8 + 8 + 1

    # ---- 旋律 ----
    t_mel = MidiTrack()
    add_melody(t_mel, MELODY_A, 0, ACCORDION, 92, intro_bars=2)  # 前奏不奏旋律
    add_melody(t_mel, MELODY_A, 0, ACCORDION, 92, harmony=True)
    add_melody(t_mel, MELODY_B, 0, ACCORDION, 100)
    add_melody(t_mel, MELODY_B, 0, ACCORDION, 100, harmony=True)
    v_mel = add_melody(t_mel, MELODY_A, 0, ACCORDION, 96)
    v_mel.note(N["D5"], 4, 80, 0)  # 尾声长音收尾
    t_mel.append(MetaMessage("end_of_track", time=0))
    mid.tracks.append(t_mel)

    # ---- 伴奏与低音：前奏 2 小节用 Dm - A - Dm - Dm - ... 铺底 ----
    intro = ["Dm", "A"]
    chords_all = intro + CHORDS_A + CHORDS_A + CHORDS_B + CHORDS_B + CHORDS_A + ["Dm"]

    t_acc = MidiTrack()
    add_accompaniment(t_acc, chords_all, 2)
    t_acc.append(MetaMessage("end_of_track", time=0))
    mid.tracks.append(t_acc)

    t_bass = MidiTrack()
    add_bass(t_bass, chords_all, 3)
    t_bass.append(MetaMessage("end_of_track", time=0))
    mid.tracks.append(t_bass)

    # ---- 打击乐 ----
    t_drum = MidiTrack()
    add_drums(t_drum, n_bars)
    t_drum.append(MetaMessage("end_of_track", time=0))
    mid.tracks.append(t_drum)

    return mid


# ---------------------------------------------------------------------------
# 播放
# ---------------------------------------------------------------------------
def play_with_pygame(midi_path: Path, bpm: int) -> bool:
    """用 pygame.midi 实时合成播放（Windows 上为 Microsoft GS Wavetable Synth）。"""
    try:
        import pygame
        import pygame.midi
    except ImportError:
        return False

    try:
        pygame.midi.init()
        if pygame.midi.get_count() == 0:
            pygame.midi.quit()
            return False
        out_id = pygame.midi.get_default_output_id()
        if out_id < 0:
            pygame.midi.quit()
            return False
        out = pygame.midi.Output(out_id)
    except Exception:
        try:
            pygame.midi.quit()
        except Exception:
            pass
        return False

    mid = MidiFile(midi_path)
    events: list[tuple[int, Message | MetaMessage]] = []
    for track in mid.tracks:
        tick = 0
        for msg in track:
            tick += msg.time
            events.append((tick, msg))
    events.sort(key=lambda e: e[0])

    ticks_per_beat = mid.ticks_per_beat
    start = time.perf_counter()
    cur_bpm = bpm
    try:
        for abs_tick, msg in events:
            delay = start + abs_tick / ticks_per_beat * 60.0 / cur_bpm - time.perf_counter()
            if delay > 0:
                time.sleep(delay)
            if msg.type == "note_on" and msg.velocity > 0: # type: ignore
                out.note_on(msg.note, msg.velocity, msg.channel) # type: ignore
            elif msg.type == "note_off" or (msg.type == "note_on" and msg.velocity == 0): # type: ignore
                out.note_off(msg.note, 0, msg.channel) # type: ignore
            elif msg.type == "program_change": # type: ignore
                out.set_instrument(msg.program, msg.channel) # type: ignore
            elif msg.type == "set_tempo": # type: ignore
                cur_bpm = mido.tempo2bpm(msg.tempo) # type: ignore
            elif msg.type == "control_change": # type: ignore
                out.write_short(0xB0 | msg.channel, msg.control, msg.value) # type: ignore
        time.sleep(0.4)  # 收尾余韵
    finally:
        out.close()
        pygame.midi.quit()
    return True


def play_with_system(midi_path: Path) -> bool:
    """回退方案：交给操作系统默认 MIDI 播放器打开。"""
    try:
        if sys.platform == "win32":
            os_startfile(midi_path)
            return True
        if sys.platform == "darwin":
            import subprocess
            subprocess.Popen(["open", str(midi_path)])
            return True
        # Linux: 尝试常见播放器
        import shutil
        import subprocess
        for player in ("timidity", "fluidsynth", "aplaymidi"):
            if shutil.which(player):
                subprocess.Popen([player, str(midi_path)])
                return True
    except Exception:
        pass
    return False


def os_startfile(path: Path) -> None:
    """跨平台调用 os.startfile（仅 Windows）。"""
    import os
    os.startfile(str(path))  # type: ignore[attr-defined]


# ---------------------------------------------------------------------------
# 入口
# ---------------------------------------------------------------------------
def main() -> None:
    parser = argparse.ArgumentParser(description="斯拉夫风格 MIDI 生成与播放")
    parser.add_argument("-f", "--file", default=DEFAULT_OUTPUT, help="输出文件名")
    parser.add_argument("--no-play", action="store_true", help="只生成文件，不播放")
    args = parser.parse_args()

    out_path = Path(args.file)
    mid = build_midi()
    mid.save(str(out_path))
    total_ticks = max(
        (sum(m.time for m in t) for t in mid.tracks), default=0
    )
    duration = total_ticks / TICKS_PER_BEAT * 60.0 / BPM
    print(f"[OK] 已生成 MIDI 文件: {out_path}  (时长约 {duration:.1f}s)")

    if args.no_play:
        return

    print("[PLAY] 正在播放……")
    if play_with_pygame(out_path, BPM):
        print("[DONE] 播放结束")
    elif play_with_system(out_path):
        print("[DONE] 已调用系统默认播放器")
    else:
        print("[WARN] 未找到可用的 MIDI 播放设备，请手动打开: " + str(out_path))


if __name__ == "__main__":
    main()
