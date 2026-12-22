import {icon} from './icons.js'

const $=id=>document.getElementById(id)
const node=(tag,text,style)=>{
  const el=document.createElement(tag)
  if(text!=null)el.textContent=text
  if(style)el.className=style
  return el
}

// Decode each chunk incrementally and dispatch only complete SSE records.
export async function readEvents(body, consume){
  const decoder=new TextDecoder(),reader=body.getReader()
  let buffer='',event='',data=[]
  try{
    while(true){
      const {done,value}=await reader.read()
      buffer+=decoder.decode(value,{stream:!done})
      let index
      while((index=buffer.indexOf('\n'))!==-1){
        const line=buffer.slice(0,index).replace(/\r$/,'')
        buffer=buffer.slice(index+1)
        if(line.startsWith('event:'))event=line.slice(6).trim()
        if(line.startsWith('data:'))data.push(line.slice(5).replace(/^ /,''))
        if(!line){
          if(data.length && event && consume(event,JSON.parse(data.join('\n'))))return
          data=[]
          event=''
        }
      }
      if(done)throw new Error('Stream interrupted')
    }
  }finally{
    await reader.cancel().catch(()=>{})
    reader.releaseLock()
  }
}

function performancePanel(metrics,meta,observed){
  const panel=node('details')
  const unit=(v,suffix)=>Number.isFinite(v)?v.toLocaleString('en-US',{maximumFractionDigits:2})+suffix:'Unavailable'
  const speed=v=>unit(v,' tok/s')
  const ms=v=>unit(v,' ms')
  const summary=['Performance',metrics.status]
  if(Number.isFinite(metrics.decode_tokens_per_second))summary.push(speed(metrics.decode_tokens_per_second))
  panel.append(node('summary',summary.filter(Boolean).join(' · ')))
  const dl=node('dl')
  for(const [label,value] of [
    ['Status',metrics.status],['Model',metrics.model??meta?.model],['Quantization',metrics.quantization],
    ['CPU threads',metrics.threads],['Context tokens',metrics.context],
    ['Gateway TTFT',ms(metrics.ttft_ms)],['Gateway inference',ms(metrics.total_latency_ms)],
    ['Browser end to end',ms(observed)],['Prompt tokens',metrics.prompt_tokens],
    ['Generated tokens',metrics.completion_tokens],['Prefill',speed(metrics.prefill_tokens_per_second)],
    ['Decode',speed(metrics.decode_tokens_per_second)],['Inference CPU',unit(metrics.inference_cpu_pct,'%')],
    ['Inference RAM',memory(metrics.inference_rss_bytes)]
  ]){
    dl.append(node('dt',label),node('dd',value??'Unavailable'))
  }
  function memory(bytes){return Number.isFinite(bytes)?unit(bytes/1048576,' MiB'):'Unavailable'}
  panel.append(dl)
  return panel
}

const prompts=[
  ['Explain RUL','Explain what remaining useful life means.'],
  ['RUL estimate','What is the predicted remaining useful life of this machine?'],
  ['Telemetry summary','Summarize the available machine telemetry.'],
  ['Missing data','What information is missing about this machine?']
]
const reasons={
  timeout:'The assistant timed out. Try a shorter question.',
  context_exceeded:'This question exceeds the model context. Try shortening it.',
  runtime_mismatch:'The assistant configuration needs attention.',
  connection_error:'The inference service is unreachable.',
  incomplete_stream:'The response was interrupted. Please try again.',
  gateway_error:'The gateway connection was interrupted.'
}
const httpErrors={
  403:'Open the dashboard directly to send a question.',
  413:'Your message is too large.',
  422:'Enter a question of up to 1,200 characters.',
  429:'Another question is running. Try again shortly.',
  502:'The assistant is unavailable. Check the gateway connection.',
  503:'Assistant unavailable or not configured. Monitoring is unaffected.',
  504:reasons.timeout
}

