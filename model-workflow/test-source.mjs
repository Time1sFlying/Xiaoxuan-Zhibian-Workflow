/* Split headings, competing sessions and explicit user selection in a real local browser. */
import {spawn} from 'node:child_process'
import {once} from 'node:events'
import assert from 'node:assert/strict'
import {mkdir} from 'node:fs/promises'
import {join} from 'node:path'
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
 const p=await browser.newPage({viewport:{width:1250,height:980}})
 const errors=[]
 p.on('pageerror',e=>errors.push(e.message))
 p.on('request',req=>{
   if(/^https?:/.test(req.url())&&!req.url().startsWith(base+'/'))errors.push('external')
   if(req.url().startsWith(base+'/generate'))errors.push('unexpected generation')
 })
 p.setDefaultTimeout(6000)
 const $=id=>p.locator('#'+id)
 const selected=()=>p.evaluate(()=>{const el=document.getElementById('source');return el.value.slice(el.selectionStart,el.selectionEnd)})
 const extract=async source=>{
   await $('source').fill(source)
   await Promise.all([p.waitForResponse(r=>r.url()===base+'/extract'),$('extract').click()])
   await $('proofCount').waitFor()
   await p.waitForFunction(()=>!document.querySelector('main').inert)
 }
 const fixed='周六下午放映会 🎞️\n活动名称：周六下午放映会\n主办方：校电影学会\n'
 const first='5月11日（周六）13:00—14:00',second='5月11日（周六）15:00—16:00'
 const notice=fixed+'时间 / Time\n'+first+'\n地点 / Venue\n旧礼堂一楼\n报名方式 / Registration'
 const longer=notice+'\n\n第二场\n时间\n'+second+'\n地点：东区报告厅\n备注：登记后等候确认。'
 await p.goto(base)
 await extract(notice)
 assert.equal(await $('date').inputValue(),first)
 assert.equal(await $('place').inputValue(),'旧礼堂一楼')
 assert.equal(await $('signup').inputValue(),'')
 assert.match(await $('intakeNote').innerText(),/二维码/)
 await $('sourceProof').locator('summary').click()
 await $('sourceLines').locator('[data-field=date]').click()
 assert.equal(await selected(),first)
 assert.equal(await $('sourceTarget').inputValue(),'date')
 await extract(longer)
 assert.equal(await $('place').inputValue(),'')
 assert.equal(await $('date').inputValue(),'')
 assert.equal(await $('sourceLines').locator('[data-verify=true]').count(),4)
 assert.equal(await $('sourcePairs').locator('button').count(),2)
 await $('sourcePairs').locator('button').last().click()
 assert.equal(await $('place').inputValue(),'东区报告厅')
 assert.equal(await $('date').inputValue(),second)
 await $('sourceUndo').click()
 assert.equal(await $('date').inputValue(),'')
 assert.equal(await $('place').inputValue(),'')
 const shots=process.argv[3]
 if(shots)await mkdir(shots,{recursive:true})
 for(const width of [320,360,375,390,415,540,768,820,1260]){
   await p.setViewportSize({width,height:1060})
   await $('sourceLines').locator('[data-field=date]').last().click()
   assert.equal(await selected(),second)
   assert.equal(await $('sourceTarget').inputValue(),'date')
   const overflow=await p.evaluate(()=>['sourceProof','sourcePairs','sourceLines','selectionRow','source','create'].filter(id=>{
     const e=document.getElementById(id)
     return e.scrollWidth>e.clientWidth+2
   }))
   assert.deepEqual(overflow,[],String(width)+' '+overflow)
   if(shots&&[360,1260].includes(width)){
     await $('source').evaluate(e=>e.scrollIntoView({block:'start'}))
     await p.screenshot({path:join(shots,'source-'+width+'.png')})
   }
 }
 await $('confirm').check()
 await $('sourceApply').click()
 assert.equal(await $('date').inputValue(),second)
 assert.equal(await $('place').inputValue(),'')
 assert(!await $('confirm').isChecked())
 await $('sourceUndo').click()
 assert.equal(await $('date').inputValue(),'')
 await $('date').fill('手写时间')
 await $('sourceLines').locator('[data-field=date]').first().click()
 assert.equal(await selected(),first)
 await $('sourceApply').click()
 await $('sourceUndo').click()
 assert.equal(await $('date').inputValue(),'手写时间')
 await $('sourceLines').locator('[data-field=place]').last().click()
 assert.equal(await selected(),'东区报告厅')
 await $('sourceApply').click()
 assert.equal(await $('place').inputValue(),'东区报告厅')
 await $('place').fill('人工更正')
 assert(await $('sourceUndo').isHidden())
 await $('source').evaluate(el=>{el.focus();el.setSelectionRange(el.value.indexOf('登记后'),el.value.length)})
 await $('selectionRow').waitFor()
 await $('sourceTarget').selectOption('detail')
 await $('sourceApply').click()
 assert.equal(await $('detail').inputValue(),'登记后等候确认。')
 await $('source').fill('另一份新稿。')
 assert(await $('sourceProof').isHidden())
 assert(await $('selectionRow').isHidden())
 assert.equal(await $('place').inputValue(),'人工更正')
 await $('sample').click()
 assert(await $('sourceUndo').isHidden())
 assert(await $('choiceStatus').isHidden())
 assert.deepEqual(errors,[])
 console.log('9 档宽度，原文定位、冲突留空、单项填写和撤销均通过。')
}finally{
 await browser?.close()
 child.kill()
}
