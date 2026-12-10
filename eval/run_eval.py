"""평가 스크립트(명세서 3.2·3.3절, 8장). 화면·API와 독립 실행.

저장소 루트에서:
  .venv\\Scripts\\python.exe eval\\run_eval.py translate                 # 한국어가 아닌 질문을 1번만 번역해 저장
  .venv\\Scripts\\python.exe eval\\run_eval.py search base_rag           # 검색기 1종을 285행 실행
  .venv\\Scripts\\python.exe eval\\run_eval.py search autorag_translate  # 번역 검색기는 저장된 번역문 사용
  .venv\\Scripts\\python.exe eval\\run_eval.py sample                    # AutoRAG Agent 표본 32문항 추출(고정 시드)
  .venv\\Scripts\\python.exe eval\\run_eval.py agent                     # 표본을 AutoRAG Agent로 실행
  .venv\\Scripts\\python.exe eval\\run_eval.py score                     # 채점 → results.csv, summary.md

검색 결과는 eval/tmp_<검색기>.csv(qid, lang, retrieved_ids, scores, run_at)에 저장하고, score가 이를 채점함.
채점 규칙(3.2절): gold_doc에 |가 있으면 전부 상위 5개에 있어야 정답, alt_gold_doc은 하나라도 있으면 정답,
'답 없음'은 Recall에서 제외. rank는 정답이 충족되는 순위(여러 서류 문항은 마지막 정답 서류의 순위).
"""
import argparse
import csv
import json
import shutil
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

EVAL = Path(__file__).resolve().parent
ROOT = EVAL.parent
sys.path.insert(0, str(ROOT / "backend"))

RETRIEVERS = ["base_rag", "base_rag_translate", "autorag", "autorag_translate"]
LANGS = ["ko", "en", "zh", "vi", "ja", "th", "ne", "uz"]
Q_TYPES = ["행정용어", "일상어", "여러 서류"]
NO_ANSWER = "답 없음"
TRANSLATED = EVAL / "translations.csv"
TOP = 5
# AutoRAG Agent 본 기능은 질문당 약 45초라 표본만 평가(명세서 4.5.1절): 8개 언어 × 무작위 4문항, 고정 시드
AGENT = "autorag_agent"
AGENT_SAMPLE = EVAL / "agent_sample.csv"
AGENT_SEED = 20261210
AGENT_PER_LANG = 4
# 추가 실험: 서비스 설정(--mode local, 웹 검색 끔)으로 같은 표본을 실행. 원래 결과(tmp_autorag_agent.csv)와 따로 저장
AGENT_LOCAL = "autorag_agent_local"
AGENT_LOCAL_CONFIG = ROOT / ".autorag" / "eval_agent_local.json"
ANSWERS = EVAL / "answers.csv"


def read_csv(path: Path) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: Path, header: list[str], rows: list[list]) -> None:
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def load_questions() -> list[dict]:
    return read_csv(EVAL / "questions.csv")


def split(value: str) -> list[str]:
    return [v for v in (value or "").split("|") if v]


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


# ---------- 번역 ----------
def load_translations() -> dict[tuple[str, str], str]:
    if not TRANSLATED.exists():
        return {}
    return {(r["qid"], r["lang"]): r["question_ko"] for r in read_csv(TRANSLATED) if r.get("question_ko")}


def cmd_translate(args) -> None:
    """한국어가 아닌 질문을 한 번만 번역해 저장. 이미 저장된 행은 다시 번역하지 않음(재실행 시 같은 결과)."""
    from app.translator import translate_question

    questions = [q for q in load_questions() if q["lang"] != "ko"]
    done = load_translations()
    todo = [q for q in questions if (q["qid"], q["lang"]) not in done]
    print(f"번역 대상 {len(questions)}행, 저장됨 {len(done)}행, 이번에 번역 {len(todo)}행", flush=True)
    lock, failed, t0 = threading.Lock(), [], time.time()

    def save() -> None:
        write_csv(TRANSLATED, ["qid", "lang", "question_ko"],
                  [[q["qid"], q["lang"], done[(q["qid"], q["lang"])]]
                   for q in questions if (q["qid"], q["lang"]) in done])

    def work(q: dict) -> None:
        try:
            ko = " ".join(translate_question(q["question"], q["lang"]).split())
        except Exception as e:  # noqa: BLE001
            with lock:
                failed.append((q["qid"], q["lang"], repr(e)))
            return
        with lock:
            done[(q["qid"], q["lang"])] = ko
            if len(done) % 20 == 0:
                save()
                print(f"  {len(done)}/{len(questions)} {time.time() - t0:.0f}s", flush=True)

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(work, todo))
    save()
    print(f"번역 완료 {len(done)}/{len(questions)}행, 실패 {len(failed)}행 → {TRANSLATED.name}", flush=True)
    for f in failed:
        print("  실패:", *f)
    if failed:
        sys.exit(1)


