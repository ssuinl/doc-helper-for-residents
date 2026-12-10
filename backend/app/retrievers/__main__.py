"""검색기 시험용 CLI.

backend 폴더에서:
  python -m app.retrievers "질문" --retriever both --corpus eval
"""
import argparse
import json
import sys

from . import get_retriever


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("query")
    ap.add_argument("--retriever", choices=["autorag", "base_rag", "both"], default="both")
    ap.add_argument("--corpus", choices=["eval", "demo"], default="eval")
    ap.add_argument("--doc-id")
    ap.add_argument("--json", action="store_true", help="결과 전체를 JSON으로 출력")
    ap.add_argument("--chars", type=int, default=80, help="text 미리보기 글자 수")
    args = ap.parse_args()

    names = ["autorag", "base_rag"] if args.retriever == "both" else [args.retriever]
    for name in names:
        docs = get_retriever(name, args.corpus).search(args.query, args.doc_id)
        if args.json:
            print(json.dumps({"retriever": name, "results": docs}, ensure_ascii=False, indent=2))
            continue
        print(f"[{name}] {args.query}")
        for i, d in enumerate(docs, 1):
            preview = d["text"].replace("\n", " ")[: args.chars]
            print(f"  {i}. {d['doc_id']:<28} {d['score']:.3f}  {preview}")


if __name__ == "__main__":
    main()
