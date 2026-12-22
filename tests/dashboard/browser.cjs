// Optional, local fixture only. See docs/dashboard.md.
const {chromium} = require('playwright-core')
const assert = require('node:assert/strict')
const origin = 'http://127.0.0.1:18731'
async function run(){
  const browser=await chromium.launch({
    executablePath:process.env.CHROME_PATH || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    headless:true, args:['--disable-background-networking','--no-first-run']
  })
  try{
    const page=await browser.newPage({viewport:{width:1440,height:900}})
    page.setDefaultTimeout(5000)
    const errors=[], requests=[]
    page.on('pageerror',e=>errors.push(e.message))
    await page.route('**/*',route=>{
      const req=route.request()
      if(!req.url().startsWith(origin+'/'))return route.abort()
      if(req.url().endsWith('/api/llm/generate')){
        assert.equal(req.headers().authorization,undefined)
        requests.push(req.postDataJSON())
      }
      return route.continue()
    })
    await page.goto(origin)
    assert.match(await page.title(),/LOCAL FIXTURES/)
    await page.waitForSelector('.connection.live')
    assert.equal(await page.locator('.machine').count(),100)
    assert.equal(await page.locator('.zone').count(),10)
    const zones=await page.locator('.zone').evaluateAll(zones=>zones.map(z=>
      [...z.querySelectorAll('.machine')].map(m=>Number(m.dataset.mid)).sort((a,b)=>a-b)))
    for(let z=0;z<10;z++)assert.deepEqual(zones[z],Array.from({length:10},(_,i)=>z*10+i+1))
    for(const [id,cat] of [[1,'low'],[2,'medium'],[3,'high'],[4,'pending'],[5,'low'],[6,'medium']]){
      assert.equal(await page.getAttribute('[data-mid="'+id+'"]','data-category'),cat)
    }
    // The preview alternates exactly 24 and 72 hours via the prediction callback.
    for(const [category,color] of [['medium','rgb(255, 182, 72)'],['high','rgb(88, 228, 174)']]){
      await page.waitForFunction(([cat,expected])=>{
        const machine=document.querySelector('[data-mid="100"]')
        return machine.dataset.category===cat && getComputedStyle(machine).color===expected
      },[category,color])
    }
    // Check actual SVG hit testing rather than dispatching a synthetic click on a hidden node.
    const points=await page.locator('.machine').evaluateAll(nodes=>nodes.map(n=>{
      const p=new DOMPoint(0,-22).matrixTransform(n.getScreenCTM())
      return {x:p.x,y:p.y,id:Number(n.dataset.mid)}
    }))
    for(const p of points){
      await page.mouse.click(p.x,p.y)
      assert.equal(await page.getAttribute('.machine.selected','data-mid'),String(p.id))
    }
    console.log('100 physical click targets, 10 group mappings, all RUL boundaries OK')
    await page.locator('[data-zone="3"] .zone-tag').click()
    assert.equal(await page.locator('.machine:visible').count(),10)
    await page.locator('[data-mid="21"]').focus()
    await page.keyboard.press('ArrowRight')
    assert.equal(await page.textContent('#name'),'Machine 022')
    await page.keyboard.press('ArrowLeft')
    await page.click('#overview')
    await page.click('#list-tab')
    await page.locator('#rows button').first().click()
    assert.equal(await page.textContent('#rul'),'0.0')
    await page.click('#map-tab')
    await page.selectOption('#zone','3')
    assert.equal(await page.textContent('#rotate'),'0.0')
    await page.evaluate(()=>{window.original=document.querySelector('[data-mid="21"]')})
    await page.fill('#question','How long?')
    const count=await page.textContent('#telemetry')
    await page.click('#send')
    await page.waitForSelector('.waiting')
    await page.fill('#question','draft')
    await page.press('#question','Enter')
    await page.click('#next')
    await page.waitForSelector('.turn details')
    assert.deepEqual(requests,[{prompt:'How long?',machine_id:21}])
    assert.equal(await page.inputValue('#question'),'draft')
    assert.equal(await page.textContent('#name'),'Machine 022')
    assert.match(await page.textContent('.response'),/Machine 21.*🔧 <b>Plain text<\/b>/)
    assert.equal(await page.locator('.response b').count(),0)
    assert.notEqual(count,await page.textContent('#telemetry'))
    assert(await page.evaluate(()=>window.original===document.querySelector('[data-mid="21"]')))
    await page.click('summary')
    assert.match(await page.textContent('details'),/Browser end to end/)
    assert.match(await page.textContent('details'),/Inference RAMUnavailable/)
    await page.selectOption('#context','general')
    await page.click('#send')
    await page.waitForSelector('.waiting')
    await page.click('#stop')
    await page.waitForSelector('.notice:not(:empty)')
    assert.deepEqual(requests[1],{prompt:'draft'})
    await page.click('#clear')
    assert.equal(await page.locator('.turn').count(),0)
    console.log('Zone focus, list, keyboard, actual WS updates, streaming and cancellation OK')
    await page.route(origin+'/api/llm/generate',route=>route.fulfill({status:503,body:'private upstream detail'}))
    await page.fill('#question','offline fixture')
    await page.click('#send')
    await page.waitForSelector('.notice:not(:empty)')
    assert.match(await page.textContent('.notice'),/Monitoring is unaffected/)
    assert.equal(await page.isEnabled('#send'),true)
    await page.click('#overview')
    await page.click('#list-tab')
    const scroll=await page.locator('.table-wrap').evaluate(el=>{el.scrollTop=140;return el.scrollTop})
    assert(scroll>0)
    const before=await page.textContent('#telemetry')
    await page.waitForFunction(previous=>document.querySelector('#telemetry').textContent!==previous,before)
    assert.equal(await page.locator('.table-wrap').evaluate(el=>el.scrollTop),scroll)
    await page.click('#map-tab')
    await page.click('#clear')
    console.log('Unavailable measurements, disabled gateway and list scroll persistence OK')
    await page.evaluate(async()=>{
      const {readEvents}=await import('/static/assistant.js')
      const raw='event: generated\r\ndata: {"text":"İ 🔧"}\r\n\r\nevent: metrics\ndata: {"status":"completed"}\n\n'
      const bytes=new TextEncoder().encode(raw)
      for(let i=1;i<=bytes.length;i++){
        const events=[]
        const stream=new ReadableStream({start(controller){
          controller.enqueue(bytes.slice(0,i))
          controller.enqueue(bytes.slice(i))
          controller.close()
        }})
        await readEvents(stream,(evt,data)=>{events.push([evt,data]);return evt==='metrics'})
        if(events.length!==2 || events[0][1].text!=='İ 🔧')throw new Error('Split '+i)
      }
    })
    for(const [width,height] of [[1280,760],[1024,768],[768,1024],[390,844],[360,800]]){
      await page.setViewportSize({width,height})
      assert.equal(await page.evaluate(()=>document.body.scrollWidth),width)
    }
    assert.deepEqual(errors,[])
    console.log('UTF-8 and CRLF split boundaries, five responsive viewports, no page errors OK')
  }finally{await browser.close()}
}
run().catch(e=>{console.error(e);process.exitCode=1})
