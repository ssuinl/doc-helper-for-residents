// 화면 고정 문구: ko / en / zh / vi 4개. 그 외 언어는 화면 글자만 영어(답변은 그 언어).
import { reactive, computed } from 'vue'

export const MAIN_LANGS = [
  { code: 'vi', name: 'Tiếng Việt' },
  { code: 'en', name: 'English' },
  { code: 'zh', name: '中文' },
  { code: 'ko', name: '한국어' },
]
export const OTHER_LANGS = [
  { code: 'ne', name: 'नेपाली' },
  { code: 'uz', name: 'Oʻzbekcha' },
  { code: 'ja', name: '日本語' },
  { code: 'th', name: 'ภาษาไทย' },
  { code: 'mn', name: 'Монгол' },
  { code: 'ru', name: 'Русский' },
  { code: 'tl', name: 'Tagalog' },
  { code: 'id', name: 'Bahasa Indonesia' },
]
export const ALL_LANGS = [...MAIN_LANGS, ...OTHER_LANGS]

const M = {
  ko: {
    app: '아하',
    chooseLang: '언어를 고르세요',
    otherLangsNote: '아래 언어는 화면 글자는 영어로, 답변은 그 언어로 보여요',
    tabDocs: '내 서류', tabAsk: '질문하기', tabDeadlines: '기한',
    upload: '고지서 사진 찍기·올리기',
    uploadHint: '사진(jpg, png) 또는 텍스트(md, txt)',
    noDocs: '아직 서류가 없어요',
    retry: '다시 올리기',
    stage: { uploaded: '사진 접수', reading: '글자 읽는 중', extracting: '기한·금액 확인 중', indexing: '검색 준비 중' },
    docType: { 고지서: '고지서', 안내문: '안내문', 계약서: '계약서', 병원: '병원', 학교: '학교' },
    askPlaceholder: '서류에 대해 궁금한 것을 물어보세요',
    send: '보내기',
    searching: '찾는 중…',
    notFound: '원문에 없음',
    notFoundHint: '서류 원문을 직접 확인하거나 발행 기관에 문의하세요',
    agentBtn: 'AutoRAG Agent로 더 찾아보기',
    agentWait: '원문을 꼼꼼히 읽는 중이에요. 약 15초 걸려요',
    agentBadge: 'AutoRAG Agent로 찾은 답',
    docsCount: '서류 {n}건',
    viewOriginal: '원문 보기 →',
    disclaimer: '법률 판단이 아닌 서류 내용 안내입니다.',
    askAboutDoc: '이 서류에 대해 묻기',
    aboutDoc: '이 서류에 대해 질문 중',
    clearDoc: '전체 서류로',
    issuer: '발행', received: '받은 날', dueDate: '기한', amount: '금액', method: '납부 방법',
    originalKo: '한국어 원문',
    noDeadlines: '기한이 있는 서류가 없어요',
    past: '지남',
    won: '원',
    examples: '예시 질문',
    back: '← 뒤로',
    sources: '근거 {n}건',
    dueThisWeek: '이번 주에 낼 것 {n}건',
    nothingThisWeek: '이번 주에 낼 것은 없어요',
    ocrTip: '사진 대신 텍스트 파일(txt)로도 올릴 수 있어요',
    steps: ['서류 사진을 찍어요', '기한과 금액을 정리해요', '내 언어로 물어봐요'],
    gWeek: '이번 주', gMonth: '이번 달', gLater: '나중에', gPast: '지난 것 {n}건',
    err: {
      UNSUPPORTED_FILE: '사진(jpg, png)이나 텍스트 파일만 올릴 수 있어요',
      EMPTY_QUESTION: '질문을 입력해 주세요',
      NOT_FOUND_DOC: '서류를 찾을 수 없어요',
      OCR_FAILED: '사진의 글자를 읽지 못했어요. 밝은 곳에서 다시 찍어 주세요',
      LLM_ERROR: '답변을 만들지 못했어요. 잠시 후 다시 시도해 주세요',
      SEARCH_ERROR: '검색에 실패했어요. 잠시 후 다시 시도해 주세요',
      NETWORK: '연결에 문제가 있어요',
    },
  },
  en: {
    app: 'Aha!',
    chooseLang: 'Choose your language',
    otherLangsNote: 'For these languages, screen text is in English and answers are in your language',
    tabDocs: 'My papers', tabAsk: 'Ask', tabDeadlines: 'Deadlines',
    upload: 'Take or upload a photo of a bill',
    uploadHint: 'Photo (jpg, png) or text (md, txt)',
    noDocs: 'No documents yet',
    retry: 'Upload again',
    stage: { uploaded: 'Photo received', reading: 'Reading the text', extracting: 'Finding dates and amounts', indexing: 'Getting ready to search' },
    docType: { 고지서: 'Bill', 안내문: 'Notice', 계약서: 'Contract', 병원: 'Hospital', 학교: 'School' },
    askPlaceholder: 'Ask anything about your documents',
    send: 'Send',
    searching: 'Searching…',
    notFound: 'Not in the document',
    notFoundHint: 'Please check the original document or contact the issuing office',
    agentBtn: 'Search deeper with AutoRAG Agent',
    agentWait: 'Reading the documents carefully. This takes about 15 seconds',
    agentBadge: 'Answer found by AutoRAG Agent',
    docsCount: '{n} documents',
    viewOriginal: 'View original →',
    disclaimer: 'This explains your documents. It is not legal advice.',
    askAboutDoc: 'Ask about this document',
    aboutDoc: 'Asking about this document',
    clearDoc: 'All documents',
    issuer: 'Issuer', received: 'Received', dueDate: 'Due', amount: 'Amount', method: 'How to pay',
    originalKo: 'Original (Korean)',
    noDeadlines: 'No documents with deadlines',
    past: 'Past',
    won: 'KRW',
    examples: 'Try asking',
    back: '← Back',
    sources: '{n} sources',
    dueThisWeek: '{n} to pay this week',
    nothingThisWeek: 'Nothing due this week',
    ocrTip: 'You can also upload a text file (txt) instead of a photo',
    steps: ['Take a photo of a document', 'We sort out due dates and amounts', 'Ask in your language'],
    gWeek: 'This week', gMonth: 'Within a month', gLater: 'Later', gPast: '{n} past',
    err: {
      UNSUPPORTED_FILE: 'Only photos (jpg, png) or text files can be uploaded',
      EMPTY_QUESTION: 'Please type a question',
      NOT_FOUND_DOC: 'This document could not be found',
      OCR_FAILED: "We couldn't read the photo. Please retake it in good light",
      LLM_ERROR: "Couldn't create an answer. Please try again shortly",
      SEARCH_ERROR: 'Search failed. Please try again shortly',
      NETWORK: 'Connection problem',
    },
  },
  zh: {
    app: 'Aha!',
    chooseLang: '请选择语言',
    otherLangsNote: '以下语言的界面文字显示为英语，回答使用该语言',
    tabDocs: '我的文件', tabAsk: '提问', tabDeadlines: '期限',
    upload: '拍摄或上传缴费单',
    uploadHint: '照片（jpg、png）或文本（md、txt）',
    noDocs: '还没有文件',
    retry: '重新上传',
    stage: { uploaded: '已接收照片', reading: '正在识别文字', extracting: '正在确认期限和金额', indexing: '正在准备检索' },
    docType: { 고지서: '缴费单', 안내문: '通知', 계약서: '合同', 병원: '医院', 학교: '学校' },
    askPlaceholder: '请输入关于文件的问题',
    send: '发送',
    searching: '正在查找…',
    notFound: '原文中没有',
    notFoundHint: '请直接查看文件原文，或咨询发文机构',
    agentBtn: 'Search deeper with AutoRAG Agent',
    agentWait: '正在仔细阅读原文，大约需要 15 秒',
    agentBadge: 'AutoRAG Agent 找到的回答',
    docsCount: '{n} 份文件',
    viewOriginal: '查看原文 →',
    disclaimer: '本服务仅说明文件内容，不构成法律意见。',
    askAboutDoc: '就此文件提问',
    aboutDoc: '正在就此文件提问',
    clearDoc: '全部文件',
    issuer: '发文机构', received: '收到日期', dueDate: '期限', amount: '金额', method: '缴费方式',
    originalKo: '韩语原文',
    noDeadlines: '没有带期限的文件',
    past: '已过期',
    won: '韩元',
    examples: '示例问题',
    back: '← 返回',
    sources: '依据 {n} 条',
    dueThisWeek: '本周需缴 {n} 项',
    nothingThisWeek: '本周没有需要缴纳的',
    ocrTip: '也可以上传文本文件（txt）代替照片',
    steps: ['拍下文件照片', '整理期限和金额', '用你的语言提问'],
    gWeek: '本周', gMonth: '一个月内', gLater: '以后', gPast: '已过期 {n} 项',
    err: {
      UNSUPPORTED_FILE: '只能上传照片（jpg、png）或文本文件',
      EMPTY_QUESTION: '请输入问题',
      NOT_FOUND_DOC: '找不到该文件',
      OCR_FAILED: '无法识别照片中的文字，请在光线充足处重拍',
      LLM_ERROR: '无法生成回答，请稍后再试',
      SEARCH_ERROR: '检索失败，请稍后再试',
      NETWORK: '连接出现问题',
    },
  },
  vi: {
    app: 'Aha!',
    chooseLang: 'Chọn ngôn ngữ',
    otherLangsNote: 'Với các ngôn ngữ dưới đây, chữ trên màn hình là tiếng Anh, câu trả lời bằng ngôn ngữ đó',
    tabDocs: 'Giấy tờ của tôi', tabAsk: 'Hỏi', tabDeadlines: 'Hạn',
    upload: 'Chụp hoặc tải ảnh hóa đơn',
    uploadHint: 'Ảnh (jpg, png) hoặc văn bản (md, txt)',
    noDocs: 'Chưa có giấy tờ nào',
    retry: 'Tải lên lại',
    stage: { uploaded: 'Đã nhận ảnh', reading: 'Đang đọc chữ', extracting: 'Đang tìm hạn và số tiền', indexing: 'Đang chuẩn bị tìm kiếm' },
    docType: { 고지서: 'Hóa đơn', 안내문: 'Thông báo', 계약서: 'Hợp đồng', 병원: 'Bệnh viện', 학교: 'Trường học' },
    askPlaceholder: 'Hỏi bất cứ điều gì về giấy tờ',
    send: 'Gửi',
    searching: 'Đang tìm…',
    notFound: 'Không có trong giấy tờ',
    notFoundHint: 'Hãy xem trực tiếp bản gốc hoặc hỏi cơ quan phát hành',
    agentBtn: 'Search deeper with AutoRAG Agent',
    agentWait: 'Đang đọc kỹ bản gốc. Mất khoảng 15 giây',
    agentBadge: 'Câu trả lời do AutoRAG Agent tìm',
    docsCount: '{n} giấy tờ',
    viewOriginal: 'Xem bản gốc →',
    disclaimer: 'Đây là giải thích nội dung giấy tờ, không phải tư vấn pháp lý.',
    askAboutDoc: 'Hỏi về giấy tờ này',
    aboutDoc: 'Đang hỏi về giấy tờ này',
    clearDoc: 'Tất cả giấy tờ',
    issuer: 'Nơi phát hành', received: 'Ngày nhận', dueDate: 'Hạn', amount: 'Số tiền', method: 'Cách nộp',
    originalKo: 'Bản gốc tiếng Hàn',
    noDeadlines: 'Không có giấy tờ nào có hạn',
    past: 'Đã qua',
    won: 'won',
    examples: 'Câu hỏi mẫu',
    back: '← Quay lại',
    sources: '{n} nguồn',
    dueThisWeek: 'Tuần này cần nộp {n} khoản',
    nothingThisWeek: 'Tuần này không có khoản nào cần nộp',
    ocrTip: 'Bạn cũng có thể tải tệp văn bản (txt) thay cho ảnh',
    steps: ['Chụp ảnh giấy tờ', 'Sắp xếp hạn và số tiền', 'Hỏi bằng ngôn ngữ của bạn'],
    gWeek: 'Tuần này', gMonth: 'Trong tháng', gLater: 'Sau này', gPast: '{n} khoản đã qua',
    err: {
      UNSUPPORTED_FILE: 'Chỉ tải lên được ảnh (jpg, png) hoặc tệp văn bản',
      EMPTY_QUESTION: 'Vui lòng nhập câu hỏi',
      NOT_FOUND_DOC: 'Không tìm thấy giấy tờ này',
      OCR_FAILED: 'Không đọc được chữ trong ảnh. Hãy chụp lại ở nơi đủ sáng',
      LLM_ERROR: 'Không tạo được câu trả lời. Vui lòng thử lại sau',
      SEARCH_ERROR: 'Tìm kiếm thất bại. Vui lòng thử lại sau',
      NETWORK: 'Có lỗi kết nối',
    },
  },
}

const saved = localStorage.getItem('lang')
export const state = reactive({ lang: saved || null })

export function setLang(code) {
  state.lang = code
  localStorage.setItem('lang', code)
  document.documentElement.lang = code
}

export const uiLang = computed(() => (M[state.lang] ? state.lang : 'en'))

export function t(key, vars) {
  const dict = M[uiLang.value]
  let v = key.split('.').reduce((o, k) => (o == null ? o : o[k]), dict)
  if (v == null) v = key.split('.').reduce((o, k) => (o == null ? o : o[k]), M.en)
  if (v == null) return key
  if (vars) for (const [k, val] of Object.entries(vars)) v = v.replace(`{${k}}`, val)
  return v
}

export function errText(code) {
  const dict = M[uiLang.value].err
  return dict[code] || dict.NETWORK
}

export function langName(code) {
  return ALL_LANGS.find((l) => l.code === code)?.name || code
}
