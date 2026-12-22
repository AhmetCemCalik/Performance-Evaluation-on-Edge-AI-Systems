// Axonometric world coordinates. Each machine is one persistent, selectable SVG group.
const xy = (x,y,z=0) => [70*x-43*y, 23*x+32*y-z]
const pt = (...args) => xy(...args).join(',')
const move = (...args) => 'translate('+pt(...args)+')'
const poly = (points,fill,attrs='') => '<polygon points="'+points.join(' ')+'" fill="'+fill+'" '+attrs+'/>'
const plane = (x,y,w,d,z,fill,attrs) => poly([pt(x,y,z),pt(x+w,y,z),pt(x+w,y+d,z),pt(x,y+d,z)],fill,attrs)
const line = (a,b,c,w=1,attrs='') => '<line x1="'+a[0]+'" y1="'+a[1]+'" x2="'+b[0]+'" y2="'+b[1]+'" stroke="'+c+'" stroke-width="'+w+'" '+attrs+'/>'
const oval = (x,y,rx,ry,fill,attrs='') => '<ellipse cx="'+x+'" cy="'+y+'" rx="'+rx+'" ry="'+ry+'" fill="'+fill+'" '+attrs+'/>'
const metal=['#b1c0c9','#687d8e','#445969'], dark=['#455a68','#263540','#172432']
const light=['#d2dce2','#879ba9','#556c7f'], yellow=['#ffc66a','#e59a39','#b0662c']
const blue=['#7194af','#406685','#294962']
function box(x,y,w,d,z,h,colors){
  const [cap,front,side]=colors, r=x+w,b=y+d,t=z+h
  return poly([pt(x,b,z),pt(r,b,z),pt(r,b,t),pt(x,b,t)],front)
    +poly([pt(r,b,z),pt(r,y,z),pt(r,y,t),pt(r,b,t)],side)
    +plane(x,y,w,d,t,cap)
}
function cylinder(x,y,r,z,h,colors){
  const [u,v]=xy(x,y,z+h)
  return '<path d="M'+(u-r)+' '+v+' v'+h+' a'+r+' '+r*.46+' 0 0 0 '+2*r+' 0 v-'+h+'Z" fill="'+colors[1]+'"/>'
    +oval(u,v,r,r*.46,colors[0])
}
function repeat(n,fn){ return Array.from({length:n},(_,i)=>fn(i)).join('') }
const stroke = (path,c,w) => '<path d="'+path+'" stroke="'+c+'" stroke-width="'+w+'" stroke-linecap="round" stroke-linejoin="round" fill="none"/>'
function equipment(type){
  let s=oval(6,7,47,18,'#04091180')+plane(-.4,-.38,.88,.85,0,'#101e28')
    +box(-.4,-.39,.8,.78,0,6,dark)+box(-.38,-.37,.76,.74,6,3,metal)
  if(type===1){ // Articulated handling arm and fixture table
    s+=box(-.32,-.3,.64,.62,9,5,dark)+cylinder(-.15,0,16,14,7,metal)
      +cylinder(-.15,0,13,21,5,yellow)
    const path='M-10 -27 L-23 -53 L7 -63 L19 -48'
    s+=stroke(path,'#704323',14)+stroke(path,'#f5a737',11)+stroke(path,'#ffcf69',4)
    for(const [x,y] of [[-23,-53],[7,-63],[-10,-27]]){
      s+=oval(x,y,8,8,'#efaf51')+oval(x,y,5,5,'#344450')+oval(x,y,2,2,'#9eaeba')
    }
    s+=stroke('M19 -49v9m-5 6v-6h10v6','#a6b1b5',4)+box(.1,.04,.24,.25,14,5,light)
  }else if(type===2){ // Compressor and circular fan housing
    s+=box(-.34,-.31,.68,.65,9,24,blue)+box(-.36,-.32,.72,.68,33,4,metal)
      +cylinder(-.06,-.03,20,37,5,dark)+cylinder(-.06,-.03,15,42,1,metal)
      +oval(-3,-45,13,6,'#263e51')
      +repeat(5,i=>line([-13+i*5,-49],[-13+i*5,-41],'#768d9a',2))
      +repeat(4,i=>line(xy(-.28,.345,14+i*4),xy(.03,.345,14+i*4),'#182f41',2))
  }else if(type===3){ // Dual vessel workstation
    s+=box(-.32,-.3,.67,.64,9,10,blue)
    for(const x of [-.18,.18]){
      s+=cylinder(x,-.03,13,19,31,['#b0c6cd','url(#steel)'])
        +cylinder(x,-.03,13.5,25,4,blue)+cylinder(x,-.03,13.5,42,3,blue)
        +cylinder(x,-.03,6,50,4,metal)
    }
    s+=stroke('M-11 -56v-5l25 8v5','#92acb9',4)
  }else{ // Enclosed machining center with hood, door, display and vent
    const paint=type===4?blue:light
    s+=box(-.36,-.32,.72,.65,9,31,paint)+box(-.38,-.34,.76,.69,40,4,light)
      +box(-.26,-.21,.33,.31,44,4,metal)
      +repeat(4,i=>line(xy(-.23+i*.078,-.17,48),xy(-.23+i*.078,.06,48),'#526b7a',2.5))
      +box(-.29,.332,.39,.015,11,28,dark)+box(-.255,.35,.32,.011,20,16,blue)
      +plane(-.26,.345,.32,.04,36,'#8fcada')
      +repeat(4,i=>line(xy(.365,-.24,17+i*4),xy(.365,.02,17+i*4),'#233744',1.8))
      +line(xy(-.085,.37,12),xy(-.085,.37,37),'#a5bfcc',1.6)
      +line(xy(.16,.359,33),xy(.29,.359,33),'#dee6df',2)
  }
  // Console and indicator are deliberately independent. Only the beacon uses RUL color.
  s+=box(.11,.27,.21,.13,9,18,dark)+box(.14,.4,.15,.015,18,6,['#7bdbf0','#84d4ed','#517883'])
    +line(xy(.15,.42,14),xy(.24,.42,14),'#e4b263',2)
  const [u,v]=xy(.31,-.26,0), top=type===1?38:type===3?52:54
  return s+line([u,v-10],[u,v-top],'#1b2831',3)
    +oval(u,v-top,8,8,'#101c25')+oval(u,v-top,5.7,5.7,'currentColor')
    +oval(u-1.6,v-top-1.8,2,1.4,'#fff8')
}

