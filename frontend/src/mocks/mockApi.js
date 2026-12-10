// 목업: 명세서 4장 응답 형식 그대로. 서류 본문은 시연용 서류(data/demo_docs) 사본.
import uploadSample from './upload_sample.md?raw'

const raw = import.meta.glob('./docs/*.md', { query: '?raw', import: 'default', eager: true })

const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

function parseMd(src) {
  const s = src.replace(/\r\n/g, '\n')
  const m = s.match(/^---\n([\s\S]*?)\n---\n?([\s\S]*)$/)
  if (!m) return { meta: {}, text: s.trim() }
  const meta = {}
  for (const line of m[1].split('\n')) {
    const i = line.indexOf(':')
    if (i > 0) meta[line.slice(0, i).trim()] = line.slice(i + 1).trim()
  }
  return { meta, text: m[2].trim() }
}

// 추출기(Qwen) 결과 흉내
const FIELDS = {
  water_2026_12: { due_date: '2026-12-20', amount: 23450, method: '가상계좌 이체, 자동이체, 은행 창구' },
  gas_2026_11: { due_date: '2026-12-05', amount: 40320, method: null },
  health_ins_2026_11: { due_date: '2026-12-10', amount: 343340, method: '가상계좌 이체, 자동이체, 공단 지사 방문' },
  mgmt_fee_2026_11: { due_date: '2026-12-25', amount: 170520, method: '관리사무소 계좌 또는 자동이체' },
  hospital_appt_2026_12: { due_date: null, amount: null, method: null },
  school_winter_2026_12: { due_date: '2026-12-18', amount: null, method: null },
  electricity_2026_11: { due_date: '2026-12-18', amount: 35940, method: null },
}

// 제목 번역기(Qwen) 결과 흉내
const TITLE_TR = {
  water_2026_12: { en: 'Water and sewer bill (Dec 2026)', zh: '自来水及污水费缴费单（2026年12月）', vi: 'Hóa đơn tiền nước (tháng 12/2026)', ne: 'पानी र ढल शुल्क बिल (डिसेम्बर २०२६)', uz: 'Suv va kanalizatsiya toʻlovi (2026-yil dekabr)' },
  gas_2026_11: { en: 'City gas bill (Nov 2026)', zh: '城市燃气费账单（2026年11月）', vi: 'Hóa đơn tiền ga (tháng 11/2026)' },
  health_ins_2026_11: { en: 'National Health Insurance premium notice (Nov 2026)', zh: '国民健康保险费缴费通知（2026年11月）', vi: 'Thông báo phí bảo hiểm y tế (tháng 11/2026)' },
  mgmt_fee_2026_11: { en: 'Apartment maintenance fee (Nov 2026)', zh: '公寓管理费明细（2026年11月）', vi: 'Phí quản lý chung cư (tháng 11/2026)' },
  hospital_appt_2026_12: { en: 'Outpatient appointment notice', zh: '门诊预约通知', vi: 'Thông báo lịch hẹn khám ngoại trú' },
  school_winter_2026_12: { en: 'Winter vacation and childcare class notice', zh: '寒假及假期托管班通知', vi: 'Thông báo nghỉ đông và lớp trông trẻ' },
  electricity_2026_11: { en: 'Electricity bill (Nov 2026)', zh: '电费账单（2026年11月）', vi: 'Hóa đơn tiền điện (tháng 11/2026)' },
}

const docs = new Map()
for (const src of Object.values(raw)) {
  const { meta, text } = parseMd(src)
  docs.set(meta.doc_id, { ...meta, text, status: 'done' })
}

const uploads = new Map() // doc_id → {start, fail, payload}

function stageOf(u) {
  const s = (Date.now() - u.start) / 1000
  if (s < 1.5) return 'uploaded'
  if (s < 3.5) return 'reading'
  if (u.fail) return 'failed'
  if (s < 5) return 'extracting'
  if (s < 6.5) return 'indexing'
  return 'done'
}

function settle(id) {
  const u = uploads.get(id)
  if (!u) return
  const st = stageOf(u)
  if (st === 'done' && !docs.has(id)) docs.set(id, { ...u.payload, doc_id: id, status: 'done' })
  return st
}

const pad = (n) => String(n).padStart(2, '0')
function newId() {
  const d = new Date()
  return `upload_${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}_${pad(d.getHours())}${pad(d.getMinutes())}${pad(d.getSeconds())}`
}

function err(code, status) {
  const e = new Error(code)
  e.code = code
  e.status = status
  return e
}

