/* Offline studio. Check the live suggestion, fallback, override and exported poster. */
import {spawn} from 'node:child_process'
import {once} from 'node:events'
import assert from 'node:assert/strict'
import checker from './check-word.cjs'
const processCode=`from model import center
import tempfile
temp=tempfile.TemporaryDirectory()
center.OUT=center.Path(temp.name)
center.bailian.KEY=None
center.local_writer.available=lambda:False
server=center.ThreadingHTTPServer(('127.0.0.1',0),center.Handler)
print(server.server_port)
server.serve_forever()`
const child=spawn(process.argv[2],['-u','-c',processCode],{stdio:['ignore','pipe','inherit']})
let browser
try{
 const [port]=await once(child.stdout,'data')
 const base='http://127.0.0.1:'+port.toString().trim()
 browser=await checker.browserEngine().launch({channel:'msedge'})
 const p=await browser.newPage({viewport:{width:1250,height:930}})
 p.setDefaultTimeout(16000)
 const errors=[],suggestions=[]
 p.on('pageerror',e=>errors.push(e.message))
 p.on('request',req=>{
   if(/^https?:/.test(req.url())&&!req.url().startsWith(base+'/'))errors.push('external')
   if(req.url()===base+'/illustration')suggestions.push(JSON.parse(req.postData()))
 })
 const $=id=>p.locator('#'+id)
 const tile=key=>p.locator('#themes button[data-key="'+key+'"]')
 await p.goto(base)
 await p.locator('#showScene',{hasText:/·/}).waitFor()
 await tile('glider').waitFor({state:'attached'})
 assert(await tile('glider').isHidden())
 assert(await tile('garden').isVisible())
 await $('guided').check()
 const detail='队员在田径场试飞两架纸滑翔机。大家在看台上把每次落地的位置标到图上。只有队员能进场捡飞机。遇雨改看试飞录像。'
 for(const [k,v] of Object.entries({name:'航模队·试飞日',account:'青禾航模队',date:'2030 年 3 月 10 日 14:00',place:'校园南田径场',signup:'在社团主页填表，凭确认邮件入场。',detail}))await $(k).fill(v)
 await $('artChoice').waitFor()
 assert.match(await $('choiceTitle').textContent(),/自动选图 · 操场试飞/)
 await $('showScene').click()
 await $('artChoice').scrollIntoViewIfNeeded()
 for(const width of [320,375,414,781,830,1250]){
   await p.setViewportSize({width,height:990})
   const excess=await $('localArt').evaluate(e=>Math.max(e.scrollWidth-e.clientWidth,e.getBoundingClientRect().right-innerWidth))
   assert(excess<=1,width+' '+excess)
   assert(await tile('glider').isVisible())
   assert(await tile('garden').isHidden())
   assert.equal(await p.locator('#themes [aria-pressed=true]').count(),1)
 }
 if(process.argv[3]){
   await $('localArt').evaluate(e=>Promise.all(Array.from(e.querySelectorAll('img[src]'),img=>img.decode())))
   await $('localArt').screenshot({path:process.argv[3]})
 }
 await tile('skates').click()
 await $('showSimple').click()
 assert.match(await $('choiceTitle').textContent(),/已选 · 轮滑场边/)
 await $('detail').fill('这里只有理论介绍。')
 assert.match(await $('choiceTitle').textContent(),/轮滑场边/)
 await tile('auto').click()
 await p.waitForResponse(base+'/illustration')
 assert(await $('artChoice').isHidden())
 await $('detail').fill(detail)
 await $('artChoice').waitFor()
 await p.setInputFiles('#photo','themes/garden.png')
 await $('pic').waitFor()
 assert(await $('artChoice').isHidden())
 await $('remove').click()
 await $('artChoice').waitFor()
 await $('mode').selectOption('通知')
 await $('artChoice').waitFor({state:'hidden'})
 await $('mode').selectOption('预告')
 await $('artChoice').waitFor()
 await $('confirm').check()
 const [res]=await Promise.all([p.waitForResponse(base+'/generate'),$('submit').click()])
 const item=await res.json()
 assert(res.ok(),item.error)
 assert.equal(item.theme,'glider')
 assert.equal(item.guidance.actual_layout,'column')
 assert.equal(item.copy.poster.split('\n')[1],'在看台上把每次落点标到图上')
 assert(item.copy.body.includes('只有队员能进场捡飞机。'))
 assert(item.copy.body.includes('遇雨改看试飞录像。'))
 assert.match(item.artSource,/操场试飞/)
 assert.match(item.artPrompt,/折纸滑翔机/)
 assert.equal(await $('artText').inputValue(),item.artPrompt)
 assert.equal(await p.locator('#retheme option[value=glider]').count(),1)
 assert(suggestions.length>=4)
 assert(suggestions.every(o=>Object.keys(o).every(k=>['mode','name','account','date','detail'].includes(k))))
 assert.deepEqual(errors,[])
 console.log('场景选图通过。已检查 6 档宽度、手选优先、上传、稿型变化、自动建议和竖排海报。')
}finally{
 await browser?.close()
 child.kill()
}
