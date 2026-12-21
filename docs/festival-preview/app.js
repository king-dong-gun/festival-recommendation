const $ = selector => document.querySelector(selector)
const themes = ['전체','야경','먹거리','꽃·자연','전통·역사','음악·공연','체험·가족','바다·물','겨울']
const today = '2026-12-21'
const months = []
const first = festivals.map(f=>f.start_date).sort()[0]
const last = festivals.map(f=>f.end_date).sort().at(-1)
for (let d=new Date(first.slice(0,7)+'-01'); d<=new Date(last); d.setUTCMonth(d.getUTCMonth()+1)){
  months.push(d.toISOString().slice(0,7))
}
const label = m => m.slice(0,4)+'년 '+Number(m.slice(5))+'월'
const items = (el, list, format) => list.forEach(x=>el.add(new Option(format(x),x)))
items($('#region'), [...new Set(festivals.map(f=>f.region))].sort(), x=>x)
items($('#month'),months,label)
let page='home', theme=0, picked='', month=today.slice(0,7)
let saved=new Set()
try { saved=new Set(JSON.parse(localStorage.getItem('festival-demo-saved')||'[]')) } catch {}
const statusOf = f => f.end_date < today ? '종료' : f.start_date > today ? '예정' : '진행 중'
const dates = f => (f.start_date+(f.end_date===f.start_date?'':' ~ '+f.end_date.slice(f.start_date.slice(0,4)===f.end_date.slice(0,4)?5:0))).replaceAll('-','.')
const place = f => f.region+' '+f.address.split(' ')[1]
const onDay=(f,d)=>f.start_date<=d && f.end_date>=d
const inMonth=(f,m)=>f.start_date.slice(0,7)<=m && f.end_date.slice(0,7)>=m
const heart=f=>`<button class="heart" data-save="${f.id}" aria-label="${f.title} 찜" aria-pressed="${saved.has(f.id)}">${icon('heart')}</button>`
const state=f=>`<span class="status" data-status="${statusOf(f)}">${statusOf(f)}</span>`
function photo(f){
  return `<img src="${f.image_url || 'hero.png'}" alt="" loading="lazy">`
}
document.addEventListener('error', e=>{
  const img=e.target
  if(img instanceof HTMLImageElement && img.getAttribute('src')!=='hero.png'){
    img.src='hero.png'
  }
},true)
function card(f){
  return `<article>
    <button class="card" data-id="${f.id}">
      <span class="cover">${photo(f)}${state(f)}</span>
      <strong>${f.title}</strong>
      <span class="meta">${icon('pin')}${place(f)}</span>
      <span class="meta">${icon('calendar')}${dates(f)}</span>
    </button>${heart(f)}
  </article>`
}
function render(){
  const home=page==='home', search=page==='search', cal=page==='calendar'
  document.body.dataset.view=page
  document.querySelectorAll('nav button, .saved').forEach(el=>el.setAttribute('aria-current',el.dataset.page===page?'page':'false'))
  $('.saved b').hidden=!saved.size
  $('.saved b').textContent=saved.size
  $('#calendar').hidden=!cal
  $('#themes').innerHTML=themes.map((t,i)=>`<button data-theme="${i}" aria-pressed="${theme===i}">${icon(t)}${t}</button>`).join('')
  const word=$('#term').value.trim().replaceAll(' ','')
  const region=$('#region').value, date=$('#month').value
  let list=festivals, title='지금 열리는 축제'
  if(home) list=list.filter(f=>onDay(f,today)).slice(0,8)
  if(search){
    list=list.filter(f=>(!theme||f.tags.includes(theme)) && (!date||inMonth(f,date)) && (!region||f.region===region) &&
      (f.title+f.address+f.region).replaceAll(' ','').includes(word))
    title=(themes[theme]+' 축제')
  }
  if(page==='saved'){
    list=list.filter(f=>saved.has(f.id))
    title='찜한 축제'
  }
  if(cal){
    renderMonth()
    list=list.filter(f=>picked?onDay(f,picked):inMonth(f,month))
    title=picked?Number(month.slice(-2))+'월 '+Number(picked.slice(-2))+'일 축제':'이달의 축제'
  }
  $('.title h2').innerHTML=title+(home?'':' <em>'+list.length+'</em>')
  $('#action').innerHTML=home?'전체보기 '+icon('right'):search?'필터 초기화':cal?(picked?'이달 전체':'이번 달'):'축제 찾기 '+icon('right')
  $('#cards').innerHTML=list.map(card).join('') || '<p class="empty">'+(page==='saved'?'축제 사진의 하트를 눌러 가고 싶은 곳을 모아보세요.':'해당 조건에 맞는 축제가 없어요. 다른 날짜나 지역을 선택해 보세요.')+'</p>'
}
function renderMonth(){
  $('.months h2').textContent=label(month)
  $('#prev').disabled=month===months[0]
  $('#next').disabled=month===months.at(-1)
  const [y,m]=month.split('-').map(Number)
  let html='일월화수목금토'.split('').map(w=>'<b>'+w+'</b>').join('')
  html+='<span></span>'.repeat(new Date(y,m-1,1).getDay())
  for(let i=1;i<=new Date(y,m,0).getDate();i++){
    const d=month+'-'+String(i).padStart(2,'0')
    const count=festivals.filter(f=>onDay(f,d)).length
    html+=`<button data-day="${d}" aria-pressed="${picked===d}" ${count?'':'disabled'}>${i}<small>${count?count+'개':''}</small></button>`
  }
  $('.days').innerHTML=html
}
function openCard(id){
  const f=festivals.find(f=>f.id===id)
  const dialog=$('#details')
  dialog.innerHTML=`<button class="close" aria-label="닫기">${icon('close')}</button>
    ${photo(f)}
    <div>${state(f)}<h2>${f.title}</h2>${heart(f)}
    <p class="meta">${icon('calendar')}${dates(f)}</p><p class="meta">${icon('pin')}${f.address}</p>
    <p class="description"></p><a target="_blank" rel="noopener" href="https://map.naver.com/p/search/${encodeURIComponent(f.address)}">네이버 지도에서 보기 ↗</a></div>`
  dialog.querySelector('.description').textContent=f.overview
  dialog.showModal()
  dialog.scrollTop=0
}
function show(next,reset=false){
  if(reset){ $('#search').reset(); theme=0; month=today.slice(0,7); picked='' }
  page=next
  render()
  window.scrollTo(0,0)
}
$('#search').onsubmit=e=>{e.preventDefault();show('search')}
$('#action').onclick=()=>{
  if(page==='calendar'){
    if(!picked) month=today.slice(0,7)
    picked=''
    render()
  }else show('search',true)
}
document.addEventListener('click',e=>{
  const btn=e.target.closest('button')
  if(e.target===$('#details')||btn?.classList.contains('close')) return $('#details').close()
  if(!btn)return
  const data=btn.dataset
  if(data.page) show(data.page,true)
  if(data.theme){theme=Number(data.theme);show('search')}
  if(data.id) openCard(Number(data.id))
  if(data.save){
    const id=Number(data.save)
    if(saved.has(id))saved.delete(id)
    else saved.add(id)
    try{localStorage.setItem('festival-demo-saved',JSON.stringify([...saved]))}catch{}
    btn.setAttribute('aria-pressed',saved.has(id))
    render()
  }
  if(data.day){picked=picked===data.day?'':data.day;render()}
  if(btn.id==='next'||btn.id==='prev'){
    month=months[months.indexOf(month)+(btn.id==='next'?1:-1)]
    picked=''
    render()
  }
})
render()
