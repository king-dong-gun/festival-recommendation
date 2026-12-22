const lines = {
  heart:
    '<path d="M20.6 5.9a5.5 5.5 0 0 0-7.8 0l-.8.9-.8-.9a5.5 5.5 0 0 0-7.8 7.8l8.6 8 8.6-8a5.5 5.5 0 0 0 0-7.8Z"/>',
  pin: '<path d="M20 10c0 6-8 12-8 12S4 16 4 10a8 8 0 1 1 16 0Z"/><circle cx="12" cy="10" r="2.8"/>',
  calendar:
    '<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M7.5 3v4m9-4v4M3 10h18M8 14h2m4 0h2m-8 3.5h2"/>',
  search: '<circle cx="10.5" cy="10.5" r="7.5"/><path d="m16 16 5 5"/>',
  down: '<path d="m6 9 6 6 6-6"/>',
  right: '<path d="m9 5 7 7-7 7"/>',
  left: '<path d="m15 5-7 7 7 7"/>',
  close: '<path d="m6 6 12 12M6 18 18 6"/>',
  send: '<path d="M12 19V5m-6 6 6-6 6 6"/>',
  refresh: '<path d="M4 12a8 8 0 1 0 2.4-5.7M4 4v4h4"/>',
  link: '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1"/><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
  upload: '<path d="M12 15V3m-5 5 5-5 5 5M5 13v6a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-6"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/>',
  ticket: '<path d="M3 7h18v3.5a1.5 1.5 0 0 0 0 3V17H3v-3.5a1.5 1.5 0 0 0 0-3Z"/><path d="M14 7v10" stroke-dasharray="2 2"/>',
  flag: '<path d="M5 21V4m0 0h12l-2.5 4L17 12H5"/>',
  phone:
    '<path d="M6 3h3l2 5-2.5 1.5a11 11 0 0 0 6 6L16 13l5 2v3a2 2 0 0 1-2 2A17 17 0 0 1 4 5a2 2 0 0 1 2-2Z"/>',
}
const petals = (count, shape, x = 24, y = 24) =>
  Array.from(
    { length: count },
    (_, i) => '<g transform="rotate(' + (360 * i) / count + ' ' + x + ' ' + y + ')">' + shape + '</g>',
  ).join('')