export function setupAssistant(selected){
  const form=$('chat-form'),input=$('question'),context=$('context'),intro=$('intro')
  const history=$('history'),body=history.parentElement,assistant=$('assistant')
  let running=null
  function expand(on){
    assistant.classList.toggle('expanded',on)
    $('expand').setAttribute('aria-expanded',String(on))
    $('expand').title=on?'Collapse assistant':'Expand assistant'
    $('expand').setAttribute('aria-label',$('expand').title)
    icon($('expand'),on?'shrink':'expand')
  }
  $('expand').onclick=()=>expand(!assistant.classList.contains('expanded'))
  function reset(){
    running?.abort()
    running=null
    busy(false)
    history.replaceChildren()
    intro.hidden=false
    body.scrollTop=0
  }
  $('clear').onclick=reset
  function busy(on){
    $('send').disabled=on
    $('send').hidden=on
    $('stop').hidden=!on
    $('suggest').disabled=on
  }
  function suggestions(){
    const general=context.value==='general'
    context.parentElement.classList.toggle('general',general)
    $('suggestions').replaceChildren()
    for(const [label,prompt] of (general?prompts.slice(0,1):prompts.slice(1))){
      const button=node('button',label)
      button.title=prompt
      button.onclick=()=>{
        input.value=prompt
        if(history.childElementCount)intro.hidden=true
        input.focus()
      }
      $('suggestions').append(button)
    }
  }
  context.onchange=suggestions
  $('suggest').onclick=()=>{
    intro.hidden=!intro.hidden
    body.scrollTop=0
  }
  suggestions()
  $('stop').onclick=()=>running?.abort()
  input.onkeydown=e=>{
    if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){
      e.preventDefault()
      if(!running)form.requestSubmit()
    }
  }
  form.onsubmit=async e=>{
    e.preventDefault()
    const prompt=input.value.trim()
    if(!prompt || running)return
    const request={prompt}
    const attached=context.value==='machine'
    if(attached)request.machine_id=selected()
    const label=attached?context.selectedOptions[0].textContent+' snapshot':'General'
    const controller=new AbortController()
    running=controller
    busy(true)
    intro.hidden=true
    input.value=''
    const turn=node('article',null,'turn')
    const reply=node('div','Waiting for first token','response waiting')
    const notice=node('p','','notice')
    turn.append(node('div',prompt,'user'),node('div','AI explanation · '+label,'byline'),reply,notice)
    history.append(turn)
    body.scrollTop=body.scrollHeight
    let meta=null,started=false
    const start=performance.now()
    const fail=message=>{
      notice.textContent=message
      reply.classList.remove('waiting')
      if(!started)reply.textContent=''
    }
    try{
      const response=await fetch('/api/llm/generate',{
        method:'POST',headers:{'Content-Type':'application/json',Accept:'text/event-stream'},
        body:JSON.stringify(request),signal:controller.signal
      })
      if(!response.ok){
        fail(httpErrors[response.status]??'Could not send this question.')
        return
      }
      await readEvents(response.body,(event,value)=>{
        if(controller.signal.aborted)throw new Error('cancelled')
        const follow=body.scrollHeight-body.scrollTop-body.clientHeight<48
        if(event==='metadata')meta=value
        if(event==='generated' && typeof value.text==='string' && value.text){
          if(!started){
            started=true
            reply.classList.remove('waiting')
            reply.textContent=''
          }
          reply.append(document.createTextNode(value.text))
        }
        if(event==='metrics'){
          const elapsed=performance.now()-start
          if(value.status!=='completed'){
            fail(value.status==='cancelled'?'Generation cancelled.':reasons[value.error]??'Generation failed. Try again.')
          }else if(!started)fail('The model returned no text.')
          turn.append(performancePanel(value,meta,elapsed))
        }
        if(follow)body.scrollTop=body.scrollHeight
        return event==='metrics'
      })
    }catch{
      fail(controller.signal.aborted?'Generation cancelled.':'Response interrupted. Check the connection and try again.')
    }finally{
      if(running===controller){
        running=null
        busy(false)
      }
    }
  }
  return {selection(name){context.options[0].textContent=name}}
}