const width=5.6,depth=2.7, stepX=6.74,stepY=3.67
const origin=z=>[(z-1)%2*stepX,Math.floor((z-1)/2)*stepY]
const groupOf=id=>Math.ceil(id/10)
const num=(n,len=2)=>String(n).padStart(len,'0')
function position(id){
  const i=(id-1)%10
  return [.83+(i%5)*.99,.74+Math.floor(i/5)*1.19]
}
function area(x,y,w,d){
  return {x:70*x-43*(y+d)-109, y:23*x+32*y-91, w:70*w+43*d+218,h:23*w+32*d+157}
}
function base(){
  const w=stepX+width,d=4*stepY+depth
  let art=box(-.53,-.53,w+1.06,d+1.06,-23,17,['#283643','#15212c','#101a23'])
    +box(-.53,-.53,w+1.06,d+1.06,-6,6,['#26333e','#455763','#344653'])
    +plane(-.48,-.48,w+.96,d+.96,0,'none','stroke="#788b93" stroke-width="2"')
  for(let r=1;r<=4;r++){
    const y=r*stepY-.49
    art+=line(xy(-.37,y),xy(w+.37,y),'#92a1a7',2,'stroke-dasharray="16 14" opacity=".52"')
    for(const x of [width+.04,stepX-.56,w-.56])
      art+=repeat(6,i=>plane(x+i*.09,y-.31,.04,.62,0,'#b7bda9'))
  }
  const middle=width+.57
  art+=line(xy(middle,-.4),xy(middle,d+.4),'#c4b480',2.4,'stroke-dasharray="20 19" opacity=".8"')
  for(let j=0;j<5;j++){
    const y=j*stepY
    for(const x of [-.24,middle-.39,middle+.39,w+.22])
      art+=line(xy(x,y-.14),xy(x,y+depth+.14),'#bd9858',2)
    // Safety rail and supports along the floor perimeter.
    for(const side of [-.46,w+.44]){
      for(const k of [0,1,2])art+=line(xy(side,y+.25+k*1.01),xy(side,y+.25+k*1.01,13),'#c89340',3)
      art+=line(xy(side,y+.25,13),xy(side,y+2.27,13),'#e0ae59',3)
    }
    art+=line(xy(0,y+depth+.39),xy(w,y+depth+.39),'#101921',1.5,'opacity=".4"')
  }
  for(const x of [0,stepX]){
    art+=repeat(18,i=>plane(x+i*.3,d+.25,.15,.19,0,'#cb9b4e'))
    for(const y of [-.4,-.24]){
      art+=line(xy(x,y,8),xy(x+width,y,8),'#516b7c',9)
        +line(xy(x,y,11),xy(x+width,y,11),'#859ba7',3)
        +repeat(6,i=>line(xy(x+i,y,2),xy(x+i,y,15),'#283746',3))
    }
  }
  return art
}
function platform(){
  let s=box(0,0,width,depth,0,4,['#344452','#26343e','#1b2731'])
    +plane(.04,.04,width-.08,depth-.08,4,'none','stroke="#5d7180" stroke-width="1.6"')
  for(let i=1;i<5;i++)s+=line(xy(.33+i*.99,.09,4),xy(.33+i*.99,depth-.09,4),'#293844',1.3)
  for(let i=0;i<2;i++)s+=line(xy(.1,1.26+i*.13,4),xy(width-.1,1.26+i*.13,4),'#91a1a9',1.5)
  s+=repeat(30,i=>plane(.12+i*.18,1.29,.048,.085,4,'#708594'))
  return s
}