const art = {
  logo:
    '<g fill="#ff582e">' +
    petals(8, '<path d="M24 18C23 12 15 3 24 2Q31 3 24 18"/>') +
    '</g><g fill="#ffad24">' +
    petals(4, '<circle cx="14" cy="2.8" r="2.4"/>') +
    '<circle cx="24" cy="24" r="4"/></g>',
  kakao:
    '<path fill="#3a1d1d" d="M24 8C14 8 6 14.2 6 22c0 5 3.4 9.4 8.4 12l-1.8 6.8 7.6-5c1.2.2 2.4.2 3.8.2 10 0 18-6.2 18-14S34 8 24 8Z"/>',
  spark:
    '<g fill="none" stroke="#ff5628" stroke-width="5" stroke-linecap="round"><path d="m8 27 3-16m7 19L32 13m-8 25 15-4"/></g>',
  전체: '<g fill="#ff6440"><rect x="5" y="5" width="17" height="17" rx="5"/><rect x="26" y="26" width="17" height="17" rx="5"/></g><rect x="5" y="26" width="17" height="17" rx="5" fill="#ffac38"/><circle cx="34.5" cy="13.5" r="9" fill="#ffac38"/>',
  야경: '<path fill="#5751b6" d="M29 3A21 21 0 1 0 46 31Q22 37 29 3"/> <path fill="#8d7bef" d="M29 3Q9 13 17 29T46 31Q22 37 29 3"/> <path fill="#ffb72c" d="M37 3q0 10 10 11-10 0-10 11-1-10-10-11Q37 13 37 3M19 13l2 4 4 2-4 1-2 5-1-5-5-1 5-2Z"/>',
  먹거리:
    '<g fill="none" stroke-linecap="round" stroke-width="3.4"><path stroke="#905330" d="m26 26 12-23m-8 24 14-21"/><path stroke="#fcc046" d="M8 26q-4-12 8-8 7-10 12 2 7-4 10 6M12 27q1-10 9-5l8 3"/></g><circle cx="15" cy="20" r="5" fill="#50b68c"/><path fill="#ff7145" d="M3 24h42Q42 44 24 44T3 24"/><path stroke="#df4022" stroke-width="5" stroke-linecap="round" d="M3 25h42M17 43h14"/>',
  '꽃·자연':
    '<path d="M44 2Q22 1 21 27 49 28 44 2" fill="#54b986"/><g fill="#ff8fac">' +
    petals(5, '<path d="M23 25Q6 6 21 4Q35 5 23 25" />', 21, 25) +
    '</g><circle cx="21" cy="25" r="6" fill="#ffce40"/>',
  '전통·역사':
    '<path fill="#e55b40" d="M8 23H40V42H8z"/><path fill="#ffcd75" d="M19 42V29H29V42"/><path fill="#2d9c91" d="M6 21h36v6H6zM14 12h20v6H14z"/><path d="M3 10q13 0 21-8 9 8 21 8l-4 4H7ZM1 20q12 0 19-5h8q8 5 19 5l-4 4H5ZM4 41h40v4H4z" fill="#384a6d"/><path stroke="#ffb768" stroke-width="3" d="M13 29v9m22-9v9"/>',
  '음악·공연':
    '<g transform="rotate(-12 24 24)"><path d="M14 35V9l27-3v26h-5V17l-17 1v17Z" fill="#8357de"/><g fill="#a574f3"><ellipse cx="11" cy="35" rx="8" ry="7"/><ellipse cx="33" cy="32" rx="8" ry="7"/></g></g><path fill="#ffb229" d="M6 4q0 7 7 8-7 1-7 8-1-7-6-8Q6 11 6 4"/>',
  '체험·가족':
    '<path fill="#fb6559" d="m24 6 21 19H3Z"/><path fill="#ffcc59" d="M24 6 15 24h18ZM5 24h38v19H5Z"/><path fill="#ec5748" d="M5 24h7v19H5zm31 0h7v19h-7ZM23 1v9l13-5Z"/><path fill="#4c4c8e" d="m24 26-8 17h16Z"/><path fill="#ff9162" d="M2 23h44q-3 12-11 4-6 8-11 0-5 8-11 0Q4 35 2 23"/>',
  '바다·물':
    '<circle cx="33" cy="13" r="10" fill="#ffb52a"/><path fill="#54c7ee" d="M1 32C14 34 9 5 32 18 20 18 28 37 46 26Q45 46 1 40Z"/><path fill="#337fdc" d="M1 34q8 6 16-1 8 7 15 1 6 5 14-1v7q-6 6-14 1-7 6-15-1-7 7-16 1Z"/>',
  겨울:
    '<g stroke="#5ba8ef" stroke-width="3.8" stroke-linecap="round" fill="none">' +
    petals(6, '<path d="M24 3v21m-6-17 6 6 6-6"/>') +
    '</g><circle cx="24" cy="24" r="4" fill="#b3ebff"/>',
  '문화·예술':
    '<path fill="#ffc94a" d="M24 4C11 4 2 13 2 24s9 20 20 20c4 0 5-3 3-6s0-6 4-6h7c6 0 10-4 10-9C46 12 36 4 24 4Z"/>' +
    '<circle cx="13" cy="22" r="4" fill="#ff5a3c"/><circle cx="19" cy="12" r="4" fill="#4fa8f0"/>' +
    '<circle cx="31" cy="12" r="4" fill="#54b986"/><circle cx="38" cy="21" r="3.5" fill="#8357de"/>',
  '레저·스포츠':
    '<path fill="#54b986" d="M1 44 18 15l9 14 6-9 14 24Z"/><path fill="#2f9468" d="m18 15 9 14-5 7-4-9-7 5Z"/>' +
    '<path fill="#fff" d="m18 15 4 7-4-2-4 2Z"/><path stroke="#5a5d6b" stroke-width="2.4" d="M33 20V4"/>' +
    '<path fill="#ff5a3c" d="M34 4h11l-3 4 3 4H34Z"/>',
}
function icon(name) {
  const shape = lines[name]
    ? 'viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"'
    : 'viewBox="0 0 48 48"'
  return '<svg aria-hidden="true" ' + shape + '>' + (lines[name] || art[name]) + '</svg>'
}
lines.user = '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>'
lines.lock = '<rect x="4" y="10" width="16" height="11" rx="3"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/>'
lines.logout = '<path d="M15 4h3a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2h-3M10 17l-5-5 5-5M5 12h11"/>'
lines.map = '<path d="m9 4-6 2.5v13.5l6-2.5 6 2.5 6-2.5V4l-6 2.5Z"/><path d="M9 4v13.5m6-11v13.5"/>'
lines.share =
  '<circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="m8.6 13.5 6.8 4m0-11-6.8 4"/>'
lines.edit = '<path d="M4 20h4L19 9l-4-4L4 16Z"/><path d="m13.5 6.5 4 4"/>'
lines.chat = '<path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12Z"/>'
lines.thumb =
  '<path d="M7 11v9H4v-9Zm0 0 4-8a2.5 2.5 0 0 1 2.5 2.5V9h5a2 2 0 0 1 2 2.3l-1.2 7A2 2 0 0 1 17.3 20H7"/>'
lines.sort = '<path d="M7 4v16m0 0-3-3m3 3 3-3M17 20V4m0 0-3 3m3-3 3 3"/>'
lines.info = '<circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-8h.01"/>'
lines.tag = '<path d="M3 12V4h8l10 10-8 8Z"/><circle cx="7.5" cy="8" r="1.5"/>'
lines.route =
  '<circle cx="6" cy="19" r="2.5"/><circle cx="18" cy="5" r="2.5"/><path d="M8.5 19H17a3.5 3.5 0 0 0 0-7H7a3.5 3.5 0 0 1 0-7h8.5"/>'
lines.photo =
  '<rect x="3" y="5" width="18" height="15" rx="3"/><circle cx="9" cy="10.5" r="2"/><path d="m21 16-5-5-9 9"/>'
lines.plus = '<path d="M12 5v14M5 12h14"/>'
lines.trash = '<path d="M4 7h16M9 7V4h6v3m-8 0 1 13h8l1-13"/>'
lines.reply = '<path d="M9 14 4 9l5-5"/><path d="M4 9h10a6 6 0 0 1 6 6v4"/>'
lines.more =
  '<circle cx="5" cy="12" r="1.6"/><circle cx="12" cy="12" r="1.6"/><circle cx="19" cy="12" r="1.6"/>'
lines.warn = '<path d="M12 3 2 20h20Z"/><path d="M12 10v4m0 3h.01"/>'
export { icon }
