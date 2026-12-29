/* Old posts -> numeric profile -> same fictional event through the real form. */
import {readFile,readdir} from 'node:fs/promises'
import {join} from 'node:path'
import {spawn} from 'node:child_process'
import {once} from 'node:events'
import assert from 'node:assert/strict'
import checker from './check-word.cjs'
const child=spawn(process.argv[2],['-u','-c',`from model import center
import tempfile
temp=tempfile.TemporaryDirectory()
center.OUT=center.Path(temp.name)
center.bailian.KEY=None
center.local_writer.available=lambda:False
http=center.ThreadingHTTPServer(('127.0.0.1',0),center.Handler)
print(http.server_port)
http.serve_forever()`],{stdio:['ignore','pipe','ignore']})
let browser
try{
 const [port]=await once(child.stdout,'data')
 browser=await checker.browserEngine().launch({channel:'msedge'})
 const base='http://127.0.0.1:'+port.toString().trim()
 const ctx=await browser.newContext({viewport:{width:1240,height:900},acceptDownloads:true})
 ctx.setDefaultTimeout(10000)
 const errors=[],requests=[]
 ctx.on('page',page=>page.on('pageerror',e=>errors.push(e.message)))
 ctx.on('request',r=>{
   if(/^https?:/.test(r.url())&&!r.url().startsWith(base+'/'))errors.push('external request')
   if(r.url()===base+'/generate')requests.push(JSON.parse(r.postData()))
 })
 const p=await ctx.newPage(),$=id=>p.locator('#'+id)
 const root='examples/voice'
 await p.goto(base)
 await $('voicePanel').waitFor()
 await $('doc').setInputFiles(join(root,'相册里的老地方.md'))
 await p.waitForFunction(()=>document.querySelector('#source').value.includes('旧相册'))
 await $('extract').click()
 await p.waitForFunction(()=>document.querySelector('#name').value==='相册里的老地方')
 await p.selectOption('#layout','feature')
 await p.click('#voicePanel summary')
 const dir=join(root,'从问题开始')
 const paths=(await readdir(dir)).filter(s=>s.endsWith('.md')).sort().map(s=>join(dir,s))
 await $('voiceFiles').setInputFiles(paths.slice(0,2))
 await p.waitForFunction(()=>document.querySelector('#voiceStatus').textContent.includes('25 篇'))
 await $('voiceFiles').setInputFiles([...paths,paths[0]])
 await $('voiceResult').waitFor()
 assert.match(await $('voiceSkip').innerText(),/重复 1 篇/)
 assert.equal(await $('voiceFiles').evaluate(e=>e.files.length),0)
 assert(await $('useVoice').isDisabled())
 await $('guided').check()
 await $('shortOption').waitFor()
 assert.equal(await $('shortStrategy').inputValue(),'joint')
 assert(await $('shortStrategy').locator('[value="focus"]').isDisabled())
 await $('shortStrategy').selectOption('scene')
 assert.match(await $('shortHint').textContent(),/按本机规则/)
 assert.match(await $('guidedHint').textContent(),/不调用模型/)
 await $('shortStrategy').selectOption('joint')
 assert(!await $('useVoice').isChecked())
 await $('useVoice').check()
 await p.selectOption('#mode','通知')
 assert(await $('useVoice').isDisabled()&&!await $('useVoice').isChecked())
 assert.match(await $('voiceState').innerText(),/稿型不同/)
 await p.selectOption('#mode','预告')
 assert(!await $('useVoice').isChecked())
 await $('useVoice').check()
 const name=await $('name').inputValue()
 await $('name').fill(name+'试听')
 assert(!await $('useVoice').isChecked())
 await $('name').fill(name)
 const [download]=await Promise.all([p.waitForEvent('download'),$('voiceSave').click()])
 const saved=await readFile(await download.path(),'utf8')
 assert.deepEqual(JSON.parse(saved),JSON.parse(await readFile(join(root,'从问题开始.json'),'utf8')))
 assert(!saved.includes('话筒'))
 await $('voiceClear').click()
 assert(await $('voiceResult').isHidden())
 const put=buf=>$('voiceFile').setInputFiles({name:'写法.json',mimeType:'application/json',buffer:Buffer.from(buf)})
 await put(JSON.stringify({...JSON.parse(saved),tips:'旧文原句'}))
 await p.waitForFunction(()=>document.querySelector('#voiceStatus').textContent.includes('无效'))
 assert(await $('voiceResult').isHidden())
 const outputs=[]
 for(const [index,label] of ['从问题开始','时间在前'].entries()){
   if(index)await p.click('nav a[href="#create"]')
   if(index)await $('voiceFile').setInputFiles(join(root,label+'.json'))
   else await put(saved)
   await p.waitForFunction(n=>document.querySelector('#voiceTips').textContent.includes(n),index?'时间地点先出现':'可先问一个')
   await $('useVoice').check()
   assert(!(await $('ai').isChecked()))
   for(const width of [320,375,390,414,820,1240]){
     await p.setViewportSize({width,height:850})
     await p.evaluate(()=>document.fonts.ready)
     const layout=await $('voicePanel').evaluate(e=>[e.scrollWidth-e.clientWidth,e.getBoundingClientRect().right-innerWidth])
     assert(layout[0]<=1 && layout[1]<=1,width+': '+layout)
     if(process.argv[3]&&[375,1240].includes(width)){
       await $('voicePanel').screenshot({path:join(process.argv[3],label+width+'.png')})
     }
   }
   await $('confirm').check()
   const [response]=await Promise.all([p.waitForResponse(base+'/generate'),$('submit').click()])
   const item=await response.json()
   assert(response.ok(),item.error)
   await $('reviewFlow').waitFor()
   assert.match(await $('reviewFlow').textContent(),/所选旧稿/)
   assert.equal(item.guidance.reference.source,'selected')
   assert.equal(item.guidance.order[0],index?'时地':'正文1')
   assert.equal(item.guidance.calls,0)
   assert.equal(item.copy.body.includes('旧相册里，你们组想挑哪一张？'),!index)
   assert(item.copy.body.includes('也可以只来听故事。'))
   outputs.push(item)
 }
 assert.equal(requests.length,2)
 assert(requests.every(q=>q.voice?.schema==='sqtp.voice.v1'&&q.voice.count===4&&!q.ai&&q.guided))
 const memory=await p.evaluate(()=>JSON.stringify([localStorage,sessionStorage]))
 for(const s of ['话筒','社员示范检查树牌','青禾大学自然观察社','周五来坐坐','旧文原句']){
   assert(!JSON.stringify([memory,outputs,requests]).includes(s),s)
 }
 await p.reload()
 await $('voicePanel').waitFor({state:'attached'})
 assert(!(await $('useVoice').isChecked()))
 assert.equal(await $('voiceCount').textContent(),'')
 assert.deepEqual(errors,[])
 console.log('旧稿分析通过，2 组独立写法 × 6 档宽度，旧文未进入生成请求或本地历史')
}finally{
 await browser?.close()
 child.kill()
}