# ---------- 검색 ----------
def cmd_search(args) -> None:
    """검색기 1종을 questions.csv 전체에 실행해 eval/tmp_<검색기>.csv에 저장(평가용 색인만 사용)."""
    from app.retrievers import get_retriever

    name = args.retriever
    base = name.removesuffix("_translate")
    questions = load_questions()
    if args.tier:
        questions = [q for q in questions if q["tier"] == args.tier]
    translations = load_translations() if name.endswith("_translate") else None
    if translations is not None:
        missing = [(q["qid"], q["lang"]) for q in questions
                   if q["lang"] != "ko" and (q["qid"], q["lang"]) not in translations]
        if missing:
            sys.exit(f"번역문이 없는 행 {len(missing)}개(예: {missing[:3]}). 먼저 translate를 실행할 것.")
    retriever = get_retriever(base, "eval")
    out, rows, t0 = EVAL / f"tmp_{name}.csv", [], time.time()
    for i, q in enumerate(questions, 1):
        query = q["question"]
        if translations is not None and q["lang"] != "ko":
            query = translations[(q["qid"], q["lang"])]
        docs = retriever.search(query)
        rows.append([q["qid"], q["lang"], "|".join(d["doc_id"] for d in docs),
                     "|".join(f"{d['score']:.4f}" for d in docs), now()])
        if i % 25 == 0 or i == len(questions):
            write_csv(out, ["qid", "lang", "retrieved_ids", "scores", "run_at"], rows)
            print(f"  [{name}] {i}/{len(questions)} {time.time() - t0:.0f}s", flush=True)
    print(f"검색 완료 → {out.name}", flush=True)


# ---------- AutoRAG Agent 표본 평가 ----------
def cmd_sample(args) -> None:
    """표본 추출: '답 없음'을 뺀 질문에서 언어별 4문항을 고정 시드로 뽑아 저장. 이미 있으면 다시 뽑지 않음."""
    import random

    if AGENT_SAMPLE.exists():
        print(f"이미 있음: {AGENT_SAMPLE.name} ({len(read_csv(AGENT_SAMPLE))}행). 다시 뽑지 않음.")
        return
    rng = random.Random(AGENT_SEED)
    questions = [q for q in load_questions() if q["q_type"] != NO_ANSWER]
    rows = []
    for lang in LANGS:
        pool = sorted(q["qid"] for q in questions if q["lang"] == lang)
        rows += [[qid, lang] for qid in sorted(rng.sample(pool, AGENT_PER_LANG))]
    write_csv(AGENT_SAMPLE, ["qid", "lang"], rows)
    print(f"표본 {len(rows)}행 저장(시드 {AGENT_SEED}) → {AGENT_SAMPLE.name}")
    for lang in LANGS:
        print(f"  {lang}: " + ", ".join(r[0] for r in rows if r[1] == lang))