export async function getDocuments() {
  await sleep(150)
  for (const id of uploads.keys()) settle(id)
  const list = [...docs.values()].map((d) => ({
    doc_id: d.doc_id, title: d.title, doc_type: d.doc_type,
    due_date: (FIELDS[d.fields_key || d.doc_id] || {}).due_date ?? null, status: 'done', stage: null,
  }))
  for (const [id, u] of uploads) {
    const st = stageOf(u)
    if (st === 'done') continue
    list.push(st === 'failed'
      ? { doc_id: id, title: null, doc_type: null, due_date: null, status: 'failed', stage: null }
      : { doc_id: id, title: null, doc_type: null, due_date: null, status: 'processing', stage: st })
  }
  return list.sort((a, b) => (b.doc_id.startsWith('upload_') ? 1 : 0) - (a.doc_id.startsWith('upload_') ? 1 : 0))
}

export async function postDocument(file) {
  await sleep(300)
  const ext = (file.name.split('.').pop() || '').toLowerCase()
  if (!['jpg', 'jpeg', 'png', 'md', 'txt'].includes(ext)) throw err('UNSUPPORTED_FILE', 400)
  let payload
  if (ext === 'md' || ext === 'txt') {
    const { meta, text } = parseMd(await file.text())
    payload = {
      title: meta.title || file.name.replace(/\.[^.]+$/, ''), doc_type: meta.doc_type || '안내문',
      issuer: meta.issuer || null, received_at: new Date().toISOString().slice(0, 10), text,
      fields_key: FIELDS[meta.doc_id] ? meta.doc_id : null,
    }
  } else {
    // 사진이면 판독 결과 대신 미리 준비한 예시 서류(전기요금)를 씀
    const { meta, text } = parseMd(uploadSample)
    payload = { ...meta, received_at: new Date().toISOString().slice(0, 10), text, fields_key: 'electricity_2026_11' }
  }
  const id = newId()
  uploads.set(id, { start: Date.now(), fail: /fail|blur/i.test(file.name), payload })
  return { doc_id: id, status: 'processing', stage: 'uploaded' }
}

export async function getDocument(docId) {
  await sleep(150)
  if (uploads.has(docId)) {
    const st = settle(docId)
    if (st === 'failed') return { doc_id: docId, status: 'failed', error: { code: 'OCR_FAILED', message: '사진의 글자를 읽지 못했습니다' } }
    if (st !== 'done') return { doc_id: docId, status: 'processing', stage: st }
  }
  const d = docs.get(docId)
  if (!d) throw err('NOT_FOUND_DOC', 404)
  const f = FIELDS[d.fields_key || d.doc_id] || {}
  return {
    doc_id: d.doc_id, status: 'done', title: d.title, doc_type: d.doc_type, issuer: d.issuer || null,
    received_at: d.received_at || null, text: d.text,
    fields: { due_date: f.due_date ?? null, amount: f.amount ?? null, method: f.method ?? null },
  }
}

// ---------- 질의응답 흉내 ----------
const TOPICS = [
  {
    key: 'water', doc: 'water_2026_12', quote: '납부기한: 2026년 12월 20일',
    words: ['nước', 'पानी', 'suv', '물', '수도', '水', 'water'],
    answer: {
      ko: '이번 달 물값(상하수도 요금 23,450원)은 2026년 12월 20일까지 내야 해요.',
      en: 'Your water bill this month (23,450 won) is due by December 20, 2026.',
      zh: '本月水费（23,450韩元）需在2026年12月20日前缴纳。',
      vi: 'Tiền nước tháng này (23.450 won) phải đóng trước ngày 20/12/2026.',
      ne: 'यस महिनाको पानीको बिल (२३,४५० वन) २०२६ डिसेम्बर २० सम्म तिर्नुपर्छ।',
      uz: 'Bu oygi suv puli (23 450 von) 2026-yil 20-dekabrgacha toʻlanishi kerak.',
    },
  },
  {
    key: 'hospital', doc: 'hospital_appt_2026_12',
    quote: '예약을 변경하거나 취소하려면 진료 전날 오후 5시까지 예약센터 031-555-0114로 전화하십시오.',
    words: ['khám', 'lịch hẹn', '병원', '예약', 'hospital', 'appointment', '医院', '预约'],
    answer: {
      ko: '진료 전날 오후 5시까지 예약센터(031-555-0114)에 전화하면 예약을 바꿀 수 있어요.',
      en: 'Call the reservation center (031-555-0114) by 5 PM the day before your appointment to change it.',
      zh: '请在就诊前一天下午5点前致电预约中心（031-555-0114）更改预约。',
      vi: 'Bạn gọi đến trung tâm đặt lịch (031-555-0114) trước 5 giờ chiều ngày hôm trước buổi khám để đổi lịch.',
    },
  },
  {
    key: 'school', doc: 'school_winter_2026_12', quote: '겨울방학 기간: 2027년 1월 1일 ~ 2027년 2월 28일',
    words: ['nghỉ đông', '방학', 'winter', 'vacation', '寒假'],
    answer: {
      ko: '겨울방학은 2027년 1월 1일부터 2월 28일까지예요.',
      en: 'Winter vacation runs from January 1 to February 28, 2027.',
      zh: '寒假时间为2027年1月1日至2月28日。',
      vi: 'Con bạn nghỉ đông từ ngày 1/1/2027 đến ngày 28/2/2027.',
    },
  },
  {
    // 여러 서류 근거 예시
    key: 'all', multi: [
      ['water_2026_12', '납부기한: 2026년 12월 20일'],
      ['mgmt_fee_2026_11', '납부 마감일: 2026년 12월 25일'],
      ['health_ins_2026_11', '납부기한: 2026년 12월 10일'],
    ],
    words: ['tất cả', '모두', '전부', 'all bills', '所有', '全部'],
    answer: {
      ko: '이번 달에 낼 것: 건강보험료(12월 10일까지), 물값(12월 20일까지), 관리비(12월 25일까지).',
      en: 'Due this month: health insurance (by Dec 10), water (by Dec 20), and maintenance fee (by Dec 25).',
      zh: '本月需缴：健康保险费（12月10日前）、水费（12月20日前）、管理费（12月25日前）。',
      vi: 'Tháng này cần nộp: bảo hiểm y tế (trước 10/12), tiền nước (trước 20/12), phí quản lý (trước 25/12).',
    },
  },
]
// 기본 /ask는 못 찾고 Agent만 찾는 예시 (목업에서 Agent 버튼 확인용)
const AGENT_ONLY = {
  key: 'gas', doc: 'gas_2026_11', quote: '납부 마감일: 2026년 12월 5일',
  words: ['ga', 'gas', '가스', '燃气', '煤气'],
  answer: {
    ko: '도시가스 요금(40,320원)은 2026년 12월 5일까지 내야 해요.',
    en: 'The city gas bill (40,320 won) was due by December 5, 2026.',
    zh: '城市燃气费（40,320韩元）缴费截止日为2026年12月5日。',
    vi: 'Tiền ga (40.320 won) phải nộp trước ngày 5/12/2026.',
  },
}

