import './icons.js'
import {createFactory} from './factory.js'
import {setupAssistant} from './assistant.js'

const $=id=>document.getElementById(id)
const pad=(id,n=2)=>String(id).padStart(n,'0')
const groupOf=id=>Math.ceil(id/10)
const nameOf=id=>'Machine '+pad(id,3)
const keys=['volt','rotate','pressure','vibration']
const formatter=new Intl.NumberFormat('en-US',{minimumFractionDigits:1,maximumFractionDigits:2})
const fmt=value=>Number.isFinite(value)?formatter.format(value):'—'
const put=(el,value)=>{if(el.textContent!==String(value))el.textContent=value}
const category=hours=>!Number.isFinite(hours)?'pending':hours<24?'low':hours<72?'medium':'high'
const categories={pending:'Unavailable',low:'Below 24 h',medium:'24 to < 72 h',high:'72 h or more'}
let selected=21, zone=0, data=null, interacted=false, list=false
const factory=createFactory($('factory'),$('preview'),pick,focusZone)
const assistant=setupAssistant(()=>selected)
const table=document.querySelector('.table-wrap')
const rows=new Map()
for(let z=1;z<=10;z++)$('zone').add(new Option('Zone '+pad(z),z))
for(let id=1;id<=100;id++){
  const tr=$('rows').insertRow()
  const button=document.createElement('button')
  button.textContent=nameOf(id)
  button.onclick=()=>pick(id)
  tr.insertCell().append(button)
  tr.insertCell().textContent=pad(groupOf(id))
  for(let i=0;i<6;i++)tr.insertCell().textContent='—'
  rows.set(id,tr)
}

function inspect(){
  const m=data?.machines[selected]
  const cat=category(m?.rul_hours)
  put($('rul'),fmt(m?.rul_hours))
  put($('status'),categories[cat])
  $('category').className='badge '+cat
  for(const key of keys)put($(key),fmt(m?.telemetry?.[key]))
  const err=m?.last_error
  put($('error'),err?[err.errorID??'Unknown',err.datetime].filter(v=>v!=null).join(' · '):'None observed')
  put($('telemetry-at'),m?.telemetry_at??'—')
  put($('prediction-at'),m?.prediction_at??'—')
}
function updateMachines(){
  for(let id=1;id<=100;id++){
    const m=data?.machines[id],cat=category(m?.rul_hours)
    const value=cat==='pending'?'RUL unavailable':fmt(m.rul_hours)+' h'
    factory.update(id,cat,nameOf(id)+' · Zone '+pad(groupOf(id))+' · '+value)
    if(list){
      const cells=rows.get(id).cells
      if(cells[2].dataset.category!==cat){
        const dot=document.createElement('i')
        dot.className='rul-dot '+cat
        cells[2].replaceChildren(dot,document.createElement('span'))
        cells[2].dataset.category=cat
      }
      put(cells[2].lastChild,value)
      keys.forEach((key,i)=>put(cells[i+3],fmt(m?.telemetry?.[key])))
      put(cells[7],m?.last_error?.errorID??'—')
    }
  }
  inspect()
}
function showSelection(){
  $('zone').value=zone
  $('overview').hidden=!zone
  put($('name'),nameOf(selected))
  put($('group'),'Zone '+pad(groupOf(selected)))
  factory.select(selected,zone)
  for(const [id,tr] of rows){
    tr.hidden=zone!==0 && groupOf(id)!==zone
    tr.classList.toggle('selected',id===selected)
  }
  assistant.selection(nameOf(selected))
  updateMachines()
}
function pick(id){
  interacted=true
  selected=id
  showSelection()
}
function focusZone(z){
  zone=z
  if(z && groupOf(selected)!==z)selected=10*(z-1)+1
  table.scrollTop=0
  pick(selected)
}
function cycle(step){
  const first=zone?(zone-1)*10+1:1, n=zone?10:100
  pick(first+(selected-first+step+n)%n)
  if(list)rows.get(selected).scrollIntoView({block:'nearest'})
}
$('prev').onclick=()=>cycle(-1)
$('next').onclick=()=>cycle(1)
$('zone').onchange=e=>focusZone(Number(e.target.value))
$('overview').onclick=()=>focusZone(0)
function view(useList){
  list=useList
  $('stage').hidden=list
  table.hidden=!list
  $('map-tab').setAttribute('aria-pressed',String(!list))
  $('list-tab').setAttribute('aria-pressed',String(list))
  updateMachines()
}
$('map-tab').onclick=()=>view(false)
$('list-tab').onclick=()=>view(true)
$('info').onclick=()=>{
  $('note').hidden=!$('note').hidden
  $('info').setAttribute('aria-expanded',String(!$('note').hidden))
}
document.addEventListener('keydown',e=>{
  if(e.key==='Escape'){
    if(!$('note').hidden)$('info').click()
    else if($('assistant').classList.contains('expanded'))$('expand').click()
    else if(zone)focusZone(0)
  }
})
$('fullscreen').hidden=!document.fullscreenEnabled
$('fullscreen').onclick=()=>document.fullscreenElement?document.exitFullscreen():document.documentElement.requestFullscreen()
function clock(){put($('clock'),new Date().toISOString().slice(11,19)+' UTC')}
clock()
setInterval(clock,1000)
function connection(text,live=false){
  put($('conn'),text)
  $('connection').classList.toggle('live',live)
}
function render(snapshot){
  if(!snapshot?.machines || !snapshot.messages)return
  const first=data===null
  data=snapshot
  if(first && !interacted && Number.isInteger(data.group_id) && data.group_id>=1 && data.group_id<=10){
    selected=(data.group_id-1)*10+1
    showSelection()
  }else updateMachines()
  for(const [label,value] of Object.entries({count:data.machine_count,telemetry:data.messages.telemetry,
    errors:data.messages.errors,preds:data.messages.predictions})){
    put($(label),value?.toLocaleString('en-US')??'—')
  }
}
function connect(){
  const socket=new WebSocket((location.protocol==='https:'?'wss://':'ws://')+location.host+'/ws')
  socket.onmessage=e=>{
    try{
      render(JSON.parse(e.data))
      connection(data?.connected?'NATS connected':'NATS offline',!!data?.connected)
    }catch{connection('Invalid update')}
  }
  socket.onclose=()=>{connection('Reconnecting…');setTimeout(connect,2000)}
  socket.onerror=()=>socket.close()
}
showSelection()
fetch('/api/state').then(r=>r.json()).then(s=>{if(!data)render(s)}).catch(()=>{})
connect()
