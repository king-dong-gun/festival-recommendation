// 커뮤니티 목록 · 게시글 상세 · 글쓰기 공통 (account.js, festival.js 다음에 로드)
// 실제 화면: GET /api/posts/ (category, festival, author=me, search, ordering), /api/posts/<id>/, /like/, /comments/
lines.photo = '<rect x="3" y="5" width="18" height="15" rx="3"/><circle cx="9" cy="10.5" r="2"/><path d="m21 16-5-5-9 9"/>'
lines.plus = '<path d="M12 5v14M5 12h14"/>'
lines.trash = '<path d="M4 7h16M9 7V4h6v3m-8 0 1 13h8l1-13"/>'
lines.reply = '<path d="M9 14 4 9l5-5"/><path d="M4 9h10a6 6 0 0 1 6 6v4"/>'
lines.more = '<circle cx="5" cy="12" r="1.6"/><circle cx="12" cy="12" r="1.6"/><circle cx="19" cy="12" r="1.6"/>'
lines.warn = '<path d="M12 3 2 20h20Z"/><path d="M12 10v4m0 3h.01"/>'

const fest = id => festivals.find(f => f.id === id)
const img = id => fest(id).image_url

// 예시 회원 (축제러버 = 로그인한 나)
const PEOPLE = {
  축제러버: '', 별빛산책: 'p', 서울토박이: 'b', 겨울여행자: 'g', 바다곰: 'y',
}
const avatar = (nick, cls = '') => `<span class="avatar ${PEOPLE[nick] || ''} ${cls}">${nick[0]}</span>`

// 예시 게시글: category review(축제 후기, festival 필수) / free(자유, festival 없음)
const POSTS = [
  { id: 101, category: 'review', festival: 845, author: '별빛산책', date: '2026.12.19', likes: 24, comments: 5, liked: true,
    title: '퇴근하고 들렀는데 청계천이 완전 다른 곳 같았어요',
    content: '7시쯤 갔는데 사람은 많았지만 줄 서서 볼 정도는 아니었어요. 청계광장에서 시작해서 삼일교 쪽으로 걸어 내려가면서 보는 걸 추천해요.\n\n4구역 미디어아트가 제일 예뻤고, 중간중간 포토존이 많아서 사진 찍기 좋아요. 다리 위에서 내려다보면 등이 한 줄로 이어져서 사진이 정말 잘 나와요.\n\n저녁엔 바람이 꽤 차니까 목도리 꼭 챙기세요. 근처 편의점에서 핫팩도 팔아요.',
    images: [845, 850, 854] },
  { id: 102, category: 'review', festival: 854, author: '별빛산책', date: '2026.12.18', likes: 52, comments: 4,
    title: 'DDP 미디어파사드 시간표 정리해 봤어요',
    content: '매시 정각과 30분에 10분씩 해요. 정각 회차가 사람이 훨씬 많으니 30분 회차를 노리세요. 동대문역사문화공원역 1번 출구로 나오면 바로예요.',
    images: [854] },
  { id: 103, category: 'review', festival: 830, author: '겨울여행자', date: '2026.12.17', likes: 37, comments: 5,
    title: '해운대 빛축제, 구남로 쪽이 제일 예뻐요',
    content: '해변 쪽보다 구남로 거리가 조명이 촘촘해요. 해운대역에서 해변까지 걸어가면서 보고, 마지막에 바다 보면서 마무리하면 딱이에요.',
    images: [830, 838] },
  { id: 104, category: 'free', author: '축제러버', date: '2026.12.16', likes: 8, comments: 6,
    title: '12월 말에 갈 만한 겨울 축제 추천해 주세요',
    content: '크리스마스 연휴에 1박 2일로 다녀오려고 해요. 서울에서 3시간 안쪽이면 좋겠고, 눈이나 얼음 관련 축제면 더 좋아요!' },
  { id: 105, category: 'review', festival: 845, author: '서울토박이', date: '2026.12.15', likes: 11, comments: 0,
    title: '아이랑 가기 좋아요',
    content: '한지 등 만들기 체험이 있어서 아이가 좋아했어요. 유모차 끌고 다니기에도 길이 넓어서 괜찮았어요. 저녁엔 꽤 추우니 따뜻하게 입고 가세요.' },
  { id: 106, category: 'free', author: '서울토박이', date: '2026.12.14', likes: 15, comments: 3,
    title: '빛초롱축제 갈 때 주차 팁 공유해요',
    content: '청계천 근처는 주차가 거의 불가능해요. 을지로 쪽 공영주차장에 대고 10분 정도 걸어가는 게 제일 편했어요. 대중교통 추천!' },
  { id: 107, category: 'review', festival: 839, author: '축제러버', date: '2026.12.12', likes: 19, comments: 2,
    title: '양평 빙송어축제 맨손 잡기 성공했어요',
    content: '맨손 잡기는 생각보다 물이 차가워서 10초도 버티기 힘들었는데 결국 두 마리 잡았어요. 잡은 송어는 바로 옆에서 구워 줘요.',
    images: [839] },
  { id: 108, category: 'review', festival: 856, author: '겨울여행자', date: '2026.12.20', likes: 9, comments: 1,
    title: '온천천 빛축제 산책 코스',
    content: '명륜역에서 시작해서 동래역까지 걸으면 40분쯤 걸려요. 중간에 카페가 많아서 쉬어 가기 좋아요.',
    images: [856] },
  { id: 109, category: 'free', author: '바다곰', date: '2026.12.20', likes: 21, comments: 9,
    title: '해맞이 어디로 가세요? 간절곶 vs 향일암',
    content: '올해 첫 해돋이 보러 가려는데 두 곳 다 가 보신 분 계신가요? 사람 많은 정도랑 주차가 궁금해요.' },
  { id: 110, category: 'review', festival: 861, author: '축제러버', date: '2026.12.20', likes: 4, comments: 0,
    title: '한강페스티벌 첫날 다녀왔어요',
    content: '여의도 한강공원 쪽 푸드트럭이 많아서 저녁 먹기 좋았어요. 불꽃은 8시 반에 시작해요.',
    images: [861, 762] },
  { id: 111, category: 'review', festival: 845, author: '바다곰', date: '2026.12.13', likes: 6, comments: 1,
    title: '첫 주말 다녀온 후기',
    content: '개막 첫 주말이라 사람이 정말 많았어요. 사진은 거의 못 찍었지만 분위기는 최고였어요. 평일에 다시 가 보려고요.' },
]
const MY_POSTS = POSTS.filter(p => p.author === ME.nickname)
const CATEGORY = { review: '축제 후기', free: '자유' }

