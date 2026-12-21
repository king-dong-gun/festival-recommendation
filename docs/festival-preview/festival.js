// 축제 찾기 · 둘러보기 · 상세 공통 (account.js 다음에 로드)
lines.map = '<path d="m9 4-6 2.5v13.5l6-2.5 6 2.5 6-2.5V4l-6 2.5Z"/><path d="M9 4v13.5m6-11v13.5"/>'
lines.share = '<circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="m8.6 13.5 6.8 4m0-11-6.8 4"/>'
lines.edit = '<path d="M4 20h4L19 9l-4-4L4 16Z"/><path d="m13.5 6.5 4 4"/>'
lines.chat = '<path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12Z"/>'
lines.thumb = '<path d="M7 11v9H4v-9Zm0 0 4-8a2.5 2.5 0 0 1 2.5 2.5V9h5a2 2 0 0 1 2 2.3l-1.2 7A2 2 0 0 1 17.3 20H7"/>'
lines.sort = '<path d="M7 4v16m0 0-3-3m3 3 3-3M17 20V4m0 0-3 3m3-3 3 3"/>'
lines.info = '<circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-8h.01"/>'
lines.tag = '<path d="M3 12V4h8l10 10-8 8Z"/><circle cx="7.5" cy="8" r="1.5"/>'
lines.route = '<circle cx="6" cy="19" r="2.5"/><circle cx="18" cy="5" r="2.5"/><path d="M8.5 19H17a3.5 3.5 0 0 0 0-7H7a3.5 3.5 0 0 1 0-7h8.5"/>'

// 실제 DB 기준 시·도별 축제 수 (GET /api/regions/stats/ 결과, 2026-12-21)
const REGION_STATS = { 서울: 192, 부산: 69, 대구: 18, 인천: 27, 광주: 20, 대전: 18, 울산: 17, 세종: 7, 경기: 122, 강원: 76, 충북: 28, 충남: 51, 전북: 52, 전남: 47, 경북: 66, 경남: 51, 제주: 27 }

// 목록 한 줄 (사진 + 상태 + 이름 + 날짜)
function row(f) {
  return `<button class="row" data-href="detail.html"><img src="${f.image_url || 'hero.png'}" alt=""><span><span class="status" data-status="${statusOf(f)}">${statusOf(f)}</span><strong>${f.title}</strong><span class="meta">${icon('pin')}${place(f)}</span><span class="meta">${icon('calendar')}${dates(f)}</span></span></button>`
}
// 지도 색: 축제 수가 많을수록 진하게
function heat(n, max) {
  const t = Math.min(1, n / max)
  const stops = [[255, 240, 230], [255, 180, 143], [250, 85, 44], [198, 58, 23]]
  const p = t * (stops.length - 1), i = Math.min(stops.length - 2, Math.floor(p)), k = p - i
  return 'rgb(' + stops[i].map((c, j) => Math.round(c + (stops[i + 1][j] - c) * k)).join(',') + ')'
}
