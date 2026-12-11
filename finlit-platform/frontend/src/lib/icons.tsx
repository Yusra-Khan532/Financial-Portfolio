// Task #626 (icons v2, 8 Dec 2026, finlit-icons-v2-8dec.zip): one drawing grid (24 units, 2-unit safe area, round caps and joins), sizes 16, 20 and 24 only (16 next to
// text and in menus, 20 in icon buttons and the side menu, 24 for empty states and feature tiles) and one weight (the stroke is set in screen pixels by
// styles/icons.css: 1.5 px at 16, 1.6 at 20, 1.75 at 24). The 68 names the site used are redrawn; 44 are new (the side menu's nav* set, and the icons
// pages drew for themselves: close, plus, chevronUp, filter and so on). Elements with class "f" are small solid dots; "d" is the soft fill the current
// page's side-menu icon shows. Static, trusted strings.
export const ICONS: Record<string, string> = {
  calendar: '<rect x="3.75" y="5.25" width="16.5" height="15" rx="3"/><path d="M3.75 10h16.5M8.25 3.25v4M15.75 3.25v4"/><circle class="f" cx="8.25" cy="14.25" r="1"/><circle class="f" cx="12" cy="14.25" r="1"/><circle class="f" cx="15.75" cy="14.25" r="1"/><circle class="f" cx="8.25" cy="17.25" r="1"/><circle class="f" cx="12" cy="17.25" r="1"/>',
  home: '<path d="M4.25 10.4 12 4l7.75 6.4v8.35a1.5 1.5 0 0 1-1.5 1.5H14.5v-5.5h-5v5.5H5.75a1.5 1.5 0 0 1-1.5-1.5z"/>',
  bell: '<path d="M6.25 16.5v-5.25a5.75 5.75 0 0 1 11.5 0v5.25l1.6 1.75H4.65z"/><path d="M10 20.5a2.15 2.15 0 0 0 4 0"/>',
  mail: '<rect x="3.25" y="5.25" width="17.5" height="13.5" rx="3"/><path d="m4.25 7.25 7.75 5.75 7.75-5.75"/>',
  pause: '<rect x="6.75" y="5.25" width="3.5" height="13.5" rx="1.25"/><rect x="13.75" y="5.25" width="3.5" height="13.5" rx="1.25"/>',
  play: '<path d="M8 5.9v12.2a1.1 1.1 0 0 0 1.7.93l9.6-6.1a1.1 1.1 0 0 0 0-1.86l-9.6-6.1A1.1 1.1 0 0 0 8 5.9z"/>',
  trash: '<path d="M4.5 6.75h15M9.5 6.75V5.25A1.5 1.5 0 0 1 11 3.75h2a1.5 1.5 0 0 1 1.5 1.5v1.5M6.25 6.75l.8 12.15a1.5 1.5 0 0 0 1.5 1.35h6.9a1.5 1.5 0 0 0 1.5-1.35l.8-12.15M10 10.75v5.5M14 10.75v5.5"/>',
  clipboard: '<rect x="5" y="4.75" width="14" height="16" rx="2.75"/><path d="M9 4.75v-.25A1.25 1.25 0 0 1 10.25 3.25h3.5A1.25 1.25 0 0 1 15 4.5v.25M9 11h6M9 14.75h4"/>',
  book: '<path d="M4.75 18.5V5.75A2.25 2.25 0 0 1 7 3.5h12.25v14H7a2.25 2.25 0 0 0-2.25 2.25 1.25 1.25 0 0 0 1.25 1.25h13.25"/><path d="M8.75 8h6.5M8.75 11.5h4"/>',
  compare: '<rect x="3.75" y="4.25" width="7" height="15.5" rx="2.25"/><rect x="13.25" y="4.25" width="7" height="15.5" rx="2.25"/><path d="M6.25 8.5h2M15.75 8.5h2M6.25 12h2M15.75 12h2"/>',
  panel: '<rect x="3.75" y="4.75" width="16.5" height="14.5" rx="3"/><path d="M9.25 4.75v14.5"/>',
  search: '<circle cx="10.75" cy="10.75" r="6.5"/><path d="m15.5 15.5 4.75 4.75"/>',
  quality: '<path d="M12 3.5 5 6.25v5.4c0 4.15 2.9 7.65 7 8.85 4.1-1.2 7-4.7 7-8.85v-5.4z"/><path d="m9.25 12.25 2 2 3.75-4"/>',
  growth: '<path d="m3.75 16.25 5.5-5.5 3.75 3.75 7.25-7.25"/><path d="M14.75 7.25h5.5v5.5"/>',
  profit: '<path d="M10.75 3.85A8.5 8.5 0 1 0 20.15 13.25h-8.15a1.25 1.25 0 0 1-1.25-1.25z"/><path d="M14 3.75a7 7 0 0 1 6.25 6.25H14z"/>',
  balance: '<path d="M12 4v16.25M7.75 20.25h8.5M5.5 7.25h13"/><path d="M5.5 7.25 3 13.25a2.5 2.5 0 0 0 5 0zM18.5 7.25 16 13.25a2.5 2.5 0 0 0 5 0z"/>',
  tech: '<path d="M3.25 12h3.5l2.5-6.5 4.5 13 2.5-6.5h4.5"/>',
  notes: '<path d="M13.75 3.5H7a2.25 2.25 0 0 0-2.25 2.25v12.5A2.25 2.25 0 0 0 7 20.5h10a2.25 2.25 0 0 0 2.25-2.25V9z"/><path d="M13.75 3.5v3.75A1.75 1.75 0 0 0 15.5 9h3.75M8.5 13h7M8.5 16.5h4.5"/>',
  line: '<path d="M3.75 3.75v14.5a2 2 0 0 0 2 2h14.5"/><path d="m7.75 14.75 3.5-3.5 3 3 5-5"/>',
  bars: '<path d="M3.75 20.25h16.5M7 16.5v-5M12 16.5V6.5M17 16.5v-8"/>',
  gauge: '<path d="M4.1 17.25a8.5 8.5 0 1 1 15.8 0"/><path d="m12 14.25 3.75-3.75"/><circle class="f" cx="12" cy="14.25" r="1.35"/>',
  pie: '<path d="M10.75 3.85A8.5 8.5 0 1 0 20.15 13.25h-8.15a1.25 1.25 0 0 1-1.25-1.25z"/><path d="M14 3.75a7 7 0 0 1 6.25 6.25H14z"/>',
  layers: '<path d="M12 3.75 20.25 8 12 12.25 3.75 8z"/><path d="m3.75 12 8.25 4.25L20.25 12M3.75 16l8.25 4.25L20.25 16"/>',
  building: '<path d="M4.75 20.25V5.5a1.75 1.75 0 0 1 1.75-1.75h7a1.75 1.75 0 0 1 1.75 1.75v14.75M15.25 9.25h2.5a1.5 1.5 0 0 1 1.5 1.5v9.5M3.25 20.25h17.5M8.25 7.75h3.5M8.25 11.25h3.5M8.25 14.75h3.5"/>',
  coins: '<circle cx="12" cy="12" r="8.5"/><path d="M9 8h6M9 10.75h6M13.5 8h-2.25a2.75 2.75 0 0 1 0 5.5H9.25l4.25 3.25"/>',
  info: '<circle cx="12" cy="12" r="8.5"/><path d="M12 11v5.25"/><circle class="f" cx="12" cy="7.85" r="1.1"/>',
  check: '<path d="M5 12.5 9.75 17.25 19 7.25"/>',
  alert: '<path d="M10.4 4.6 3.2 17.25A1.85 1.85 0 0 0 4.8 20h14.4a1.85 1.85 0 0 0 1.6-2.75L13.6 4.6a1.85 1.85 0 0 0-3.2 0z"/><path d="M12 9.5v4.25"/><circle class="f" cx="12" cy="16.75" r="1.1"/>',
  spark: '<path d="M12 3.5v3.25M12 17.25v3.25M3.5 12h3.25M17.25 12h3.25M6 6l2.3 2.3M15.7 15.7 18 18M6 18l2.3-2.3M15.7 8.3 18 6"/>',
  activity: '<path d="M3.25 12h3.5l2.5-6.5 4.5 13 2.5-6.5h4.5"/>',
  table: '<rect x="3.75" y="3.75" width="16.5" height="16.5" rx="3"/><path d="M3.75 9.25h16.5M3.75 14.75h16.5M9.25 9.25v11"/>',
  rupee: '<path d="M6.5 4.5h11M6.5 9h11M14.5 19.5 7.75 13h2.5a4.25 4.25 0 0 0 0-8.5"/>',
  wallet: '<path d="M18 7.5V6.25A2.5 2.5 0 0 0 15.5 3.75H6.25a2.5 2.5 0 0 0-2.5 2.5v11.5a2.5 2.5 0 0 0 2.5 2.5h11.5a2.5 2.5 0 0 0 2.5-2.5V10a2.5 2.5 0 0 0-2.5-2.5H6.25"/><circle class="f" cx="16.25" cy="13.75" r="1.15"/>',
  percent: '<path d="M18.5 5.5 5.5 18.5"/><circle cx="7" cy="7" r="2.25"/><circle cx="17" cy="17" r="2.25"/>',
  cap: '<path d="M3.75 3.75v14.5a2 2 0 0 0 2 2h14.5"/><path d="M8.5 16.5v-4M12.5 16.5V7.5M16.5 16.5v-6"/>',
  map: '<path d="M12 20.75s-6.5-5.6-6.5-10.5a6.5 6.5 0 0 1 13 0c0 4.9-6.5 10.5-6.5 10.5z"/><circle cx="12" cy="10.25" r="2.25"/>',
  users: '<circle cx="9" cy="8.25" r="3.5"/><path d="M3.25 19.5a5.75 5.75 0 0 1 11.5 0"/><path d="M15.5 5a3.5 3.5 0 0 1 0 6.5M17.75 14.25a5.75 5.75 0 0 1 3 5.25"/>',
  tag: '<path d="M3.75 4.75v6.1a1.5 1.5 0 0 0 .44 1.06l8.1 8.1a1.5 1.5 0 0 0 2.12 0l5.84-5.84a1.5 1.5 0 0 0 0-2.12l-8.1-8.1a1.5 1.5 0 0 0-1.06-.44H4.75a1 1 0 0 0-1 1z"/><circle class="f" cx="8.25" cy="8.25" r="1.35"/>',
  id: '<rect x="3.25" y="5.25" width="17.5" height="13.5" rx="3"/><circle cx="8.75" cy="10.75" r="1.9"/><path d="M5.9 15.5a3.25 3.25 0 0 1 5.7 0M14 10h3.75M14 13.5h3.75"/>',
  factory: '<path d="M3.25 20.25h17.5M4.75 20.25v-9.5l4.5 2.75v-2.75l4.5 2.75V5.25a1 1 0 0 1 1-1h3.5a1 1 0 0 1 1 1v15"/>',
  lock: '<rect x="5" y="10.75" width="14" height="9.5" rx="2.75"/><path d="M8.25 10.75V8a3.75 3.75 0 0 1 7.5 0v2.75M12 14.5v2"/>',
  expand: '<path d="M4.25 9V4.25H9M15 4.25h4.75V9M19.75 15v4.75H15M9 19.75H4.25V15"/>',
  list: '<path d="M9.25 6.5h10.5M9.25 12h10.5M9.25 17.5h10.5"/><circle class="f" cx="5" cy="6.5" r="1.15"/><circle class="f" cx="5" cy="12" r="1.15"/><circle class="f" cx="5" cy="17.5" r="1.15"/>',
  shield: '<path d="M12 3.5 5 6.25v5.4c0 4.15 2.9 7.65 7 8.85 4.1-1.2 7-4.7 7-8.85v-5.4z"/>',
  crown: '<path d="M4 8.25 8 12l4-6 4 6 4-3.75-1.55 9.35A1.5 1.5 0 0 1 16.97 19H7.03a1.5 1.5 0 0 1-1.48-1.4z"/>',
  sprout: '<path d="M12 20.25V12"/><path d="M12 12c0-4.4-3.1-7-7.25-7 0 4.4 3.1 7 7.25 7zM12 12c0-3.6 2.6-6 6.5-6 0 3.6-2.6 6-6.5 6z"/>',
  medal: '<path d="M8.25 3.75h7.5l-2 5h-3.5z"/><circle cx="12" cy="14.5" r="5.75"/><path d="m12 11.75.85 1.75 1.9.25-1.4 1.3.35 1.9-1.7-.9-1.7.9.35-1.9-1.4-1.3 1.9-.25z"/>',
  globe: '<circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17M12 3.5c2.35 2.5 3.5 5.5 3.5 8.5s-1.15 6-3.5 8.5c-2.35-2.5-3.5-5.5-3.5-8.5s1.15-6 3.5-8.5z"/>',
  arrow: '<path d="M4.75 12h14.5M13.5 6.25 19.25 12l-5.75 5.75"/>',
  chat: '<path d="M20.25 11.75a8 8 0 0 1-11.6 7.15L4 20l1.1-4.4a8 8 0 1 1 15.15-3.85z"/>',
  download: '<path d="M12 3.75v11M7.5 10.5 12 15l4.5-4.5"/><path d="M4.25 16.5v1.75a2 2 0 0 0 2 2h11.5a2 2 0 0 0 2-2V16.5"/>',
  refresh: '<path d="M19.5 11A7.75 7.75 0 0 0 5.6 7.25M4.5 13a7.75 7.75 0 0 0 13.9 3.75"/><path d="M5 3.75V7.5h3.75M19 20.25V16.5h-3.75"/>',
  grid: '<rect x="3.75" y="3.75" width="6.75" height="6.75" rx="2"/><rect x="13.5" y="3.75" width="6.75" height="6.75" rx="2"/><rect x="3.75" y="13.5" width="6.75" height="6.75" rx="2"/><rect x="13.5" y="13.5" width="6.75" height="6.75" rx="2"/>',
  decline: '<path d="m3.75 7.75 5.5 5.5 3.75-3.75 7.25 7.25"/><path d="M14.75 16.75h5.5v-5.5"/>',
  prism: '<path d="M10.92 4.5a1.25 1.25 0 0 1 2.16 0l7.35 13.1a1.25 1.25 0 0 1-1.08 1.9H4.65a1.25 1.25 0 0 1-1.08-1.9z"/><path d="M12 4.25V19.5"/>',
  bubble: '<path d="M20.25 11.75a8 8 0 0 1-11.6 7.15L4 20l1.1-4.4a8 8 0 1 1 15.15-3.85z"/><path d="M8.75 10.5h6.5M8.75 13.75h4"/>',
  pencil: '<path d="M4.25 19.75h4L18.6 9.4a2.5 2.5 0 0 0-3.55-3.55L4.25 15.75z"/><path d="m13.75 7.25 3 3"/>',
  star: '<path d="m12 3.75 2.5 5.1 5.6.8-4.05 3.95.95 5.6L12 16.55 6.95 19.2l.95-5.6L3.85 9.65l5.6-.8z"/>',
  gear: '<circle cx="12" cy="12" r="2.75"/><path d="M10.3 3.75h3.4l.55 2.3 1.7.98 2.27-.68 1.7 2.95-1.72 1.62v1.96l1.72 1.62-1.7 2.95-2.27-.68-1.7.98-.55 2.3h-3.4l-.55-2.3-1.7-.98-2.27.68-1.7-2.95 1.72-1.62v-1.96L4.08 9.3l1.7-2.95 2.27.68 1.7-.98z"/>',
  calculator: '<rect x="5" y="3.25" width="14" height="17.5" rx="2.75"/><rect x="8" y="6.25" width="8" height="3.5" rx="1"/><circle class="f" cx="8.75" cy="13.25" r="1"/><circle class="f" cx="12" cy="13.25" r="1"/><circle class="f" cx="15.25" cy="13.25" r="1"/><circle class="f" cx="8.75" cy="16.75" r="1"/><circle class="f" cx="12" cy="16.75" r="1"/><circle class="f" cx="15.25" cy="16.75" r="1"/>',
  external: '<path d="M13.75 4.25h6v6M19.75 4.25l-8.5 8.5"/><path d="M17.25 13.5v4.25a2 2 0 0 1-2 2h-9a2 2 0 0 1-2-2v-9a2 2 0 0 1 2-2h4.25"/>',
  chevronLeft: '<path d="m14.5 6-6 6 6 6"/>',
  chevronRight: '<path d="m9.5 6 6 6-6 6"/>',
  chevronDown: '<path d="m6 9.5 6 6 6-6"/>',
  sort: '<path d="M12 4.5v15M8.25 8.25 12 4.5l3.75 3.75M8.25 15.75 12 19.5l3.75-3.75"/>',
  sortDown: '<path d="M12 4.5v15M7 14.5l5 5 5-5"/>',
  sortUp: '<path d="M12 19.5v-15M7 9.5l5-5 5 5"/>',
  stack: '<ellipse cx="12" cy="6" rx="7.5" ry="2.75"/><path d="M4.5 6v6c0 1.5 3.35 2.75 7.5 2.75s7.5-1.25 7.5-2.75V6M4.5 12v6c0 1.5 3.35 2.75 7.5 2.75s7.5-1.25 7.5-2.75v-6"/>',
  close: '<path d="M6.5 6.5l11 11M17.5 6.5l-11 11"/>',
  plus: '<path d="M12 5.25v13.5M5.25 12h13.5"/>',
  minus: '<path d="M5.25 12h13.5"/>',
  more: '<circle class="f" cx="6" cy="12" r="1.5"/><circle class="f" cx="12" cy="12" r="1.5"/><circle class="f" cx="18" cy="12" r="1.5"/>',
  chevronUp: '<path d="m6 14.5 6-6 6 6"/>',
  filter: '<path d="M4.25 5.25h15.5l-6 7v5.5l-3.5 1.75v-7.25z"/>',
  sliders: '<path d="M4 6.5h9M17 6.5h3M4 12h3M11 12h9M4 17.5h11M19 17.5h1"/><circle cx="15" cy="6.5" r="2"/><circle cx="9" cy="12" r="2"/><circle cx="17" cy="17.5" r="2"/>',
  eye: '<path d="M2.75 12S6.1 5.75 12 5.75 21.25 12 21.25 12 17.9 18.25 12 18.25 2.75 12 2.75 12z"/><circle cx="12" cy="12" r="2.75"/>',
  eyeOff: '<path d="M4 4l16 16M9.9 6.05A9.6 9.6 0 0 1 12 5.75c5.9 0 9.25 6.25 9.25 6.25a16.6 16.6 0 0 1-2.6 3.3M14.1 14.3a2.75 2.75 0 0 1-3.9-3.9M6.6 7.85A16.5 16.5 0 0 0 2.75 12S6.1 18.25 12 18.25c1.3 0 2.45-.3 3.5-.8"/>',
  bookmark: '<path d="M6.5 5A1.5 1.5 0 0 1 8 3.5h8A1.5 1.5 0 0 1 17.5 5v15.25L12 16.75l-5.5 3.5z"/>',
  share: '<circle cx="17.5" cy="5.75" r="2.25"/><circle cx="6.5" cy="12" r="2.25"/><circle cx="17.5" cy="18.25" r="2.25"/><path d="m8.5 10.9 7-4M8.5 13.1l7 4"/>',
  copy: '<rect x="8.25" y="8.25" width="12" height="12" rx="2.5"/><path d="M15.75 8.25V6.25a2.5 2.5 0 0 0-2.5-2.5h-7a2.5 2.5 0 0 0-2.5 2.5v7a2.5 2.5 0 0 0 2.5 2.5h2"/>',
  sun: '<circle cx="12" cy="12" r="3.75"/><path d="M12 2.75v2M12 19.25v2M2.75 12h2M19.25 12h2M5.45 5.45l1.4 1.4M17.15 17.15l1.4 1.4M5.45 18.55l1.4-1.4M17.15 6.85l1.4-1.4"/>',
  moon: '<path d="M19.75 14.6A7.75 7.75 0 0 1 9.4 4.25a7.75 7.75 0 1 0 10.35 10.35z"/>',
  menu: '<path d="M4.5 7h15M4.5 12h15M4.5 17h15"/>',
  user: '<circle cx="12" cy="8.5" r="3.75"/><path d="M5 19.75a7 7 0 0 1 14 0"/>',
  logout: '<path d="M10 4.25H6.75a2 2 0 0 0-2 2v11.5a2 2 0 0 0 2 2H10M14.5 8l4 4-4 4M18.5 12H9.75"/>',
  link: '<path d="M10.25 13.75a4 4 0 0 0 5.65 0l3-3a4 4 0 0 0-5.65-5.65l-1 1M13.75 10.25a4 4 0 0 0-5.65 0l-3 3a4 4 0 0 0 5.65 5.65l1-1"/>',
  clock: '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
  flag: '<path d="M5.5 20.5V4.25M5.5 4.75h11.25l-2.5 4.25 2.5 4.25H5.5"/>',
  sparkle: '<path d="M11 4.5c.55 3.6 2.4 5.45 6 6-3.6.55-5.45 2.4-6 6-.55-3.6-2.4-5.45-6-6 3.6-.55 5.45-2.4 6-6z"/><path d="M18 3.25v3.5M16.25 5h3.5M18 16.75v2.5M16.75 18h2.5"/>',
  upload: '<path d="M12 15.25v-11M7.5 8.5 12 4l4.5 4.5"/><path d="M4.25 16.5v1.75a2 2 0 0 0 2 2h11.5a2 2 0 0 0 2-2V16.5"/>',
  lightbulb: '<path d="M9 17.5h6M10 20.75h4M12 3.5a6 6 0 0 0-3.6 10.8c.4.3.6.75.6 1.25v.45h6v-.45c0-.5.2-.95.6-1.25A6 6 0 0 0 12 3.5z"/>',
  pin: '<path d="M9.25 3.75h5.5l-.9 5.5 3.4 3.25v1.75H6.75V12.5l3.4-3.25zM12 14.25v6"/>',
  thumbUp: '<path d="M7.25 10.75v9.5H4.75a1 1 0 0 1-1-1v-7.5a1 1 0 0 1 1-1zm0 0 3.85-6.6a1.6 1.6 0 0 1 2.95 1.1l-.85 4h5a2 2 0 0 1 1.95 2.45l-1.5 6.5a2 2 0 0 1-1.95 1.55H7.25"/>',
  monitor: '<rect x="3.75" y="4.75" width="16.5" height="11.5" rx="2.5"/><path d="M12 16.25v3.5M8.25 19.75h7.5"/>',
  collapse: '<path d="M9.25 4.25v5h-5M14.75 4.25v5h5M9.25 19.75v-5h-5M14.75 19.75v-5h5"/>',
  shuffle: '<path d="M15.75 4.25h4v4M4.25 19.75 19.75 4.25M19.75 15.75v4h-4M14.5 14.5l5.25 5.25M4.25 4.25l5 5"/>',
  arrowUpRight: '<path d="M7 17 17 7M8.75 7H17v8.25"/>',
  upvote: '<path d="M12 4.75 5.25 12.5h4v6.75h5.5V12.5h4z"/>',
  navDash: '<path class="d" d="M5.75 3.75h3a2 2 0 0 1 2 2v3a2 2 0 0 1-2 2h-3a2 2 0 0 1-2-2v-3a2 2 0 0 1 2-2z"/><rect x="3.75" y="3.75" width="6.75" height="6.75" rx="2"/><rect x="13.5" y="3.75" width="6.75" height="6.75" rx="2"/><rect x="3.75" y="13.5" width="6.75" height="6.75" rx="2"/><rect x="13.5" y="13.5" width="6.75" height="6.75" rx="2"/>',
  navPortfolio: '<path class="d" d="M3.5 12.25h17v5a2.5 2.5 0 0 1-2.5 2.5H6a2.5 2.5 0 0 1-2.5-2.5z"/><rect x="3.5" y="7" width="17" height="12.75" rx="2.75"/><path d="M8.75 7V5.5A1.5 1.5 0 0 1 10.25 4h3.5a1.5 1.5 0 0 1 1.5 1.5V7M3.5 12.25h17"/>',
  navFind: '<circle class="d" cx="10.75" cy="10.75" r="6.5"/><circle cx="10.75" cy="10.75" r="6.5"/><path d="m15.5 15.5 4.75 4.75"/>',
  navCompany: '<path class="d" d="M6.5 3.75h7a1.75 1.75 0 0 1 1.75 1.75v14.75H4.75V5.5A1.75 1.75 0 0 1 6.5 3.75z"/><path d="M4.75 20.25V5.5a1.75 1.75 0 0 1 1.75-1.75h7a1.75 1.75 0 0 1 1.75 1.75v14.75M15.25 9.25h2.5a1.5 1.5 0 0 1 1.5 1.5v9.5M3.25 20.25h17.5M8.25 7.75h3.5M8.25 11.25h3.5M8.25 14.75h3.5"/>',
  navSectors: '<path class="d" d="M6.75 3.75h4.5v16.5h-4.5a3 3 0 0 1-3-3V6.75a3 3 0 0 1 3-3z"/><rect x="3.75" y="3.75" width="16.5" height="16.5" rx="3"/><path d="M11.25 3.75v16.5M11.25 12.5h9"/>',
  navCompare: '<path d="M4.5 8.25h14.25M15 4.5l3.75 3.75L15 12M19.5 15.75H5.25M9 12l-3.75 3.75L9 19.5"/>',
  navCalc: '<rect class="d" x="8" y="6.25" width="8" height="3.5" rx="1"/><rect x="5" y="3.25" width="14" height="17.5" rx="2.75"/><rect x="8" y="6.25" width="8" height="3.5" rx="1"/><circle class="f" cx="8.75" cy="13.25" r="1"/><circle class="f" cx="12" cy="13.25" r="1"/><circle class="f" cx="15.25" cy="13.25" r="1"/><circle class="f" cx="8.75" cy="16.75" r="1"/><circle class="f" cx="12" cy="16.75" r="1"/><circle class="f" cx="15.25" cy="16.75" r="1"/>',
  navMarkets: '<path d="M3.25 12h3.5l2.5-6.5 4.5 13 2.5-6.5h4.5"/>',
  navNews: '<path class="d" d="M7.5 7.75h6v4.5h-6z"/><path d="M5.25 4.25h11a1 1 0 0 1 1 1V18.5a1.75 1.75 0 0 0 1.75 1.75H6.25a2.5 2.5 0 0 1-2.5-2.5V5.25a1 1 0 0 1 1.5-1z"/><path d="M17.25 9h2a1 1 0 0 1 1 1v8.5a1.75 1.75 0 0 1-1.75 1.75M7.5 7.75h6v4.5h-6zM7.5 15.5h6"/>',
  navFunds: '<path class="d" d="M14 3.75a7 7 0 0 1 6.25 6.25H14z"/><path d="M10.75 3.85A8.5 8.5 0 1 0 20.15 13.25h-8.15a1.25 1.25 0 0 1-1.25-1.25z"/><path d="M14 3.75a7 7 0 0 1 6.25 6.25H14z"/>',
  navLearn: '<path class="d" d="M12 6.75c-1.6-1.55-3.9-2.25-8.25-2.25v13.25c4.35 0 6.65.7 8.25 2.25z"/><path d="M12 6.75c-1.6-1.55-3.9-2.25-8.25-2.25v13.25c4.35 0 6.65.7 8.25 2.25 1.6-1.55 3.9-2.25 8.25-2.25V4.5c-4.35 0-6.65.7-8.25 2.25zM12 6.75V20"/>',
  navApps: '<rect class="d" x="3.75" y="3.75" width="6.75" height="6.75" rx="2"/><rect x="3.75" y="3.75" width="6.75" height="6.75" rx="2"/><rect x="13.5" y="3.75" width="6.75" height="6.75" rx="2"/><rect x="3.75" y="13.5" width="6.75" height="6.75" rx="2"/><path d="M16.875 13.75v6.25M13.75 16.875H20"/>',
  navHelp: '<circle cx="12" cy="12" r="8.5"/><path d="M9.6 9.6a2.45 2.45 0 0 1 4.75.85c0 1.6-2.35 2.05-2.35 3.4"/><circle class="f" cx="12" cy="16.85" r="1.1"/>',
  navPanel: '<rect x="3.75" y="4.75" width="16.5" height="14.5" rx="3"/><path d="M9.25 4.75v14.5M13.25 10l2 2-2 2"/>',
};