const NOT_FOUND = {
  ko: '서류에서 이 내용을 찾지 못했어요.',
  en: "I couldn't find this in your documents.",
  zh: '在文件中没有找到相关内容。',
  vi: 'Không tìm thấy nội dung này trong giấy tờ của bạn.',
  ne: 'तपाईंको कागजातमा यो जानकारी भेटिएन।',
  uz: 'Hujjatlaringizda bu maʼlumot topilmadi.',
}

function cite(docId, quote) {
  const d = docs.get(docId)
  const start = d.text.indexOf(quote)
  return { doc_id: docId, title: d.title, quote, start, end: start + quote.length }
}

function match(topic, q, docId) {
  const docsOf = topic.multi ? topic.multi.map((m) => m[0]) : [topic.doc]
  if (docId && !docsOf.includes(docId)) return false
  const lq = q.toLowerCase()
  return topic.words.some((w) => (w.length <= 3 && /^[a-z]+$/.test(w) ? new RegExp(`\\b${w}\\b`).test(lq) : lq.includes(w)))
}

function build(topic, lang) {
  return {
    answer: topic.answer[lang] || topic.answer.en,
    not_found: false,
    citations: topic.multi ? topic.multi.map(([d, q]) => cite(d, q)) : [cite(topic.doc, topic.quote)],
  }
}

function notFound(lang) {
  return { answer: NOT_FOUND[lang] || NOT_FOUND.en, not_found: true, citations: [] }
}

export async function ask({ question, lang, doc_id }) {
  if (!question || !question.trim()) throw err('EMPTY_QUESTION', 400)
  await sleep(1500)
  if (/dog|chó|강아지|狗|कुकुर/i.test(question)) return notFound(lang)
  const topic = TOPICS.find((tp) => match(tp, question, doc_id))
  return topic ? build(topic, lang) : notFound(lang)
}

export async function askAgent({ question, lang, doc_id }) {
  if (!question || !question.trim()) throw err('EMPTY_QUESTION', 400)
  await sleep(5000) // 실제는 약 45초
  if (/dog|chó|강아지|狗|कुकुर/i.test(question)) return notFound(lang)
  const topic = [...TOPICS, AGENT_ONLY].find((tp) => match(tp, question, doc_id))
  return topic ? build(topic, lang) : notFound(lang)
}

export async function getDeadlines(lang) {
  await sleep(200)
  for (const id of uploads.keys()) settle(id)
  const today = new Date()
  today.setHours(0, 0, 0, 0)
  const rows = []
  for (const d of docs.values()) {
    const key = d.fields_key || d.doc_id
    const f = FIELDS[key]
    if (!f || !f.due_date) continue
    const due = new Date(f.due_date + 'T00:00:00')
    const tr = TITLE_TR[key] || {}
    rows.push({
      doc_id: d.doc_id, title: d.title,
      title_translated: lang === 'ko' ? d.title : tr[lang] || tr.en || d.title,
      due_date: f.due_date, days_left: Math.round((due - today) / 86400000), amount: f.amount,
    })
  }
  return rows.sort((a, b) => a.days_left - b.days_left)
}
