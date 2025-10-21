#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Convert all .txt articles in language folders to MP3 audio using gTTS.
Folders: vi_articles / jp_articles / en_articles
Each will get a subfolder: audio/

Added features:
    --speed <float> : tăng tốc độ phát (tempo) hậu kỳ, ví dụ 1.25 hoặc 1.5
    --suffix-fast   : nếu đặt, file nhanh sẽ được lưu thêm *_fast.mp3 thay vì ghi đè
    --max-chars     : giới hạn ký tự mỗi file (mặc định 20000)

Implementation notes:
    gTTS không cung cấp tham số tốc độ trực tiếp ngoài slow=True/False.
    Để tăng tốc độ, dùng pydub thay đổi frame_rate (tempo approximation).
    Nếu ffmpeg chưa cài, sẽ bỏ qua tăng tốc và cảnh báo.
"""
import os
import argparse
from gtts import gTTS
from typing import Optional, List

try:
    from pydub import AudioSegment
    PYDUB_AVAILABLE = True
except Exception:
    PYDUB_AVAILABLE = False

def has_ffmpeg() -> bool:
    from shutil import which
    return which('ffmpeg') is not None

LANG_MAP = {
    'vi_articles': 'vi',  # Vietnamese
    'jp_articles': 'ja',  # Japanese
    'en_articles': 'en',  # English
}

# Edge TTS voice lists (subset). Adjust as needed.
EDGE_VOICES = {
    'vi': {
        'female': 'vi-VN-HoaiMyNeural',
        'male': 'vi-VN-NamMinhNeural'
    },
    'ja': {
        'female': 'ja-JP-NanamiNeural',
        'male': 'ja-JP-KeitaNeural'
    },
    'en': {
        # Prefer US variant for clarity
        'female': 'en-US-JennyNeural',
        'male': 'en-US-GuyNeural'
    }
}

try:
    import edge_tts
    EDGE_TTS_AVAILABLE = True
except Exception:
    EDGE_TTS_AVAILABLE = False

def list_txt(folder: str):
    return [f for f in os.listdir(folder) if f.endswith('.txt')]

def ensure_audio_dir(folder: str):
    audio_dir = os.path.join(folder, 'audio')
    os.makedirs(audio_dir, exist_ok=True)
    return audio_dir

def make_mp3(text: str, lang: str, out_path: str, slow: bool = False):
    tts = gTTS(text=text, lang=lang, slow=slow)
    tts.save(out_path)

async def make_mp3_edge(text: str, lang: str, out_path: str, voice: str):
    communicate = edge_tts.Communicate(text, voice)
    await communicate.save(out_path)

def speed_up(mp3_path: str, speed: float, suffix_fast: bool) -> Optional[str]:
    if speed <= 1.0:
        return None
    if not PYDUB_AVAILABLE or not has_ffmpeg():
        print(f"   [WARN] Skip speed {speed}x (pydub/ffmpeg unavailable)")
        return None
    try:
        original = AudioSegment.from_file(mp3_path, format='mp3')
        # Tempo approximation: increase frame_rate then reset to standard 44100
        new_frame_rate = int(original.frame_rate * speed)
        sped = original._spawn(original.raw_data, overrides={'frame_rate': new_frame_rate})
        # Resample back for compatibility
        sped = sped.set_frame_rate(original.frame_rate)
        out_fast = mp3_path if not suffix_fast else mp3_path.replace('.mp3', f'_fast.mp3')
        sped.export(out_fast, format='mp3', bitrate='192k')
        print(f"   ⚡ Speed applied {speed}x -> {out_fast}")
        return out_fast
    except Exception as e:
        print(f"   [WARN] Speed-up failed: {e}")
        return None

def read_text(path: str) -> str:
    with open(path, 'r', encoding='utf-8') as f:
        return f.read().strip()

def sanitize_base(name: str) -> str:
    base, _ = os.path.splitext(name)
    return base.replace(' ', '_')

def process_folder(folder: str, speed: float, suffix_fast: bool, max_chars: int, use_edge: bool, start_with_female: bool):
    if not os.path.isdir(folder):
        print(f"[SKIP] {folder} (not found)")
        return
    lang = LANG_MAP.get(folder)
    if not lang:
        print(f"[SKIP] {folder} (lang mapping missing)")
        return
    files = list_txt(folder)
    if not files:
        print(f"[INFO] No .txt files in {folder}")
        return
    audio_dir = ensure_audio_dir(folder)
    print(f"→ {folder}: {len(files)} file(s)")
    # Force single output file per article: ignore suffix_fast (always overwrite if speed>1)
    if speed > 1.0 and suffix_fast:
        suffix_fast = False  # disable secondary fast file creation
    # Determine alternating pattern
    use_female_first = start_with_female
    for idx, fname in enumerate(files):
        path = os.path.join(folder, fname)
        text = read_text(path)
        if len(text) > max_chars:
            text = text[:max_chars]
        base = sanitize_base(fname)
        out_mp3 = os.path.join(audio_dir, f"{base}.mp3")
        try:
            if use_edge and EDGE_TTS_AVAILABLE and lang in EDGE_VOICES:
                # Alternate female/male by index
                gender = 'female' if (use_female_first and idx % 2 == 0) or (not use_female_first and idx % 2 == 1) else 'male'
                voice = EDGE_VOICES[lang][gender]
                import asyncio
                asyncio.run(make_mp3_edge(text, lang, out_mp3, voice))
                print(f"   ✔ {out_mp3} (edge-tts voice={voice})")
            else:
                make_mp3(text, lang, out_mp3, slow=False)
                print(f"   ✔ {out_mp3} (gTTS)")
            if speed > 1.0:
                # Always overwrite original with sped-up audio (single file policy)
                speed_up(out_mp3, speed, False)
        except Exception as e:
            print(f"   ✖ Failed {fname}: {e}")

def parse_args():
    p = argparse.ArgumentParser(description='Batch text->MP3 conversion with optional speed-up and alternating voices.')
    p.add_argument('--speed', type=float, default=1.0, help='Playback speed factor (>1.0 to accelerate)')
    p.add_argument('--suffix-fast', action='store_true', help='Keep original and save accelerated as *_fast.mp3')
    p.add_argument('--max-chars', type=int, default=20000, help='Max characters per file to synthesize')
    p.add_argument('--edge-tts', action='store_true', help='Use Edge TTS voices instead of gTTS')
    p.add_argument('--female-first', action='store_true', help='Alternate voices starting with female (else male-first logic)')
    return p.parse_args()

def main():
    args = parse_args()
    speed = args.speed
    if speed < 1.0:
        print('[INFO] speed < 1.0; treating as 1.0 (no slow-down supported).')
        speed = 1.0
    print(f"[CONFIG] speed={speed} suffix_fast={args.suffix_fast} max_chars={args.max_chars}")
    if speed > 1.0 and (not PYDUB_AVAILABLE or not has_ffmpeg()):
        print('[WARN] Speed-up requested but pydub or ffmpeg missing. Install ffmpeg:')
        print('       macOS (Homebrew): brew install ffmpeg')
        print('       Or download static build: https://ffmpeg.org/download.html')
    if args.edge_tts and not EDGE_TTS_AVAILABLE:
        print('[WARN] edge-tts library not available; falling back to gTTS.')
    if args.edge_tts:
        print('[INFO] Using Edge TTS voices with alternating genders.')
    for folder in LANG_MAP.keys():
        process_folder(folder, speed, args.suffix_fast, args.max_chars, args.edge_tts, args.female_first)
    print("\n✅ Audio conversion completed.")

if __name__ == '__main__':
    main()