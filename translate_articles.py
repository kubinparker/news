#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Batch translate Vietnamese article files into Japanese and English.
Input directory: vi_articles
Output directories: jp_articles, en_articles
"""

import os
import time
from typing import List
from googletrans import Translator

VI_DIR = "vi_articles"
JP_DIR = "jp_articles"
EN_DIR = "en_articles"

RETRY = 3
SLEEP_BETWEEN = 1.2
CHUNK_SIZE = 4500  # google translate length safety

translator = Translator()


def read_file(path: str) -> str:
    with open(path, 'r', encoding='utf-8') as f:
        return f.read()


def chunk_text(text: str, size: int = CHUNK_SIZE) -> List[str]:
    text = text.strip()
    if len(text) <= size:
        return [text]
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        chunks.append(text[start:end])
        start = end
    return chunks


def safe_translate(text: str, src: str, dest: str) -> str:
    for attempt in range(1, RETRY + 1):
        try:
            # handle long text by chunking
            parts = []
            for c in chunk_text(text):
                parts.append(translator.translate(c, src=src, dest=dest).text)
                time.sleep(0.4)  # be polite
            return "".join(parts)
        except Exception as e:
            if attempt == RETRY:
                print(f"[WARN] Translate failed after {RETRY} attempts: {e}")
                return text  # fallback original
            time.sleep(1.5 * attempt)
    return text


def process_file(filename: str):
    vi_path = os.path.join(VI_DIR, filename)
    base, _ = os.path.splitext(filename)
    vi_content = read_file(vi_path)

    print(f"→ Translating '{filename}'")

    ja_text = safe_translate(vi_content, 'vi', 'ja')
    en_text = safe_translate(vi_content, 'vi', 'en')

    os.makedirs(JP_DIR, exist_ok=True)
    os.makedirs(EN_DIR, exist_ok=True)

    jp_out = os.path.join(JP_DIR, f"{base}_ja.txt")
    en_out = os.path.join(EN_DIR, f"{base}_en.txt")

    with open(jp_out, 'w', encoding='utf-8') as f:
        f.write(ja_text)
    with open(en_out, 'w', encoding='utf-8') as f:
        f.write(en_text)

    print(f"   ✔ Saved: {jp_out} | {en_out}")


def main():
    if not os.path.isdir(VI_DIR):
        print(f"[ERROR] Input directory '{VI_DIR}' not found")
        return

    files = [f for f in os.listdir(VI_DIR) if f.endswith('.txt')]
    if not files:
        print("[INFO] No .txt files found in vi_articles")
        return

    print(f"Found {len(files)} file(s). Starting translation...")
    for f in files:
        process_file(f)
    print("\n✅ Completed all translations.")

if __name__ == '__main__':
    main()