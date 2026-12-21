// 로그인·회원가입·로그인 후 화면 공통 스크립트 (icons.js, data.js 다음에 로드)
lines.user = '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>'
lines.lock = '<rect x="4" y="10" width="16" height="11" rx="3"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/>'
lines.logout = '<path d="M15 4h3a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-3M10 17l-5-5 5-5M5 12h11"/>'

const TODAY = '2026-12-21'
const THEMES = ['전체', '야경', '먹거리', '꽃·자연', '전통·역사', '음악·공연', '체험·가족', '바다·물', '겨울']  // 인덱스 = 태그 id
const REGIONS = ['서울', '부산', '대구', '인천', '광주', '대전', '울산', '세종', '경기', '강원', '충북', '충남', '전북', '전남', '경북', '경남', '제주']
const ME = { nickname: '축제러버', email: 'festival@example.com', regions: ['서울', '부산'], tags: [1, 8] }  // 예시 회원
const LOGGED_IN = document.body.dataset.auth === 'user'

// ── 헤더 (index.html과 같은 구조 + 오른쪽 로그인/프로필)
document.querySelector('header').innerHTML = `
  <div class="wrap bar">
    <button class="brand" data-href="${LOGGED_IN ? 'home-user.html' : 'index.html'}"><span data-icon="logo"></span>축제어때</button>
    <nav aria-label="메인 메뉴">
      <button data-href="${LOGGED_IN ? 'home-user.html' : 'index.html'}" aria-current="${document.body.dataset.nav === 'home' ? 'page' : 'false'}">홈</button>
      <button data-href="search.html" aria-current="${document.body.dataset.nav === 'search' ? 'page' : 'false'}">축제 찾기</button>
      <button data-href="explore.html" aria-current="${document.body.dataset.nav === 'explore' ? 'page' : 'false'}">축제 둘러보기</button>
      <button data-href="community.html" aria-current="${document.body.dataset.nav === 'community' ? 'page' : 'false'}">커뮤니티</button>
    </nav>
    <div class="acct">
      <button class="saved" data-href="${LOGGED_IN ? 'mypage.html' : 'login.html'}"><span data-icon="heart"></span><span>찜한 축제</span>${LOGGED_IN ? '<b>3</b>' : ''}</button>
      ${LOGGED_IN
        ? `<button class="profile" data-href="mypage.html" aria-current="${document.body.dataset.nav === 'mypage' ? 'page' : 'false'}"><span class="avatar">${ME.nickname[0]}</span>${ME.nickname}님<span data-icon="down"></span></button>`
        : '<button class="login-btn" data-href="login.html">로그인</button>'}
    </div>
  </div>`

// ── 공통 조각
const statusOf = f => f.end_date < TODAY ? '종료' : f.start_date > TODAY ? '예정' : '진행 중'
const dates = f => (f.start_date + (f.end_date === f.start_date ? '' : ' ~ ' + f.end_date.slice(f.start_date.slice(0, 4) === f.end_date.slice(0, 4) ? 5 : 0))).replaceAll('-', '.')
const place = f => f.region + (f.address ? ' ' + (f.address.split(' ')[1] || '') : '')
const dayDiff = (a, b) => Math.round((new Date(a) - new Date(b)) / 86400000)
function card(f, reasons) {
  return `<article>
    <button class="card" data-href="detail.html">
      <span class="cover"><img src="${f.image_url || 'hero.png'}" alt="" loading="lazy"><span class="status" data-status="${statusOf(f)}">${statusOf(f)}</span></span>
      <strong>${f.title}</strong>
      <span class="meta">${icon('pin')}${place(f)}</span>
      <span class="meta">${icon('calendar')}${dates(f)}</span>
      ${reasons ? `<span class="reasons">${reasons.map(([k, t]) => `<span class="reason ${k}">${t}</span>`).join('')}</span>` : ''}
    </button>
    <button class="heart" aria-label="${f.title} 찜" aria-pressed="${[845, 854, 856].includes(f.id)}">${icon('heart')}</button>
  </article>`
}

// 백엔드 추천과 같은 점수 규칙 (지역 +3, 테마 1개당 +2, 진행 중·7일 이내 +2, 30일 이내 +1)
function recommend(pref, limit) {
  return festivals.filter(f => f.end_date >= TODAY).map(f => {
    let score = 0; const reasons = []
    if (pref.regions.includes(f.region)) { score += 3; reasons.push(['r', f.region]) }
    f.tags.filter(t => pref.tags.includes(t)).forEach(t => { score += 2; reasons.push(['t', '#' + THEMES[t]]) })
    const d = dayDiff(f.start_date, TODAY)
    if (statusOf(f) === '진행 중') { score += 2; reasons.push(['d', '진행 중']) }
    else if (d <= 7) { score += 2; reasons.push(['d', d + '일 후 시작']) }
    else if (d <= 30) { score += 1; reasons.push(['d', d + '일 후 시작']) }
    return { f, score, reasons }
  }).sort((a, b) => b.score - a.score || a.f.start_date.localeCompare(b.f.start_date)).slice(0, limit)
}

// ── 선택 칩 (최대 3개)
function chipGroup(el, max, counterEl) {
  const sync = () => {
    const on = el.querySelectorAll('[aria-pressed=true]').length
    el.querySelectorAll('button').forEach(b => { b.disabled = on >= max && b.getAttribute('aria-pressed') !== 'true' })
    if (counterEl) counterEl.innerHTML = `<b>${on}</b> / ${max}개 선택`
  }
  el.addEventListener('click', e => {
    const b = e.target.closest('button'); if (!b) return
    b.setAttribute('aria-pressed', b.getAttribute('aria-pressed') !== 'true'); sync()
  })
  sync()
}
function regionChips(el, selected) {
  el.innerHTML = REGIONS.map(r => `<button type="button" class="chip" aria-pressed="${selected.includes(r)}">${r}</button>`).join('')
}
function themeChips(el, selected) {
  el.innerHTML = THEMES.slice(1).map((t, i) => `<button type="button" aria-pressed="${selected.includes(i + 1)}">${icon(t)}${t}</button>`).join('')
}

