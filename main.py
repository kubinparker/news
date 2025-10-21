#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pipeline orchestrator.

Steps:
  0. Cleanup existing .txt and .mp3 files (retain directory structure, keep backups folder).
  1. Run: .venv/bin/python clone_articles.py --pages 2 --limit 10 --fetch-bodies --debug
  2. Run: python3 format_content.py --apply
  3. Run: python3 translate_articles.py
  4. Run: python3 convert_to_audio.py (default options; can adjust speed or edge-tts via flags if needed)

Environment assumptions:
  - Virtual environment python path: .venv/bin/python (used for step 1 per request)
  - Other scripts run with system python3 (adjust if necessary).

Flags:
  --keep-backups  Preserve any existing vi_articles/_backup contents
  --edge-tts      Use edge-tts voices in audio conversion
  --speed <f>     Speed factor for convert_to_audio
  --suffix-fast   Keep original and produce *_fast.mp3 when speeding

Usage:
  python3 main.py
  python3 main.py --edge-tts --speed 1.25 --suffix-fast
"""
from __future__ import annotations
import argparse
import subprocess
import sys
from pathlib import Path
import os

ROOT = Path(__file__).parent
VI_DIR = ROOT / 'vi_articles'
JP_DIR = ROOT / 'jp_articles'
EN_DIR = ROOT / 'en_articles'

def run_cmd(cmd: list[str], label: str):
    print(f"\n[STEP] {label}")
    print(f"[CMD]  {' '.join(cmd)}")
    try:
        result = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        if result.stdout:
            print(result.stdout.strip())
        if result.stderr:
            print(result.stderr.strip())
        if result.returncode != 0:
            print(f"[ERROR] Step '{label}' failed with code {result.returncode}")
            sys.exit(result.returncode)
    except FileNotFoundError:
        print(f"[ERROR] Command not found: {cmd[0]}")
        sys.exit(127)

def cleanup(keep_backups: bool):
    print("[STEP] 0 - Cleanup old .txt / .mp3 files")
    targets = [VI_DIR, JP_DIR, EN_DIR]
    removed_files = 0
    for folder in targets:
        if not folder.exists():
            continue
        for path in folder.rglob('*'):
            if path.is_file():
                if 'audio' in path.parts and path.suffix.lower() == '.mp3':
                    path.unlink(missing_ok=True)
                    removed_files += 1
                elif path.suffix.lower() == '.txt':
                    # Skip backup area if keep_backups
                    if keep_backups and '_backup' in path.parts:
                        continue
                    path.unlink(missing_ok=True)
                    removed_files += 1
    print(f"[CLEANUP] Removed {removed_files} file(s).")

def main():
    parser = argparse.ArgumentParser(description='Run end-to-end scraping, formatting, translation, audio pipeline.')
    parser.add_argument('--keep-backups', action='store_true', help='Keep vi_articles/_backup .txt files')
    parser.add_argument('--edge-tts', action='store_true', help='Use edge-tts voices for audio')
    parser.add_argument('--speed', type=float, default=1.0, help='Speed factor for audio conversion (>1.0)')
    parser.add_argument('--suffix-fast', action='store_true', help='Store accelerated audio as *_fast.mp3')
    args = parser.parse_args()

    cleanup(args.keep_backups)

    # Step 1: clone_articles
    clone_python = str(ROOT / '.venv' / 'bin' / 'python')
    if not Path(clone_python).exists():
        print('[WARN] .venv/bin/python not found; falling back to system python3 for clone_articles.')
        clone_python = 'python3'
    run_cmd([clone_python, 'clone_articles.py', '--pages', '2', '--limit', '5', '--fetch-bodies', '--debug'], '1 - Clone Articles')

    # Use same python (venv) for subsequent steps to ensure dependencies
    py = clone_python if clone_python != 'python3' else 'python3'

    # Step 2: format_content
    run_cmd([py, 'format_content.py', '--apply'], '2 - Format Content')

    # Step 3: translate_articles
    run_cmd([py, 'translate_articles.py'], '3 - Translate Articles')

    # Step 4: convert_to_audio
    audio_cmd = [py, 'convert_to_audio.py']
    if args.edge_tts:
        audio_cmd.append('--edge-tts')
        # Choose female-first for variety
        audio_cmd.append('--female-first')
    if args.speed and args.speed > 1.0:
        audio_cmd.extend(['--speed', str(args.speed)])
        if args.suffix_fast:
            audio_cmd.append('--suffix-fast')
    run_cmd(audio_cmd, '4 - Convert To Audio')

    print("\n✅ Pipeline completed successfully.")

if __name__ == '__main__':
    main()