export function createFactory(svg, preview, onMachine, onZone){
  const tip=document.querySelector('#tip'), stage=svg.parentElement
  const types=[0,2,4,1,3,0,4,2,1,0]
  const defs='<defs><linearGradient id="steel"><stop stop-color="#556d80"/><stop offset=".33" stop-color="#c8d6dc"/><stop offset="1" stop-color="#486176"/></linearGradient>'
    +repeat(5,t=>'<g id="unit'+t+'">'+equipment(t)+'</g>')+'<g id="deck">'+platform()+'</g></defs>'
  let art=defs+'<g id="ground">'+base()+'</g>'
  for(let z=1;z<=10;z++){
    const coord=origin(z)
    art+='<g class="zone" data-zone="'+z+'" transform="'+move(...coord)+'"><use href="#deck"/>'
      +plane(0,0,width,depth,5,'#5bf2c00e','class="active-outline" stroke="#64eac2" stroke-width="3"')
    const machines=Array.from({length:10},(_,i)=>i+1+10*(z-1))
    const order=id=>xy(...position(id))[1]
    for(const id of machines.sort((a,b)=>order(a)-order(b))){
      const [x,y]=position(id)
      const type=types[z-1]
      art+='<g class="machine pending" role="button" tabindex="-1" aria-label="Machine '+id+'" data-mid="'+id+'" transform="'+move(x,y,5)+'">'
        +plane(-.48,-.5,.96,1,1,'#70ffd044','class="ring" stroke="#77ffd4" stroke-width="4"')
        +'<use href="#unit'+type+'"/><path fill="transparent" d="M-37 -42L0 -60 38 -42V1L0 20 -37 3Z"/></g>'
    }
    const side=z%2?-1:1, edge=z%2?0:width
    art+='<g class="zone-tag" role="button" tabindex="0" aria-label="Focus Zone '+z+'" transform="'+move(edge,depth/2,5)+'">'
      +line([side*12,0],[side*99,side*29],'#8094a3',2.5)
      +oval(side*12,0,4,4,'#c2d0d9')
      +'<g transform="translate('+side*101+' '+side*29+')">'
      +'<rect class="plaque" x="-38" y="-20" width="76" height="40" rx="8" fill="#131f29" stroke="#576b79" stroke-width="2"/>'
      +'<text class="zone-label" x="0" y="8" text-anchor="middle" font-family="monospace" font-size="24" font-weight="bold" fill="#d4e1ec">Z'+num(z)+'</text></g></g></g>'
  }
  // All markup above is fixed geometry. Live data is only assigned as text or classes.
  svg.innerHTML=art+'<g id="pointer" pointer-events="none"><path d="M-9 -72L0 -61 9 -72Z" fill="#68efc1"/><rect x="-41" y="-104" width="82" height="33" rx="7" fill="#68efc1"/><text x="0" y="-81" text-anchor="middle" font-family="monospace" font-size="22" font-weight="bold" fill="#08241e"></text></g>'
  const nodes=new Map([...svg.querySelectorAll('.machine')].map(n=>[+n.dataset.mid,n]))
  const zones=[...svg.querySelectorAll('.zone')],ground=svg.querySelector('#ground')
  const pointer=svg.querySelector('#pointer')
  const image=document.createElementNS(svg.namespaceURI,'use')
  preview.append(image)
  let focus=0,selected,zoom=1,dx=0,dy=0,drag=null,suppress=false
  function updateView(){
    const b=focus ? area(...origin(focus),width,depth):area(0,0,stepX+width,4*stepY+depth)
    const w=b.w/zoom,h=b.h/zoom
    dx=Math.max(-(b.w-w)/2,Math.min((b.w-w)/2,dx))
    dy=Math.max(-(b.h-h)/2,Math.min((b.h-h)/2,dy))
    svg.setAttribute('viewBox',[b.x+(b.w-w)/2+dx,b.y+(b.h-h)/2+dy,w,h].join(' '))
    svg.classList.toggle('movable',zoom>1)
    document.querySelector('#scale').textContent=Math.round(zoom*100)+'%'
    document.querySelector('#minus').disabled=zoom<=1
    document.querySelector('#plus').disabled=zoom>=3
    tip.hidden=true
  }
  function setZoom(factor){
    zoom=Math.max(1,Math.min(3,factor))
    updateView()
  }
  document.querySelector('#plus').onclick=()=>setZoom(zoom+.5)
  document.querySelector('#minus').onclick=()=>setZoom(zoom-.5)
  document.querySelector('#reset').onclick=()=>setZoom(1)
  svg.addEventListener('pointerdown',e=>{
    suppress=false
    if(zoom>1)drag={x:e.clientX,y:e.clientY,dx,dy}
  })
  svg.addEventListener('pointermove',e=>{
    if(drag && e.buttons){
      const x=drag.x-e.clientX,y=drag.y-e.clientY
      if(Math.hypot(x,y)>5 || suppress){
        suppress=true
        svg.setPointerCapture(e.pointerId)
        svg.classList.add('dragging')
        const scale=svg.getScreenCTM().a
        dx=drag.dx+x/scale;dy=drag.dy+y/scale
        updateView()
      }
    }else if(!tip.hidden){
      const r=stage.getBoundingClientRect()
      tip.style.left=Math.min(r.width-tip.offsetWidth-8,e.clientX-r.left+13)+'px'
      tip.style.top=Math.max(6,e.clientY-r.top-45)+'px'
    }
  })
  for(const event of ['pointerup','pointercancel','pointerleave'])svg.addEventListener(event,()=>{
    drag=null;tip.hidden=true;svg.classList.remove('dragging')
  })
  svg.addEventListener('pointerover',e=>{
    const region=e.target.closest('[role=button]')
    tip.hidden=!region || e.pointerType==='touch' || !!drag
    if(!tip.hidden)tip.textContent=region.getAttribute('aria-label')
  })
  function activate(e){
    const machine=e.target.closest('.machine'),tag=e.target.closest('.zone-tag')
    if(machine)onMachine(+machine.dataset.mid)
    if(tag)onZone(+tag.parentElement.dataset.zone)
  }
  svg.addEventListener('click',e=>{if(!suppress)activate(e)})
  svg.addEventListener('keydown',e=>{
    if(e.key==='Enter'||e.key===' '){e.preventDefault();activate(e);return}
    const offset={ArrowRight:1,ArrowLeft:-1,ArrowDown:5,ArrowUp:-5}[e.key]
    if(!offset || !e.target.dataset.mid)return
    e.preventDefault()
    const next=+e.target.dataset.mid+offset
    if(nodes.has(next) && (!focus || focus===groupOf(next))){
      onMachine(next)
      nodes.get(next).focus()
    }
  })
  updateView()
  return {
    select(id,zone){
      if(focus!==zone){
        focus=zone
        ground.style.display=focus?'none':''
        zones.forEach((node,i)=>node.style.display=focus && i+1!==zone?'none':'')
        setZoom(1)
      }
      const group=groupOf(id)
      if(selected){
        nodes.get(selected).classList.remove('selected')
        nodes.get(selected).setAttribute('aria-pressed','false')
        nodes.get(selected).setAttribute('tabindex','-1')
      }
      zones.forEach((node,i)=>node.classList.toggle('active',group===i+1))
      const node=nodes.get(id)
      node.classList.add('selected')
      node.setAttribute('aria-pressed','true')
      node.setAttribute('tabindex','0')
      const [x,y]=position(id),[u,v]=origin(group)
      pointer.setAttribute('transform',move(x+u,y+v,5))
      pointer.querySelector('text').textContent='M'+num(id,3)
      image.setAttribute('href','#unit'+types[group-1])
      selected=id
    },
    update(id,category,label){
      const node=nodes.get(id)
      if(node.dataset.category!==category){
        node.dataset.category=category
        node.setAttribute('class','machine '+category+(selected===id?' selected':''))
      }
      if(node.getAttribute('aria-label')!==label)node.setAttribute('aria-label',label)
      if(selected===id && preview.getAttribute('class')!==category)preview.setAttribute('class',category)
    }
  }
}
