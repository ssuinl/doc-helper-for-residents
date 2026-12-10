# 프로젝트: 외국인 주민 생활 서류 비서 (Build with Qwen AutoRAG Hackathon 2026)

## 기준 문서
- 명세서: @docs/spec.md  (모든 판단의 기준. 명세서와 다르게 구현하지 말 것)
- 인수인계 메모: @docs/인수인계.md  (환경, 시험 결과, 결정 배경)

## 작업 규칙
- 요청받은 명세서 절 범위만 구현할 것. 범위를 넘는 변경은 먼저 물어볼 것.
- API 형식(4장), questions.csv 구조, 파일명 규칙은 바꾸지 말 것. 바꿔야 하면 이유와 함께 먼저 제안할 것.
- 명세서의 "버린 대안"을 다시 쓰지 말 것 (인수인계 메모 6장).
- 사용자에게는 한국어 "~요" 체로 짧게 보고할 것. 무엇을 만들었고 어떻게 확인했는지 중심.
- 작은 단위로 커밋하고, 커밋 메시지는 feat: / fix: / docs: / eval: 로 시작할 것.
- 커밋 메시지에 AI 공동 작성자 줄을 넣지 말 것.

## 환경 (Windows)
- Python: `.venv\Scripts\python.exe`로 직접 실행 (activate 금지, 실행 정책)
- AutoRAG: `autorag.cmd lite retrieve "질문" --top-k 20 --config .autorag\eval.json` (시연은 demo.json)
- npm은 `npm.cmd`
- 임베딩: SentenceTransformer('Qwen/Qwen3-Embedding-0.6B', model_kwargs={'dtype': torch.float32}), 질문에만 prompt_name="query", HF_HUB_OFFLINE=1
- 파일 입출력은 항상 UTF-8. PowerShell 리디렉션(>) 대신 Out-File -Encoding utf8
- Qwen API: OpenAI 호환 방식. .env의 QWEN_API_KEY, QWEN_BASE_URL을 읽을 것. 키와 주소는 절대 커밋하지 말 것(.env.example에는 이름만).
- 모델(명세서 v1.2): 질문·제목 번역 qwen3.8-flash, 답변·추출·사진 판독 qwen4-max. 모델명은 설정 파일에만 둘 것. 한도 상향 목록 밖의 모델은 쓰지 말 것.
- 일정(명세서 v1.2): 기능 동결 16:10, 제출 17:25(마감 17:40).

## 데이터
- 평가 서류: data/eval_docs (21건, 수정 금지), 시연 서류: data/demo_docs (6건)
- 평가 질문: eval/questions.csv (285행, alt_gold_doc 열 포함), 시연 질문: eval/demo_questions.csv
- 채점: gold_doc에 | 가 있으면 전부 포함해야 정답, alt_gold_doc은 하나라도 포함되면 정답, '답 없음'은 Recall에서 제외