def cmd_agent(args) -> None:
    """표본 문항을 AutoRAG Agent(`autorag search`, 평가용 색인)로 실행. 서비스와 같이 한국어 번역문으로 검색.

    한 행씩 저장하며, 다시 실행하면 오류 없이 끝난 행은 건너뜀.
    """
    from app import config
    from app.retrievers.autorag_agent import agent_search
    from app.retrievers.common import SearchError

    if not AGENT_SAMPLE.exists():
        sys.exit("먼저 sample을 실행할 것")
    local = getattr(args, "local", False)
    name = AGENT_LOCAL if local else AGENT
    agent_config = AGENT_LOCAL_CONFIG if local else config.AUTORAG_AGENT_CONFIG_EVAL
    mode = "local" if local else None  # 원래 평가는 AutoRAG 기본값(auto) 그대로
    if not agent_config.exists():
        sys.exit(f"평가용 에이전트 설정 파일이 없음: {agent_config}")
    sample = [(r["qid"], r["lang"]) for r in read_csv(AGENT_SAMPLE)]
    questions = {(q["qid"], q["lang"]): q for q in load_questions()}
    translations = load_translations()
    out = EVAL / f"tmp_{name}.csv"
    header = ["qid", "lang", "retrieved_ids", "scores", "run_at", "seconds", "error"]
    # 다시 실행하면 연결 오류로 실패한 행만 다시 돌림. 끝난 행과 시간 초과 행은 그대로 둠(시간 초과는 에이전트의 결과로 봄)
    done = {(r["qid"], r["lang"]): r for r in read_csv(out)
            if not r.get("error") or "시간 초과" in r["error"]} if out.exists() else {}
    rows = [[r[h] for h in header] for r in done.values()]
    # 검색 기억이 문항 사이에 이어지지 않게 함: 같은 qid가 여러 언어로 들어 있어 앞 문항의 기억이 뒤 문항을 도울 수 있음.
    # 설정 파일의 기억 파일을 비우고, 호출마다 새 임시 폴더의 빈 기억 파일(--memory-path)을 따로 줌.
    configured = Path(json.loads(agent_config.read_text(encoding="utf-8")).get("memoryPath") or "")
    if configured.name:
        for stale in configured.parent.glob(configured.name + "*"):
            stale.unlink()
            print(f"기억 파일 삭제: {stale.name}", flush=True)
    t0 = time.time()
    for i, key in enumerate(sample, 1):
        if key in done:
            continue
        q = questions[key]
        query = q["question"] if q["lang"] == "ko" else translations[key]
        t, ids, error = time.time(), [], ""
        tmp_dir = Path(tempfile.mkdtemp(prefix="agent_mem_"))
        try:
            ids = agent_search(query, agent_config, tmp_dir / "memory.json", mode=mode)[:TOP]
        except SearchError as e:
            error = str(e)[:120]
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)
        rows.append([key[0], key[1], "|".join(ids), "", now(), f"{time.time() - t:.1f}", error])
        write_csv(out, header, rows)
        print(f"  [{name}] {i}/{len(sample)} {key[0]} {key[1]} {time.time() - t:.0f}s "
              f"{'오류: ' + error if error else '|'.join(ids) or '근거 없음'} (누적 {time.time() - t0:.0f}s)", flush=True)
    print(f"에이전트 표본 평가 완료 → {out.name}", flush=True)


# ---------- 답변 지표(명세서 8.2절) ----------
def cmd_answers(args) -> None:
    """A등급 질문을 서비스 /ask와 같은 흐름(번역 → AutoRAG 검색 → 답변 → 인용 검증)으로 실행. 서류함만 평가용.

    한 행씩 eval/answers.csv에 저장하며, 다시 실행하면 오류 없이 끝난 행은 건너뜀.
    """
    from app.ask import answer_question

    questions = [q for q in load_questions() if q["tier"] == "A"]
    header = ["qid", "lang", "q_type", "question_ko", "retrieved_ids", "not_found", "first_cited", "first_passed",
              "regenerated", "notice_replaced", "cited_docs", "gold_cited", "answer", "seconds", "error", "run_at"]
    done = {(r["qid"], r["lang"]): r for r in read_csv(ANSWERS) if not r.get("error")} if ANSWERS.exists() else {}
    rows = {k: [r[h] for h in header] for k, r in done.items()}
    lock, t0 = threading.Lock(), time.time()

    def work(q: dict) -> None:
        key = (q["qid"], q["lang"])
        if key in done:
            return
        t = time.time()
        try:
            res, info = answer_question(q["question"], q["lang"], corpus="eval")
            cited = list(dict.fromkeys(c["doc_id"] for c in res["citations"]))
            gold = set(split(q["gold_doc"])) | set(split(q["alt_gold_doc"]))
            row = [q["qid"], q["lang"], q["q_type"], info["question_ko"], "|".join(info["retrieved"]),
                   int(res["not_found"]), info["first_cited"], info["first_passed"], int(info["regenerated"]),
                   int(info["notice_replaced"]), "|".join(cited), int(any(d in gold for d in cited)),
                   " ".join(res["answer"].split()), f"{time.time() - t:.1f}", "", now()]
        except Exception as e:  # noqa: BLE001
            row = [q["qid"], q["lang"], q["q_type"], "", "", "", "", "", "", "", "", "", "", f"{time.time() - t:.1f}",
                   repr(e)[:150], now()]
        with lock:
            rows[key] = row
            order = [rows[(x["qid"], x["lang"])] for x in questions if (x["qid"], x["lang"]) in rows]
            write_csv(ANSWERS, header, order)
            print(f"  [answers] {len(rows)}/{len(questions)} {key[0]} {key[1]} {row[13]}s "
                  f"{'오류 ' + row[14] if row[14] else 'not_found=' + str(row[5])} (누적 {time.time() - t0:.0f}s)", flush=True)

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(work, questions))
    print(f"답변 실행 완료 → {ANSWERS.name}", flush=True)


