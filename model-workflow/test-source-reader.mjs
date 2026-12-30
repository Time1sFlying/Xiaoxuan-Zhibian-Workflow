/* node test-source-reader.mjs python3 [screenshot-directory]
   A fresh browser and temporary server. Never use the system clipboard or a writer. */
import assert from 'node:assert/strict'
import {spawn} from 'node:child_process'
import {once} from 'node:events'
import {mkdir} from 'node:fs/promises'
import {join} from 'node:path'
import checker from './check-word.cjs'

const server=spawn(process.argv[2]||'python3',['-u','-c',`from model import center
import tempfile
temp=tempfile.TemporaryDirectory()
center.OUT=center.Path(temp.name)
center.TEXT_API=center.bailian.KEY=None
center.local_writer.available=lambda:False
center.bailian.enabled=lambda:False
center.Handler.log_message=lambda *args:None
server=center.ThreadingHTTPServer(('127.0.0.1',0),center.Handler)
print(server.server_port)
server.serve_forever()`],{stdio:['ignore','pipe','inherit']})
let browser
try{
 const [port]=await once(server.stdout,'data')
 const base='http://127.0.0.1:'+port.toString().trim()
 const shots=process.argv[3]
 if(shots)await mkdir(shots,{recursive:true})
 browser=await checker.browserEngine().launch({channel:'msedge',headless:true})
 const p=await browser.newPage({viewport:{width:1150,height:960}})
 p.setDefaultTimeout(5000)
 const errors=[],posts=[]
 p.on('pageerror',e=>errors.push(e.message))
 await p.route('**/*',route=>{
   const r=route.request(),url=new URL(r.url())
   if(url.origin!==base||(r.method()==='POST'&&!['/source/prepare','/source/check','/illustration','/read/txt'].includes(url.pathname)&&
      !(url.pathname==='/extract'&&r.postDataJSON().ai===false))){
     errors.push('unexpected '+url.pathname)
     return route.abort()
   }
   if(url.pathname.startsWith('/source/'))posts.push([url.pathname,r.postDataJSON()])
   return route.continue()
 })
 await p.addInitScript(()=>{
   Object.defineProperty(navigator,'clipboard',{value:{writeText:async text=>{
     if(window.denyCopy)throw Error()
     window.copied=text
   }}})
 })
 const $=id=>p.locator('#'+id)
 const choice=field=>$('readerChoices').locator('[data-field="'+field+'"]')
 const pick=field=>choice(field).getByRole('checkbox')
 const selected=()=>$('source').evaluate(e=>e.value.slice(e.selectionStart,e.selectionEnd))
 const prepare=async()=>{
   await $('readerPrepare').click()
   await $('readerPrompt').waitFor()
   return (await $('readerPrompt').inputValue()).match(/"batch"\s*:\s*"([a-f0-9]+)"/)[1]
 }
 const check=async answer=>{
   await $('readerReply').fill(typeof answer==='string'?answer:JSON.stringify(answer))
   await $('readerCheck').click()
   await p.waitForFunction(()=>!document.getElementById('readerCheck').disabled)
 }
 const widths=async stage=>{
   for(const width of [320,360,390,415,540,780,820,1260]){
     await p.setViewportSize({width,height:960})
     const overflow=await $('sourceReader').evaluate(root=>[root,...root.querySelectorAll('details,div,textarea,button,p')].filter(e=>e.scrollWidth>e.clientWidth+2).map(e=>e.id||e.tagName))
     assert.deepEqual(overflow,[],stage+' @ '+width+': '+overflow)
     if(shots&&[320,1260].includes(width))await $('sourceReader').screenshot({path:join(shots,stage+'-'+width+'.png')})
   }
 }
 const text='🎐校工艺社举办“纸桥实验”。\n\n5月8日 14:00，在河畔工坊动手做纸桥。\n仅限大一学生。请于5月6日前在班级群报名。\n每组领取两张纸。随后搭桥，测试纸桥能承受几枚硬币。\n联系人：示例姓名，电话：13900000000'
 await p.goto(base)
 await $('sourceReader').locator('summary').first().click()
 assert(await $('readerPrepare').isDisabled())
 await $('source').fill(text)
 await $('place').fill('手写地点')
 await $('detail').fill('手写流程')
 await $('confirm').check()
 assert.deepEqual(posts,[])
 const batch=await prepare()
 assert.deepEqual(posts,[['/source/prepare',{text,mode:'预告'}]])
 const prompt=await $('readerPrompt').inputValue()
 assert(!/13900000000|示例姓名/.test(prompt))
 assert.match(await $('readerWarnings').innerText(),/略过/)
 await $('readerCopy').click()
 assert.equal(await p.evaluate(()=>window.copied),prompt)
 await p.evaluate(()=>window.denyCopy=true)
 await $('readerCopy').click()
 assert(await $('readerPrompt').evaluate(e=>e.selectionStart===0&&e.selectionEnd===e.value.length))
 await widths('task')
 await check('{"batch":"'+batch+'","name":[1,"纸桥实验"],"name":[1,"纸桥实验"]}')
 assert.equal(await $('readerStatus').getAttribute('data-error'),'true')
 assert(await $('readerResult').isHidden())
 await check({batch:'错误批次'})
 assert.match(await $('readerStatus').innerText(),/batch/)
 await check({batch,date:[2,'5月9日']})
 assert(await $('readerResult').isHidden())
 assert.match(await $('readerWarnings').innerText(),/未取用/)
 const answer={batch,name:[1,'纸桥实验'],account:[1,'校工艺社'],date:[2,'5月8日 14:00'],place:[2,'河畔工坊'],
   audience:[3,'仅限大一学生'],signup:[4,'请于5月6日前在班级群报名。'],deadline:[4,'5月6日'],detail:[5,6],keep:[5]}
 await check(answer)
 assert.equal(posts.at(-1)[1].reply,JSON.stringify(answer))
 assert.equal(await $('readerChoices').getByRole('checkbox').count(),8)
 assert.equal(await choice('detail').locator('[data-marked]').count(),1)
 assert(await $('readerApply').isDisabled())
 assert(await $('confirm').isChecked())
 assert.equal(await $('name').inputValue(),'')
 assert(await pick('place').isDisabled())
 assert(await pick('detail').isDisabled())
 await widths('choices')
 await choice('name').getByRole('button').click()
 assert.equal(await selected(),'纸桥实验')
 assert(await $('sourceApply').isDisabled())
 await $('readerBack').click()
 assert(await choice('name').getByRole('button').evaluate(e=>document.activeElement===e))
 assert(await $('readerBack').isHidden())
 await choice('detail').getByRole('button').last().click()
 assert.equal(await selected(),'随后搭桥，测试纸桥能承受几枚硬币。')
 assert(await $('sourceApply').isDisabled())
 await pick('date').check()
 await pick('name').check()
 await $('date').fill('已改时间')
 assert(await pick('date').isDisabled())
 assert(!await pick('date').isChecked())
 await $('confirm').check()
 await $('readerApply').click()
 assert.equal(await $('date').inputValue(),'已改时间')
 assert.equal(await $('place').inputValue(),'手写地点')
 assert.equal(await $('detail').inputValue(),'手写流程')
 assert.equal(await $('name').inputValue(),'纸桥实验')
 assert.equal(await $('account').inputValue(),'')
 assert(!await $('confirm').isChecked())
 await $('sourceUndo').click()
 assert.equal(await $('name').inputValue(),'')
 assert(!await pick('name').isDisabled())
 assert(!/已补入/.test(await $('readerStatus').innerText()))
 await $('detail').fill('')
 await pick('detail').check()
 await pick('account').check()
 await $('readerApply').click()
 assert.equal(await $('account').inputValue(),'校工艺社')
 assert.equal(await $('detail').inputValue(),'每组领取两张纸。\n随后搭桥，测试纸桥能承受几枚硬币。')
 const readMarks=()=>p.evaluate(()=>sourceReader.keepLines())
 assert.deepEqual((await readMarks()).lines,[1])
 assert.equal((await readMarks()).digest.length,64)
 await $('sourceUndo').click()
 assert.equal(await readMarks(),undefined)
 assert.equal(await $('detail').inputValue(),'')
 assert.equal(await $('account').inputValue(),'')
 await pick('name').check()
 await $('name').evaluate(e=>e.value='  ')
 await $('readerApply').click()
 assert.equal(await $('name').inputValue(),'  ')
 await $('readerTaskTitle').click()
 await $('readerReply').fill('{}')
 assert(await $('readerResult').isHidden())
 assert(await $('readerBack').isHidden())
 await check(answer)
 await $('mode').selectOption('回顾')
 assert(await $('readerTask').isHidden())
 assert(await $('readerResult').isHidden())
 assert.equal(await $('readerPrompt').inputValue(),'')
 assert.equal(await $('readerReply').inputValue(),'')
 const recap=await prepare()
 assert.notEqual(batch,recap)
 await check({...answer,batch:recap})
 assert(await choice('signup').isHidden())
 await $('source').fill('更换为另一场活动。')
 assert(await $('readerResult').isHidden())
 assert(await $('readerTask').isHidden())
 assert.equal(await $('place').inputValue(),'手写地点')
 await prepare()
 await $('sample').click()
 assert(await $('readerTask').isHidden())
 await prepare()
 await $('doc').setInputFiles({name:'test.txt',mimeType:'text/plain',buffer:Buffer.from(text)})
 await $('readerTask').waitFor({state:'hidden'})
 assert.match(await $('source').inputValue(),/纸桥实验/)
 // A late response must not restore a discarded task, even after reverting a change.
 let release
 const delayed=new Promise(resolve=>{release=resolve})
 await p.route(base+'/source/prepare',r=>release(r),{times:1})
 await $('readerPrepare').click()
 const route=await delayed
 await $('mode').selectOption('通知')
 await $('mode').selectOption('预告')
 const received=p.waitForResponse(base+'/source/prepare')
 await route.fulfill({response:await route.fetch()})
 await (await received).finished()
 assert(await $('readerTask').isHidden())
 const replaced=await prepare()
 const late=new Promise(resolve=>{release=resolve})
 await p.route(base+'/source/check',r=>release(r),{times:1})
 await $('readerReply').fill(JSON.stringify({...answer,batch:replaced}))
 await $('readerCheck').click()
 const slow=await late
 await $('readerReply').fill('{}')
 const finished=p.waitForResponse(base+'/source/check')
 await slow.fulfill({response:await slow.fetch()})
 await (await finished).finished()
 assert(await $('readerResult').isHidden())
 await $('readerClear').click()
 assert.equal(await $('readerPrompt').inputValue(),'')
 // A redacted entry is a manual checkpoint only. Jump to its public phrase.
 const signup='报名请在3月24日中午12点前'
 await $('source').fill('活动名称：小菜园\n'+signup+'打开 https://garden.example.invalid/sample ，在最后一栏勾选能参加的时段。')
 const cutBatch=await prepare()
 assert.doesNotMatch(await $('readerPrompt').inputValue(),/garden\.example/)
 await check({batch:cutBatch,name:[1,'小菜园'],detail:[2,3]})
 assert.match(await $('readerWarnings').textContent(),/链接已隐去/)
 assert.doesNotMatch(await $('readerWarnings').textContent(),/garden\.example/)
 await $('readerWarnings').getByRole('button',{name:/核对第 2 行/}).click()
 assert.equal(await selected(),signup)
 await $('readerBack').click()
 await $('readerTaskTitle').click()
 await $('readerClear').click()
 // Exercise the cross-line UTF-16 contract and fail closed on inconsistent spans.
 const long='学生们先讨论怎样折出桥面。\n'.repeat(28)+'🎐第一段末尾。\n第二段开始，接着做实验。'
 await $('source').fill(long)
 const id=await prepare()
 const quote='末尾。\n第二段开始'
 await p.route(base+'/source/check',r=>r.fulfill({json:{
   warnings:['<img src="invalid" />'],
   suggestions:[
     {field:'detail',value:quote,refs:[{line:29,end:30,left:5,right:5}]},
     {field:'place',value:'未在原文出现',refs:[{line:1,end:1,left:0,right:3}]},
     {field:'date',value:'无效位置',refs:[{line:1,end:1,left:0,right:99999}]},
     {field:'confirm',value:'第一段',refs:[{line:29,end:29,left:2,right:5}]}
   ]
 }}),{times:1})
 await check({batch:id})
 assert.equal(await $('readerChoices').getByRole('checkbox').count(),1)
 assert.equal(await $('readerWarnings').locator('img').count(),0)
 await choice('detail').getByRole('button').click()
 assert.equal(await selected(),quote)
 await p.waitForFunction(()=>document.getElementById('source').scrollTop>0)
 await pick('detail').check()
 await $('readerApply').click()
 assert.equal(await $('detail').inputValue(),quote)
 // The same full document can yield independent tasks. Each link uses full-document offsets.
 const series='书院周\n活动一：摄影分享\n分享人像构图和大家拍照时遇到的困难。\n地点：社团教室\n时间：5月2日\n活动二：校园书集\n地点：东门草坪\n时间：5月6日'
 const partButton=line=>$('sourcePairs').locator('[data-part="'+line+'"]')
 const extract=async button=>{
   const [response]=await Promise.all([p.waitForResponse(base+'/extract'),button.click()])
   assert(response.ok())
   await p.waitForFunction(()=>!document.querySelector('main').inert)
 }
 const discarded=async()=>{
   for(const id of ['readerTask','readerResult','readerBack','readerWarnings','sourceUndo'])assert(await $(id).isHidden(),id)
   for(const id of ['readerPrompt','readerReply'])assert.equal(await $(id).inputValue(),'')
   assert.equal(await $('readerChoices').getByRole('checkbox',{includeHidden:true}).count(),0)
   assert(await $('readerApply').isDisabled())
   assert.equal(await $('readerApply').textContent(),'补入选中项')
 }
 const placeAnswer=async(part,place,other)=>{
   const batch=await prepare()
   assert.deepEqual(posts.at(-1),['/source/prepare',{text:series,mode:'预告',part}])
   const prompt=await $('readerPrompt').inputValue()
   assert(!prompt.includes(other))
   const rows=prompt.split('\n').filter(s=>s.startsWith('[')).map(s=>JSON.parse(s))
   const [number]=rows.find(([,s])=>s.includes(place))
   return {batch,place:[number,place]}
 }
 await $('source').fill(series)
 await extract($('extract'))
 assert.equal(await $('sourcePairs').locator('[data-part]').count(),2)
 await $('readerPrepare').click()
 await p.waitForFunction(()=>document.getElementById('readerStatus').dataset.error==='true')
 assert.deepEqual(posts.at(-1),['/source/prepare',{text:series,mode:'预告'}])
 await extract(partButton(2))
 await $('place').fill('')
 const first=await placeAnswer(2,'社团教室','东门草坪')
 await check(first)
 assert.equal(posts.at(-1)[1].part,2)
 await choice('place').getByRole('button').click()
 assert.equal(await selected(),'社团教室')
 assert(await $('sourceApply').isDisabled())
 await pick('place').check()
 await $('confirm').check()
 await $('readerApply').click()
 assert.equal(await $('place').inputValue(),'社团教室')
 assert(!await $('confirm').isChecked())
 assert.equal(await $('readerApply').textContent(),'已补入 1 栏')
 p.once('dialog',dialog=>dialog.accept())
 await extract(partButton(6))
 await discarded()
 assert.equal(await selected(),'')
 assert.equal(await $('place').inputValue(),'东门草坪')
 const second=await placeAnswer(6,'东门草坪','社团教室')
 assert.notEqual(second.batch,first.batch)
 await check(first)
 assert.equal(posts.at(-1)[1].part,6)
 assert.match(await $('readerStatus').innerText(),/batch/)
 assert(await $('readerResult').isHidden())
 // A real quotation from an unselected sibling must not pass the client-side check.
 await p.route(base+'/source/check',r=>r.fulfill({json:{warnings:[],suggestions:[
   {field:'place',value:'社团教室',refs:[{line:4,end:4,left:3,right:7}]}
 ]}}),{times:1})
 await check(second)
 assert(await $('readerResult').isHidden())
 assert.match(await $('readerWarnings').innerText(),/略过/)
 await check(second)
 const link=choice('place').getByRole('button')
 assert.match(await link.innerText(),/第 7 行/)
 await link.click()
 assert.equal(await selected(),'东门草坪')
 assert.equal(await $('source').inputValue(),series)
 await extract($('extract'))
 await discarded()
 await extract(partButton(6))
 await prepare()
 await $('source').fill(text)
 await discarded()
 await prepare()
 assert.deepEqual(posts.at(-1),['/source/prepare',{text,mode:'预告'}])
 await extract($('extract'))
 await discarded()
 assert(await p.evaluate(()=>![localStorage,sessionStorage].some(s=>JSON.stringify(s).includes('纸桥实验'))))
 // A named club can be related without a claim that it was the host.
 await p.reload()
 await $('sourceReader').locator('summary').first().click()
 await $('source').fill('南岸木工社的“木桥周末”在礼堂举行。\n集合点是礼堂西门。\n大家一起搭木桥。')
 const association=await prepare()
 await check({batch:association,name:[1,'木桥周末'],account:[1,'南岸木工社'],place:[2,'礼堂西门'],detail:[3]})
 assert.equal(await choice('account').count(),0)
 assert(await choice('relatedClub').isVisible())
 assert(await $('clubField').isHidden())
 await choice('relatedClub').getByRole('button').click()
 assert.equal(await selected(),'南岸木工社')
 await pick('relatedClub').check()
 await pick('place').check()
 await $('readerApply').click()
 assert(await $('clubField').isVisible())
 assert.equal(await $('relatedClub').inputValue(),'南岸木工社')
 assert.equal(await $('account').inputValue(),'')
 assert.equal(await $('place').inputValue(),'集合点是礼堂西门')
 await $('sourceUndo').click()
 assert(await $('clubField').isHidden())
 assert.equal(await $('relatedClub').inputValue(),'')
 assert.deepEqual(errors,[])
 console.log('离线核对通过。8 档宽度、复制与手动回退、原文定位、只补空栏、撤销、过期答复、分场核对和导入切换均已检查。')
}finally{
 await browser?.close()
 server.kill()
}
