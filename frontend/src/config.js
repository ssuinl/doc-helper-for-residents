// 화면 구석 호출 표시에 쓰는 모델 이름 (표시용. 실제 모델 선택은 백엔드 설정 파일에서 함)
export const MODELS = {
  translate: 'qwen3.8-flash', // 질문·제목 번역
  answer: 'qwen4-max', // 답변·추출
  vision: 'qwen4-max', // 사진 판독
  agent: 'qwen4-35b-a3b', // 더 찾아보기 Agent
}

// 서비스 이름 (한 곳에서만 바꾸면 화면 전체에 반영)
export const BRAND = { ko: 'MODAK', latin: 'My Organizer for Documents Around Korea', tagline: 'AI paperwork reader for foreigners in Korea', taglineKo: '외국인을 위한 AI 한국 서류 리더' }