def ratio(n: int, d: int) -> str:
    return f"{n}/{d} ({100 * n / d:.0f}%)" if d else "-"


def answer_section() -> list[str]:
    """summary.md의 '답변 지표' 절. answers.csv가 없으면 빈 목록."""
    if not ANSWERS.exists():
        return []
    rows = read_csv(ANSWERS)
    errors = [r for r in rows if r["error"]]
    rows = [r for r in rows if not r["error"]]

    def line(label: str, rs: list[dict]) -> str:
        ans = [r for r in rs if r["q_type"] != NO_ANSWER]
        none = [r for r in rs if r["q_type"] == NO_ANSWER]
        with_cite = [r for r in ans if r["not_found"] == "0" and r["cited_docs"]]
        return "| " + " | ".join([
            label, str(len(rs)),
            ratio(sum(int(r["first_passed"]) for r in rs), sum(int(r["first_cited"]) for r in rs)),
            ratio(len(with_cite), len(ans)),
            ratio(sum(int(r["gold_cited"]) for r in with_cite), len(with_cite)),
            ratio(sum(1 for r in none if r["not_found"] == "1"), len(none)),
            str(sum(int(r["regenerated"]) for r in rs))]) + " |"

    md = ["## 답변 지표 (명세서 8.2절)", "",
          f"- 대상: A등급 {len(rows) + len(errors)}행. 서비스 `/ask`와 같은 흐름(질문 번역 → AutoRAG 검색 → 답변 생성 → 인용문 검증)이며 "
          "서류함만 평가용(`data/eval_docs`)으로 바꿈. 행별 결과는 `eval/answers.csv`. 사람 채점 없이 코드로 산출",
          "- ① 인용 통과율: 모델이 낸 인용 중 원문과 글자 그대로 일치해 검증을 통과한 비율(재생성 전 첫 답변 기준)",
          "- ② 근거 있는 답: '답 없음'이 아닌 질문 중 최종 답이 통과한 인용을 1개 이상 가진 비율",
          "- ③ 정답 서류 인용: ②의 답 중 인용한 서류에 `gold_doc` 또는 `alt_gold_doc`이 하나라도 있는 비율",
          "- ④ 근거 없음 정확도: '답 없음' 질문(Q30~Q32) 중 `not_found: true`로 답한 비율",
          "- ⑤ 재생성: 인용이 전부 탈락해 답변을 1회 다시 만든 횟수",
          f"- 실행 오류로 빠진 행: {len(errors)}건", "",
          "| 구분 | 행 | ① 인용 통과율 | ② 근거 있는 답 | ③ 정답 서류 인용 | ④ 근거 없음 정확도 | ⑤ 재생성 |",
          "| --- | --- | --- | --- | --- | --- | --- |", line("전체", rows)]
    md += [line(lang, [r for r in rows if r["lang"] == lang]) for lang in LANGS if any(r["lang"] == lang for r in rows)]
    md += ["", "읽을 때 주의할 점",
           "- **③은 \"인용한 서류 중 정답 서류가 하나라도 있는가\"만 봄.** 답의 내용이 맞는지는 채점하지 않았음. "
           "여러 서류 문항도 정답 서류 중 하나만 인용하면 통과임.",
           "- **A등급만 실행함.** 한국어·영어가 80행이고, 번역 후 검색이 이미 100%인 조건임. "
           "B등급 언어(네팔어, 우즈베크어 등)의 답변 품질은 이 표로 말할 수 없음.",
           "- **인용이 한 번도 탈락하지 않아서** 재생성과 안내 교체 경로는 이 실험에서 한 번도 쓰이지 않았음.",
           "- '답 없음' 6행은 모두 \"서류에서 찾지 못했다\"는 답과 `not_found: true`로 나왔음."]
    return md + [""]


