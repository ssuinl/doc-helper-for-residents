# frontend (Vue)

명세서 v1.2 기준 화면 5개: 언어 선택 `/`, 서류함 `/documents`, 서류 원문 `/documents/:id`, 질문하기 `/ask`, 기한 `/deadlines`.
UI 라이브러리 없이 Vue 3 + vue-router + Vite. 폰 폭 390px 기준.

## 실행

```
npm install
npm run dev        # http://localhost:5173
```

Windows에서 실행 정책 오류가 나면 `npm.cmd run dev`.

## 목업 ↔ 실제 백엔드 전환

`npm run dev`는 기본이 목업(가짜 응답), `npm run build`(배포용)는 기본이 실제 백엔드예요. 실제 백엔드에 붙이려면 `.env.example`을 `.env.local`로 복사하고:

```
VITE_USE_MOCK=false
VITE_API_BASE=http://localhost:8000
```

저장 후 `npm run dev`를 다시 시작. 재시작 없이 바꾸려면 주소창에 `?mock=0`(실제) / `?mock=1`(목업)을 붙여 한 번 열면 됨(브라우저에 기억됨).
화면 왼쪽 아래 `MOCK` 표시가 있으면 목업 모드.

## 백엔드와 맞춘 것 (명세서 4장, 변경 금지)

- `GET /documents`, `POST /documents`(multipart `file`, 202 후 2초마다 `GET /documents/{doc_id}` 조회), `GET /documents/{doc_id}`, `POST /ask`, `POST /ask/agent`(같은 형식, 최대 150초 대기), `GET /deadlines?lang=`
- 오류는 `{"error": {"code", "message"}}`의 `code`로 화면 문구를 고름(`message`는 표시 안 함)
- 하이라이트는 `citations[].start/end`(원문 `text` 기준 문자 위치). 위치가 인용문과 안 맞으면 `quote`로 원문에서 다시 찾아 칠함
- `not_found: true` → "원문에 없음" 표시, 근거 카드 숨김, 아래에 Agent 버튼(`POST /ask/agent`)
- `POST /documents`가 바로 `status: done`을 돌려줘도(명세서 4.8 동기 방식) 그대로 동작

## 목업 데이터

`src/mocks/docs/`는 시연용 서류(data/demo_docs) 사본. 목업에서 사진을 올리면 전기요금 예시 서류가 등록되고, 파일명에 `fail`이 들어가면 판독 실패 화면이 나옴.
목업 Agent는 5초 뒤 응답(실제는 약 45초). "가스" 질문은 기본 질문에선 못 찾고 Agent에서 찾도록 만들어 둠.

화면 오른쪽 아래의 `Qwen API` / `AutoRAG Agent` / `Qwen-VL` 표시는 실제 호출(또는 서류 처리 단계) 동안만 켜짐.

## 배포 (백엔드가 화면도 같이 띄우는 구조)

```
npm.cmd run build      # frontend/dist 생성
```

빌드 결과물은 API를 같은 서버 주소로 부름(`VITE_API_BASE`가 없으면 `''`). 화면 주소는 `/#/documents`처럼 `#`을 써서 API 경로(`/documents`)와 겹치지 않음.
FastAPI에서는 API 라우터를 모두 등록한 **뒤에** 아래 한 줄로 띄우면 됨:

```python
from fastapi.staticfiles import StaticFiles
app.mount("/", StaticFiles(directory="frontend/dist", html=True), name="frontend")
```

## 줄바꿈

`frontend/.gitattributes`로 이 폴더 파일은 LF로 고정. 저장소는 clone 후 `git config core.autocrlf false` (하이라이트 위치가 원문 문자 위치 기준이라 CRLF로 바뀌면 어긋남).
