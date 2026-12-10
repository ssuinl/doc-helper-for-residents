<div align="center">

<img src="docs/images/modak-logo.svg" alt="MODAK" width="300">

### 외국인 주민을 위한 AI 한국 서류 리더

한국어 생활 서류를 모국어로 물어보면, 원문의 어느 줄이 근거인지 함께 보여 주는 서류 비서입니다.<br>
**M**y **O**wn **D**ocument **A**ssistant in **K**orea

![Qwen API](https://img.shields.io/badge/Qwen_API-qwen4--max%20%C2%B7%20qwen3.8--flash-615CED)
![AutoRAG Agent](https://img.shields.io/badge/AutoRAG_Agent-2.17.2-1f2de6)
![Vue](https://img.shields.io/badge/Vue-3-42b883?logo=vuedotjs&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Python_3.14-009688?logo=fastapi&logoColor=white)

[시연 영상](#-시연-영상) · [AutoRAG Agent 사용 위치](#-autorag-agent-사용-위치) · [평가 결과](#-평가-결과) · [실행 방법](#-실행-방법)

Build with Qwen: AutoRAG Hackathon 2026 · 자유 아이디어 트랙 · 팀 도로롱 도로롱

</div>

<p align="center">
  <img src="docs/images/screen-documents.jpg" alt="내 서류 화면" width="230">
  &nbsp;
  <img src="docs/images/screen-ask.jpg" alt="질문하기 화면: 답과 원문 근거" width="230">
  &nbsp;
  <img src="docs/images/screen-deadlines.jpg" alt="기한 모아보기 화면" width="230">
</p>

## 🎬 시연 영상

[![MODAK 시연 영상](https://img.youtube.com/vi/Y7qkNbUIatg/hqdefault.jpg)](https://www.youtube.com/watch?v=Y7qkNbUIatg)

[YouTube에서 보기](https://www.youtube.com/watch?v=Y7qkNbUIatg) (3분 이하)

## 🧠 사용 모델

| 모델 | 용도 |
| --- | --- |
| `qwen3.8-flash` | 질문 번역, 서류 제목 번역 |
| `qwen4-max` | 답변 생성, 기한·금액 추출, 사진 속 글자 읽기 |
| `Qwen3-Embedding-0.6B` | 임베딩(비교 기준인 기본 RAG) |
| `qwen3-tts-flash` | 영상 내레이션 |

모델 이름은 `backend/models.json`에만 둡니다.

## 🔎 AutoRAG Agent 사용 위치

| 기능 | 호출 | 파일 |
| --- | --- | --- |
| 기본 검색 `POST /ask` | 계속 떠 있는 `autorag-mcp` 서버의 `autorag.search` 도구 | `backend/app/retrievers/autorag_mcp.py`, `backend/app/retrievers/autorag.py` |
| 더 찾아보기 `POST /ask/agent` | `autorag search` (에이전트가 검색 계획, 원문 읽기, 근거 판정을 함) | `backend/app/retrievers/autorag_agent.py` |
| 서류 등록 뒤 색인 갱신 | `autorag lite refresh` | `backend/app/uploads.py` |

더 찾아보기는 에이전트가 고른 서류만 쓰고, 답변과 인용 검증은 기본 검색과 같은 코드를 탑니다(`backend/app/ask.py`).

## 🙋 해결하려는 문제

**한국에 사는 외국인 주민은 266만 명, 총인구의 5.1%이고 4년 연속 늘고 있습니다** ([행정안전부, 2026.10.28](https://www.mois.go.kr/frt/bbs/type010/commonSelectBoardArticle.do?bbsId=BBSMSTR_000000000008&nttId=130556)). 체류 외국인은 2026년 10월 말 298만 명으로 300만 명에 가까워졌습니다 ([아주경제, 법무부 인용, 2026.12.07](https://www.ajunews.com/view/20261207150028942)). 2025년 말 기준 베트남은 33만 7,183명(12.1%)으로 중국 다음으로 많은 국적입니다 ([법무부 출입국통계](https://www.immigration.go.kr/moj/2412/subview.do)).

이들은 관리비 내역서, 공과금 고지서, 병원 예약 안내, 학교 가정통신문 같은 서류를 한국어로 받습니다. 경기도 이주민 실태조사에서 공공서비스 이용 고충 1위는 **복잡한 행정 서류(61.5%)**, 2위는 다국어 서비스 부족으로 인한 의사소통 문제(57.2%)였습니다 ([경기도, 2025.09.04](https://gnews.gg.go.kr/briefing/brief_gongbo_view.do?BS_CODE=S017&number=67518&subject_Code=null)). 결혼이민·귀화자의 62.3%는 한국생활에 어려움이 있다고 답했고 이 비율은 2021년과 거의 같습니다 ([2024 전국다문화가족실태조사, 경향신문](https://www.khan.co.kr/article/202507311635011)). 아파도 병원에 가지 못한 이주민 중 38.7%는 그 이유로 의사소통의 어려움을 꼽았습니다 ([통계청 2024, 서울시](https://news.seoul.go.kr/gov/archives/567127)).

번역 앱은 글자를 옮겨 주지만 "그래서 언제까지 얼마를 내야 하는지"는 직접 찾아야 합니다. 번역이 틀렸는지 확인할 방법도 없습니다. 정부는 민원 서식 235종을 10개 언어로 번역해 제공하고([경향신문, 2025.01.05](https://www.khan.co.kr/article/202501051200001)) 재난문자를 22개 언어 앱으로 보여 주지만([정책브리핑, 2026.09.28](https://www.korea.kr/news/policyNewsView.do?newsId=148972423)), 이는 미리 번역해 둔 정해진 서식입니다. 주민이 실제로 받는 고지서와 안내문은 기관마다 양식이 달라 이 틈에 남아 있습니다.

**대상 사용자**: 한국어 서류를 읽기 어려운 외국인 주민. 시연 인물은 베트남 출신 3년 차 주민 '응우옌 티 호아' 씨입니다.

MODAK은 답과 함께 한국어 원문의 근거 문장을 강조해 보여 줍니다. 원문에 없는 내용은 "찾지 못했다"고 답합니다.

## ✨ 화면에서 할 수 있는 일

1. **모국어로 묻고 모국어로 답 듣기**: 일상어로 물어도("이번 달 물값 언제까지 내?") 서류에서 근거를 찾아 답합니다.
2. **근거 확인**: 답 아래 근거 카드를 누르면 원문에서 그 줄을 노란 형광펜으로 보여 줍니다.
3. **없으면 없다고**: 서류에 없는 내용은 지어내지 않고 "원문에 없음"으로 표시합니다.
4. **더 찾아보기**: 답 아래 "AutoRAG Agent로 더 찾아보기"를 누르면 에이전트가 서류를 직접 읽고 여러 서류를 엮어 답합니다.
5. **사진 한 장으로 등록**: 처음 올릴 때 외부(Qwen) 전송 동의를 받고, 단계(사진 접수 → 글자 읽는 중 → 기한·금액 확인 중 → 검색 준비 중)를 보여 줍니다. 가린 개인정보가 몇 곳인지도 원문 위에 알려 줍니다.
6. **기한 모아보기**: 낼 돈과 기한을 이번 주 / 한 달 안 / 나중으로 묶어 급한 순서로 보여 줍니다.

화면 문구는 한국어·영어·중국어·베트남어 4종이고, 질문과 답은 그 밖의 언어(네팔어, 우즈베크어, 일본어, 태국어 등)로도 됩니다. 휴대폰 세로 화면(폭 390px) 기준이며 UI 라이브러리 없이 Vue로 만들었습니다.

## ⚙️ 동작 방식

```mermaid
flowchart TD
    Q["모국어 질문"] -->|"qwen3.8-flash: 한국어로 번역"| S["AutoRAG Agent 검색<br>조각 20개 → 서로 다른 서류 5개"]
    S -->|"qwen4-max: 검색된 원문만 근거로 답변 + 인용 문장"| V{"인용문 검증 (코드)<br>원문과 글자 그대로 일치?"}
    V -->|"일치"| A["모국어 답변 + 원문 근거 강조"]
    V -->|"전부 탈락"| R["1회 다시 생성<br>그래도 탈락하면 '찾지 못했다'"]
    A -.->|"더 찾아보기"| G["AutoRAG Agent 본 기능<br>autorag search"]
```

서류 등록은 사진 → 글자 읽기(`qwen4-max`) → 민감한 번호 가리기 → 기한·금액 추출 → 색인 순서로 처리하고, 화면에 단계를 보여 줍니다.

## 📊 평가 결과

평가 서류 21건, 질문 40개를 8개 언어로 옮긴 285행으로 평가했습니다. 질문은 결과를 보기 전에 확정했습니다.

### 검색 정확도: Recall@5 ('답 없음'을 뺀 263문항, 8개 언어)

| 검색기 | 번역 없이 | 한국어로 번역 후 |
| --- | --- | --- |
| 기본 RAG (Qwen3-Embedding + Qdrant) | 248/263 (94%) | 261/263 (99%) |
| AutoRAG Agent (`autorag.search`) | 178/263 (68%) | 263/263 (100%) |

번역 없이 검색하면 AutoRAG는 베트남어 27%, 태국어 45%, 네팔어 33%, 우즈베크어 35%였습니다. 한국어로 번역한 뒤에는 8개 언어 모두 정답 서류를 찾았습니다. 그래서 서비스는 번역 후 검색을 씁니다.

더 찾아보기에 쓰는 에이전트 본 기능은 질문당 약 1분이 걸려 표본 32문항만 돌렸습니다. 기본 설정(웹 검색 켬) 17/32, 서비스 설정(웹 검색 끔) 20/32였습니다. 기본 설정에서는 에이전트가 서류함 대신 웹 문서를 근거로 고르는 경우가 있었습니다. 서비스 설정은 기본 설정 결과를 본 뒤에 추가로 돌린 실험입니다.

### 답변 품질 (96문항, 한·영·중·베 기준)

- 모델이 낸 인용 문장 226개가 모두 원문과 글자 그대로 일치했습니다(226/226).
- 서류에 답이 없는 질문 6개는 6개 모두 "찾지 못했다"고 답했습니다.
- 답의 내용이 맞는지는 사람이 채점하지 않았습니다. 네팔어, 우즈베크어 같은 언어의 답변은 이 실험에 없습니다.

전체 표는 `eval/summary.md`, 실행 방법은 `eval/run_eval.py`에 있습니다.

## 🧭 우리가 내린 결정

| 결정 | 이유 |
| --- | --- |
| AutoRAG 호출을 CLI에서 `autorag-mcp` 상주로 바꿈 | CLI는 호출마다 약 35초, MCP는 시작 36초 1번 뒤 호출당 약 2초. 순위와 점수는 같았음 |
| 질문을 한국어로 번역한 뒤 검색 | 번역 없이 68%, 번역 후 100% (위 표) |
| 서비스의 더 찾아보기는 웹 검색을 끔 | 사용자 질문이 외부 검색으로 나가면 안 되고, 근거는 사용자의 서류여야 함 |
| 인용은 원문과 글자 그대로 일치할 때만 인정 | 12월 20일과 12월 26일처럼 비슷한 값이 통과하면 안 됨 |
| 등록번호·카드번호·여권번호를 저장 전에 가림 | 서류 사진에 개인정보가 함께 찍힘 |
| 원본 사진은 저장하지 않음 | 가리기 전 정보가 서버에 남지 않게 함 |
| 올린 서류는 24시간 뒤 삭제 | 시연 서비스에 남의 서류를 쌓아 두지 않음 |
| 올린 서류는 올린 사람만 봄 | 브라우저별 ID로 구분. 남의 서류는 목록, 검색, 답변 어디에도 나오지 않음 |

## 🚀 실행 방법

준비: Node 24 이상, Python 3.11 이상, `npm install -g @autorag/librarian`

```powershell
# 1. 키 넣기: .env.example을 .env로 복사하고 QWEN_API_KEY, QWEN_BASE_URL을 채움
Copy-Item .env.example .env

# 2. 백엔드 (8000번)
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-server.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --port 8000

# 3. 화면 (5173번)
Copy-Item frontend\.env.example frontend\.env.local   # VITE_USE_MOCK=false 로 바꿈
npm.cmd --prefix frontend install
npm.cmd --prefix frontend run dev
```

- AutoRAG 설정 파일(`.autorag/demo.json`)과 시연 색인이 필요합니다. Linux 서버는 `scripts/server_setup.sh`가 설정, 색인, 화면 빌드, 실행을 한 번에 합니다.
- 평가와 기본 RAG 비교까지 돌리려면 `requirements.txt`를 설치합니다.
- 백엔드는 시작 뒤 약 40초 동안 검색 서버를 준비합니다.

## 📁 데이터와 사전 준비

- 모든 서류는 가상 지자체와 가상 인물로 만든 가상 문서입니다. 주택임대차 표준계약서는 법무부 자료(공공누리 제4유형)를 그대로 썼습니다.
- 평가셋, 가상 서류, 모델 내려받기, 색인은 행사 전에 준비했습니다. 서비스 코드는 모두 행사 당일에 작성했습니다.

## 👥 팀 도로롱 도로롱

| 이름 | 맡은 일 |
| --- | --- |
| 이수인 | 개발 명세서, AutoRAG 색인·검색(Lite·MCP·Agent) 연동, Qwen API 연동, FastAPI 백엔드, 서류 등록과 개인정보 가리기, 평가 파이프라인과 채점, 서버 배포 |
| 정은서 | 서비스 기획과 문제 정의, 평가 데이터 설계(질문 285행, A/B 등급, 번역·역번역 검증), 시연 서류·질문 구성, Vue 화면과 UX, 서비스 이름과 로고(MODAK), 시연 영상 대본·녹화·편집, 발표 |