def agent_local_section(questions: list[dict]) -> list[str]:
    """추가 실험(서비스 설정) 결과. 원래 표본 결과와 섞지 않고 따로 적음. results.csv에는 넣지 않음."""
    path = EVAL / f"tmp_{AGENT_LOCAL}.csv"
    if not path.exists():
        return []
    qs = {(q["qid"], q["lang"]): q for q in questions}
    base = {(r["qid"], r["lang"]): r for r in read_csv(EVAL / f"tmp_{AGENT}.csv")}
    runs = read_csv(path)

    def hits(rs: list[dict]) -> int:
        return sum(grade(qs[(r["qid"], r["lang"])], split(r["retrieved_ids"]))["hit"] or 0 for r in rs)

    secs = [float(r["seconds"]) for r in runs]
    md = ["## 추가 실험: 서비스 설정(웹 검색 끔)", "",
          f"- 위 `{AGENT}` 결과(기본 설정: auto 모드, 웹 검색 켜짐)는 그대로 두고, 같은 표본 {len(runs)}문항을 서비스의 더 찾아보기와 같은 설정"
          "(`--mode local`, 설정 파일 `webSearch.enabled: false`, 호출마다 빈 기억 파일)으로 따로 실행함. "
          "원래 결과를 본 뒤에 한 실험이므로 주 결과로 쓰지 않음. 행별 결과는 `eval/tmp_autorag_agent_local.csv`(`results.csv`에는 넣지 않음)",
          f"- 시간 초과·실행 오류 {sum(1 for r in runs if r.get('error'))}건, 서류 미선택 "
          f"{sum(1 for r in runs if not r.get('error') and not r.get('retrieved_ids'))}건은 오답으로 집계. "
          f"질문당 평균 {sum(secs) / len(secs):.0f}초, 최대 {max(secs):.0f}초", "",
          "| 언어 | 기본 설정(위 결과) | 서비스 설정(웹 검색 끔) |", "| --- | --- | --- |"]
    for label, keep in [("전체", lambda r: True)] + [(lang, lambda r, lang=lang: r["lang"] == lang) for lang in LANGS]:
        rs = [r for r in runs if keep(r)]
        bs = [base[(r["qid"], r["lang"])] for r in rs if (r["qid"], r["lang"]) in base]
        if rs:
            md.append(f"| {label} | {ratio(hits(bs), len(bs))} | {ratio(hits(rs), len(rs))} |")
    return md + [""]


# ---------- 채점 ----------
def grade(q: dict, retrieved: list[str]) -> dict:
    """한 질문의 채점. 반환: hit(0/1/None), rank(int/None), found·total(여러 서류 문항의 n/m)."""
    if q["q_type"] == NO_ANSWER:
        return {"hit": None, "rank": None, "found": 0, "total": 0}
    top = retrieved[:TOP]
    gold, alt = split(q["gold_doc"]), split(q["alt_gold_doc"])
    pos = {d: i + 1 for i, d in reversed(list(enumerate(top)))}
    found = [g for g in gold if g in pos]
    ranks = []
    if gold and len(found) == len(gold):
        ranks.append(max(pos[g] for g in gold))  # 전부 찾았을 때, 마지막 정답 서류의 순위
    ranks += [pos[a] for a in alt if a in pos]  # 대체 정답은 하나라도 있으면 정답
    rank = min(ranks) if ranks else None
    return {"hit": 1 if rank else 0, "rank": rank, "found": len(found), "total": len(gold)}