export type IconName = keyof typeof ICONS;
export type IconSize = 16 | 20 | 24;
const SIZES: Record<number, string> = { 16: "flic-16", 20: "flic-20", 24: "flic-24" };

/** Pixel size snapped to the set's sizes 16, 20 and 24 (a page asking for 12 to 17 gets 16, 18 to 21 gets 20, 22 and up gets 24). */
export const snapSize = (px: number): IconSize => (px >= 22 ? 24 : px >= 18 ? 20 : 16);

/** <Icon name="search" size={20} />. size: 16 next to text and in menus, 20 in icon buttons and the side menu (the default), 24 for empty states.
 *  inline: an icon inside a line of text (16 px, on the text's centre line). active: the soft fill (the side menu's current page).
 *  title: gives the icon an accessible name; without it the icon is hidden from screen readers. The "ico" class stays for pages that place or colour it. */
export function Icon({ name, className = "", inline = false, size = 20, active = false, title }:
  { name: string; className?: string; inline?: boolean; size?: number; active?: boolean; title?: string }) {
  const s = inline ? 16 : snapSize(size);
  const cls = ["ico flic", SIZES[s], inline && "flic-inline", active && "is-on", className].filter(Boolean).join(" ");
  const a11y = title ? { role: "img", "aria-label": title } : { "aria-hidden": true as const, focusable: "false" as const };
  return (
    <svg className={cls} viewBox="0 0 24 24" width={s} height={s} fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" {...a11y}
      dangerouslySetInnerHTML={{ __html: ICONS[name] || "" }} />
  );
}

/** "Opens elsewhere" after a link's words (it was a typed ↗): a thin space and the external icon, kept on the same line as the last word. */
export const ExtMark = () => <span className="flic-ext">{"\u2009"}<Icon name="external" inline /></span>;

/** The same icon as an HTML string, for markup built outside React. */
export const iconHtml = (name: string, cls = "", size = 20) => {
  const s = snapSize(size);
  return `<svg class="ico flic ${SIZES[s]} ${cls}" viewBox="0 0 24 24" width="${s}" height="${s}" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">${ICONS[name] || ""}</svg>`;
};