// ── 이동 (시안이라 화면끼리만 연결)
document.addEventListener('click', e => {
  // 비로그인으로 찜·좋아요·글쓰기를 누르면 로그인 안내 (캡처: 아무 화면#need-login)
  if (!LOGGED_IN && e.target.closest('.heart, .like-btn, [data-need-login]')) { e.preventDefault(); return openModal('need-login') }
  const heart = e.target.closest('.heart, .like-btn')
  if (heart) return heart.setAttribute('aria-pressed', heart.getAttribute('aria-pressed') !== 'true')
  const opener = e.target.closest('[data-modal]')
  if (opener) { e.preventDefault(); return openModal(opener.dataset.modal, opener.dataset.step) }
  const jump = e.target.closest('[data-show]')
  if (jump) { e.preventDefault(); return showStep(jump.closest('dialog, .figma-modal'), jump.dataset.show) }
  if (e.target.closest('.figma-backdrop') || e.target.closest('.figma-modal .close, .figma-modal [data-close]')) return closeCapture()
  const dialog = e.target.closest('dialog')
  if (dialog && (e.target === dialog || e.target.closest('.close, [data-close]'))) return dialog.close()  // 바깥(배경) 클릭·닫기 버튼
  const el = e.target.closest('[data-href]')
  if (el) location.href = el.dataset.href
})
document.addEventListener('submit', e => {
  e.preventDefault()
  const f = e.target
  if (f.dataset.goto) showStep(f.closest('dialog, .figma-modal'), f.dataset.goto)   // 모달 안 다음 단계
  else if (f.dataset.close) f.closest('.figma-modal') ? closeCapture() : f.closest('dialog').close()
  else if (f.dataset.next) location.href = f.dataset.next
})

// ── 모달: <dialog id="modal-이름"> 안의 data-step 중 하나만 보여 줌
function showStep(dialog, name) {
  const steps = [...dialog.querySelectorAll('[data-step]')]
  if (!steps.length) return
  const cur = steps.find(s => s.dataset.step === name) || steps[0]
  steps.forEach(s => s.classList.toggle('show', s === cur))
  dialog.querySelectorAll('.tabs [data-tab]').forEach(t => t.setAttribute('aria-current', cur.dataset.step.startsWith(t.dataset.tab) ? 'page' : 'false'))
  dialog.scrollTop = 0
}
function openModal(name, step, forCapture) {
  const dialog = document.getElementById('modal-' + name)
  if (!dialog) return
  dialog.querySelectorAll('form').forEach(f => f.reset())
  showStep(dialog, step)
  if (!forCapture) return dialog.open || dialog.showModal()
  // Figma 캡처용: <dialog>(top layer)는 html.to.design이 못 읽어서, 내용을 평범한 div로 복사해 화면 위에 올림
  closeCapture()
  const backdrop = document.createElement('div')
  backdrop.className = 'figma-backdrop'
  const box = document.createElement('div')
  box.className = 'modal figma-modal'
  box.innerHTML = dialog.innerHTML
  document.body.classList.add('capture')
  document.body.append(backdrop, box)
}
function closeCapture() {
  document.querySelectorAll('.figma-backdrop, .figma-modal').forEach(el => el.remove())
  document.body.classList.remove('capture')
}

// ── 로그인 필요 안내 모달 (모든 화면 공통, 스타일은 account.css)
document.body.insertAdjacentHTML('beforeend', `
  <dialog class="modal" id="modal-need-login" aria-labelledby="need-login-title">
    <div>
      <button class="close" aria-label="닫기" data-icon="close"></button>
      <div class="confirm">
        <span class="ic info" data-icon="heart"></span>
        <strong id="need-login-title">로그인이 필요해요</strong>
        <p>찜, 좋아요, 후기 쓰기는 로그인한 뒤에 할 수 있어요.<br>가입하면 선호에 맞춘 축제도 추천해 드려요.</p>
      </div>
      <div class="btn-row"><button class="line" data-href="signup.html">회원가입</button><button class="solid" data-href="login.html">로그인</button></div>
    </div>
  </dialog>`)

window.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('[data-icon]').forEach(el => el.innerHTML = icon(el.dataset.icon))
  document.querySelectorAll('[data-region-chips]').forEach(el => { regionChips(el, el.dataset.regionChips ? ME.regions : []); chipGroup(el, 3, document.getElementById(el.dataset.counter)) })
  document.querySelectorAll('[data-theme-chips]').forEach(el => { themeChips(el, el.dataset.themeChips ? ME.tags : []); chipGroup(el, 3, document.getElementById(el.dataset.counter)) })
  const all = document.getElementById('agree-all')
  if (all) {
    const items = [...document.querySelectorAll('.agree input:not(#agree-all)')]
    all.onchange = () => items.forEach(i => { i.checked = all.checked })
    items.forEach(i => i.onchange = () => { all.checked = items.every(x => x.checked) })
  }
  if (window.pageInit) window.pageInit()
  // Figma 캡처용: 주소 끝에 #모달이름 또는 #모달이름:단계 (예: login.html#find:pw-new)
  const [m, st] = location.hash.slice(1).split(':')
  if (m) openModal(m, st, true)
})