def cell(rows: list[dict]) -> str:
    rows = [r for r in rows if r["hit"] is not None]
    if not rows:
        return "-"
    hits = sum(r["hit"] for r in rows)
    return f"{hits}/{len(rows)} ({100 * hits / len(rows):.0f}%)"


def table(title: str, label: str, groups: list[tuple[str, list[dict]]], names: list[str]) -> list[str]:
    lines = [f"### {title}", "", "| " + " | ".join([label] + names) + " |",
             "| " + " | ".join(["---"] * (len(names) + 1)) + " |"]
    for key, rows in groups:
        if any(r["hit"] is not None for r in rows):
            lines.append("| " + " | ".join(
                [key] + [cell([r for r in rows if r["retriever"] == n]) for n in names]) + " |")
    return lines + [""]


def cmd_score(args) -> None:
    questions = load_questions()
    names = [n for n in RETRIEVERS + [AGENT] if (EVAL / f"tmp_{n}.csv").exists()]
    if not names:
        sys.exit("채점할 eval/tmp_<검색기>.csv가 없음")
    graded, results = [], []
    for name in names:
        runs = {(r["qid"], r["lang"]): r for r in read_csv(EVAL / f"tmp_{name}.csv")}
        missing = [(q["qid"], q["lang"]) for q in questions if (q["qid"], q["lang"]) not in runs]
        if missing and name != AGENT:  # 에이전트는 표본만 실행하므로 나머지 행이 없는 것이 정상
            print(f"주의: {name} 결과에 없는 행 {len(missing)}개(집계에서 빠짐)")
        for q in questions:
            run = runs.get((q["qid"], q["lang"]))
            if run is None:
                continue
            ids = split(run["retrieved_ids"])[:TOP]
            g = grade(q, ids)
            graded.append({**g, "retriever": name, "qid": q["qid"], "lang": q["lang"],
                           "tier": q["tier"], "q_type": q["q_type"]})
            results.append([q["qid"], q["lang"], name, "" if g["hit"] is None else g["hit"],
                            g["rank"] or "", "|".join(ids), run["run_at"]])
    write_csv(EVAL / "results.csv",
              ["qid", "lang", "retriever", "hit_at_5", "rank", "retrieved_ids", "run_at"], results)

    def by(key: str, values: list[str], rows: list[dict] = graded) -> list[tuple[str, list[dict]]]:
        return [(v, [r for r in rows if r[key] == v]) for v in values]

    a_rows = [r for r in graded if r["tier"] == "A"]
    b_rows = [r for r in graded if r["tier"] == "B"]
    scored = [r for r in graded if r["hit"] is not None]
    n_q = len({(r["qid"], r["lang"]) for r in scored})
    md = ["# 평가 결과 요약", "",
          f"- 생성 시각: {now()} (`eval/run_eval.py score`)",
          f"- 대상: `eval/questions.csv` {len(questions)}행 중 '답 없음'을 뺀 {n_q}행, 평가용 색인(`data/eval_docs` 21건)",
          f"- 검색기: {', '.join(f'`{n}`' for n in names)}",
          "- Recall@5: 조각 20개를 서로 다른 서류 5개로 줄인 뒤, 정답 서류가 그 안에 있는 비율(서류 단위)",
          "- 채점: `gold_doc`에 `|`가 있으면 전부 포함해야 정답, `alt_gold_doc`은 하나라도 포함되면 정답, '답 없음'은 제외",
          "- 표의 값은 `정답 수/질문 수 (비율)`",
          "- `_translate` 검색기는 질문을 한국어로 번역한 뒤 검색함(번역문은 `eval/translations.csv`에 저장해 두 검색기가 같은 문장을 사용)",
          ""]
    if AGENT in names:
        runs = read_csv(EVAL / f"tmp_{AGENT}.csv")
        errors = sum(1 for r in runs if r.get("error"))
        empty = sum(1 for r in runs if not r.get("error") and not r.get("retrieved_ids"))
        md[-1:] = [f"- `{AGENT}`(AutoRAG Agent 본 기능, `autorag search`)는 **표본 {len(runs)}문항**만 **번역 후 검색** 조건으로 실행함"
                   f"(서비스와 같이 `eval/translations.csv`의 한국어 번역문으로 검색, 한국어 질문은 그대로. `autorag_translate`와 같은 조건) "
                   f"(8개 언어 × 무작위 {AGENT_PER_LANG}문항, 시드 {AGENT_SEED}, 결과를 보기 전에 추출해 "
                   f"`eval/agent_sample.csv`에 고정). 질문당 약 45초라 전체 실행이 불가함. "
                   f"에이전트의 검색 기억은 문항 사이에 이어지지 않게 함(시작 전 기억 파일을 비우고, 호출마다 빈 임시 기억 파일을 "
                   f"`--memory-path`로 따로 줌. 같은 질문이 여러 언어로 들어 있어 앞 문항의 기억이 뒤 문항을 돕는 것을 막기 위함). "
                   f"시간 초과(180초)·실행 오류 {errors}건과, 에이전트가 서류함의 서류를 하나도 고르지 않은 {empty}건은 오답으로 집계"
                   f"(원본 출력을 확인한 문항에서는 에이전트가 서류함 대신 웹 문서만 근거로 골랐음. 실행 모드는 기본값 auto). "
                   f"Dazzi 연결 오류 3건은 재실행함(에이전트의 판단이 아닌 네트워크 실패). "
                   f"다른 검색기와 분모가 다르므로 비율을 직접 비교할 때 주의.",
                   ""]
    md += table("전체", "구분", [("전체", graded)], names)
    md += table("언어 × 검색기 (전체 등급)", "언어", by("lang", LANGS), names)
    md += table("언어 × 검색기 (A등급)", "언어", by("lang", LANGS, a_rows), names)
    md += table("언어 × 검색기 (B등급)", "언어", by("lang", LANGS, b_rows), names)
    md += table("신뢰 등급 × 검색기", "등급", by("tier", ["A", "B"]), names)
    md += table("질문 유형 × 검색기", "유형", by("q_type", Q_TYPES), names)

    md += ["### 여러 서류 문항(Q27~Q29): 찾은 정답 서류 수", "",
           "| 검색기 | 전부 찾은 질문 | 찾은 정답 서류(n/m) |", "| --- | --- | --- |"]
    for n in names:
        rows = [r for r in scored if r["retriever"] == n and r["q_type"] == "여러 서류"]
        if rows:
            found, total = sum(r["found"] for r in rows), sum(r["total"] for r in rows)
            md.append(f"| {n} | {cell(rows)} | {found}/{total} ({100 * found / total:.0f}%) |")
    md += ["", "### MRR (정답 순위의 역수 평균, 상위 5개 밖은 0)", "",
           "| 검색기 | 전체 | A등급 | B등급 |", "| --- | --- | --- | --- |"]
    for n in names:
        vals = []
        for rows in (scored, [r for r in scored if r["tier"] == "A"], [r for r in scored if r["tier"] == "B"]):
            rows = [r for r in rows if r["retriever"] == n]
            vals.append(f"{sum(1 / r['rank'] for r in rows if r['rank']) / len(rows):.3f}" if rows else "-")
        md.append(f"| {n} | " + " | ".join(vals) + " |")
    md.append("")
    md += agent_local_section(questions)
    md += answer_section()
    (EVAL / "summary.md").write_text("\n".join(md), encoding="utf-8")
    print(f"채점 완료: 검색기 {len(names)}종 → results.csv({len(results)}행), summary.md")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("translate")
    p.add_argument("--workers", type=int, default=4)
    p.set_defaults(func=cmd_translate)
    p = sub.add_parser("search")
    p.add_argument("retriever", choices=RETRIEVERS)
    p.add_argument("--tier", choices=["A", "B"], help="해당 등급만 실행(기본: 전체)")
    p.set_defaults(func=cmd_search)
    p = sub.add_parser("sample")
    p.set_defaults(func=cmd_sample)
    p = sub.add_parser("agent")
    p.add_argument("--local", action="store_true", help="추가 실험: 서비스 설정(--mode local, 웹 검색 끔)으로 실행")
    p.set_defaults(func=cmd_agent)
    p = sub.add_parser("answers")
    p.add_argument("--workers", type=int, default=3)
    p.set_defaults(func=cmd_answers)
    p = sub.add_parser("score")
    p.set_defaults(func=cmd_score)
    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
