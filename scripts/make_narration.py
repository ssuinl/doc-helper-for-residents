"""영상 내레이션 만들기: data/narration/script.txt를 한 줄씩 읽어 01.wav, 02.wav … 로 저장.

저장소 루트에서:
  .venv\\Scripts\\python.exe scripts\\make_narration.py                       # 대본 전체(이미 있는 파일은 건너뜀)
  .venv\\Scripts\\python.exe scripts\\make_narration.py --voice Serena --force
  .venv\\Scripts\\python.exe scripts\\make_narration.py --sample "문장" --voices Cherry Serena Ethan   # 목소리 견본

- 호출: dashscope SDK MultiModalConversation.call. 모델명은 backend/models.json의 "tts".
- 키는 .env의 QWEN_API_KEY. 주소는 QWEN_BASE_URL의 /compatible-mode/v1을 /api/v1로 바꿔 씀.
- 응답의 오디오 주소는 24시간 뒤 만료되므로 받자마자 내려받아 저장함.
- 필요한 패키지: pip install dashscope (서비스에는 필요 없어 requirements에는 넣지 않음)
"""
import argparse
import json
import os
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "narration"


def synthesize(text: str, voice: str, language: str, path: Path) -> None:
    import dashscope

    res = dashscope.MultiModalConversation.call(
        model=json.loads((ROOT / "backend" / "models.json").read_text(encoding="utf-8"))["tts"],
        api_key=os.environ["QWEN_API_KEY"], text=text, voice=voice, language_type=language)
    if getattr(res, "status_code", 200) != 200:
        raise RuntimeError(f"TTS 실패: {getattr(res, 'code', '')} {getattr(res, 'message', '')}")
    url = res.output.audio["url"] if isinstance(res.output.audio, dict) else res.output.audio.url
    req = urllib.request.Request(url, headers={"User-Agent": "python-urllib"})
    with urllib.request.urlopen(req, timeout=60) as r:  # 주소가 만료되기 전에 바로 저장
        path.write_bytes(r.read())
    print(f"저장: {path} ({path.stat().st_size:,}바이트)", flush=True)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--voice", default="Cherry")
    ap.add_argument("--language", default="Korean", help="language_type (Korean, English, Auto 등)")
    ap.add_argument("--force", action="store_true", help="이미 있는 파일도 다시 만듦")
    ap.add_argument("--sample", help="대본 대신 이 한 문장만 만듦(목소리 견본)")
    ap.add_argument("--voices", nargs="+", help="--sample과 함께: 견본을 만들 목소리들")
    args = ap.parse_args()

    from dotenv import load_dotenv
    import dashscope

    load_dotenv(ROOT / ".env")
    base = (os.environ.get("QWEN_BASE_URL") or "").rstrip("/")
    if not os.environ.get("QWEN_API_KEY") or not base:
        sys.exit(".env에 QWEN_API_KEY, QWEN_BASE_URL이 없음")
    dashscope.base_http_api_url = base.replace("/compatible-mode/v1", "/api/v1")
    OUT.mkdir(parents=True, exist_ok=True)

    if args.sample:
        for voice in args.voices or [args.voice]:
            synthesize(args.sample, voice, args.language, OUT / f"sample_{voice}.wav")
        return
    script = OUT / "script.txt"
    if not script.exists():
        sys.exit(f"대본이 없음: {script}")
    lines = [line.strip() for line in script.read_text(encoding="utf-8-sig").splitlines() if line.strip()]
    for i, line in enumerate(lines, 1):
        path = OUT / f"{i:02d}.wav"
        if path.exists() and not args.force:
            print(f"건너뜀(이미 있음): {path.name}")
            continue
        synthesize(line, args.voice, args.language, path)


if __name__ == "__main__":
    main()
