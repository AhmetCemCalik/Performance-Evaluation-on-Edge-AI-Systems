// Small local stroke icon set, shared by the map controls, inspector and chat.
const paths={
  fullscreen:'M3 9V3h6m6 0h6v6M3 15v6h6m6 0h6v-6',
  layers:'M2 7l10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5',
  down:'M6 9l6 6 6-6',left:'M15 6l-6 6 6 6',right:'M9 6l6 6-6 6',
  cube:'M12 2L3 7v10l9 5 9-5V7zM3 7l9 5 9-5M12 12v10',
  list:'M8 5h13M8 12h13M8 19h13M3 5h.5M3 12h.5M3 19h.5',
  machine:'M3 21V9l6 4V9l6 4V4h5l1 17zM7 17v1m5-1v1m5-1v1',
  pulse:'M2 12h5l3-9 4 18 3-9h5',
  chart:'M3 3v18h18M7 15l5-6 4 3 5-7',
  alert:'M10 4L2 19q0 2 2 2h16q2 0 2-2L14 4q-2-3-4 0M12 9v5m0 3v.1',
  minus:'M5 12h14',plus:'M12 5v14M5 12h14',
  focus:'M3 8V4h5m8 0h5v4M3 16v4h5m8 0h5v-4M16 12a4 4 0 1 1-8 0 4 4 0 0 1 8 0',
  info:'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0M12 11v6m0-10v.3',
  bolt:'M14 2L4 14h6l-1 8 11-13h-7z',
  rotate:'M3 11a9 9 0 0 1 15-6l2 3m0-6v6h-6M21 13a9 9 0 0 1-15 6l-2-3m0 6v-6h6',
  gauge:'M4 19a10 10 0 1 1 16 0zM12 15l5-6M6 13h1m5-6v1m5 5h1',
  spark:'M10 3c1.5 7 2.5 8 9 9-6.5 1.5-7.5 2.5-9 10-1.5-7.5-2.5-8.5-9-10 6.5-1 7.5-2 9-9zM19 2v6m-3-3h6m-3 12v4m-2-2h4',
  trash:'M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7',
  expand:'M14 4h6v6m0-6-7 7M4 14v6h6m-6 0 7-7',
  shrink:'M20 4l-7 7m0-6v6h6M4 20l7-7m0 6v-6H5',
  link:'M10 13a5 5 0 0 0 7 0l4-4a5 5 0 0 0-7-7l-2 2M14 11a5 5 0 0 0-7 0l-4 4a5 5 0 0 0 7 7l2-2',
  bulb:'M8 17c0-4-4-4-4-9a8 8 0 0 1 16 0c0 5-4 5-4 9zM9 21h6',
  send:'M12 20V4m-7 7 7-7 7 7',stop:'M5 5h14v14H5z',back:'M20 12H4m6-6-6 6 6 6'
}
export function icon(el,key){
  el.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+paths[key]+'"/></svg>'
}
for(const el of document.querySelectorAll('[data-icon]'))icon(el,el.dataset.icon)