const excerpt = s => s.replace(/\n+/g, ' ').slice(0, 100) + (s.length > 100 ? '…' : '')

// 목록 한 줄: 분류·축제 / 제목 / 내용 앞 100자 / 작성자·날짜·좋아요·댓글 / 대표 사진(+장수)
function postRow(p) {
  const f = p.festival && fest(p.festival)
  const pics = p.images || []
  return `<button class="post-row" data-href="post.html">
    <span class="body">
      <span class="labels"><span class="cat ${p.category}">${CATEGORY[p.category]}</span>${f ? `<span class="fest-chip">${icon('pin')}${f.title}</span>` : ''}</span>
      <strong>${p.title}</strong>
      <span class="ex">${excerpt(p.content)}</span>
      <span class="foot">${avatar(p.author, 'sm')}<b>${p.author}</b><span>${p.date}</span><span class="dot"></span><span class="cnt${p.liked ? ' on' : ''}">${icon('heart')}${p.likes}</span><span class="cnt">${icon('chat')}${p.comments}</span></span>
    </span>
    ${pics.length ? `<span class="thumb"><img src="${img(pics[0])}" alt="" loading="lazy">${pics.length > 1 ? `<i>+${pics.length - 1}</i>` : ''}</span>` : ''}
  </button>`
}

// 후기에 붙는 축제 카드 (DB 축제 사진)
function festCard(f, action = '축제 보기') {
  return `<button class="fest-card" data-href="detail.html">
    <img src="${f.image_url}" alt="">
    <span class="info"><span class="status" data-status="${statusOf(f)}">${statusOf(f)}</span><strong>${f.title}</strong>
      <span class="meta">${icon('calendar')}${dates(f)}</span><span class="meta">${icon('pin')}${f.address}</span></span>
    <span class="go">${action}${icon('right')}</span>
  </button>`
}

// 작은 줄 (오른쪽 칸 "인기 글", 마이페이지 "내가 쓴 후기")
function postLine(p, showFest = true) {
  const f = p.festival && fest(p.festival)
  return `<button class="post-line" data-href="post.html">
    ${p.images ? `<img src="${img(p.images[0])}" alt="">` : `<span class="noimg">${icon('chat')}</span>`}
    <span><strong>${p.title}</strong><span class="meta">${showFest && f ? f.title + ' · ' : ''}${p.date}</span>
    <span class="cnts"><span>${icon('heart')}${p.likes}</span><span>${icon('chat')}${p.comments}</span></span></span>
  </button>`
}
