// Local-only integration check. The writing server is a stub on an ephemeral port.
import assert from 'node:assert/strict'
import {spawn} from 'node:child_process'
import {once} from 'node:events'
import {readFile, mkdtemp, rm} from 'node:fs/promises'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import checker from './check-word.cjs'

const fixture=JSON.parse(await readFile(new URL('./examples/editor/摄影社试写.json',import.meta.url),'utf8'))
const folder=await mkdtemp(join(tmpdir(),'sqtp-editor-'))
const child=spawn(process.argv[2]||'python3',['-u','-c',`
from model import center, text_api
import json, sys, threading
center.OUT=center.Path(sys.argv[1])
center.bailian.KEY=''
center.local_writer.available=lambda:False
calls=[]
class Writer(center.BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def do_POST(self):
        assert self.path=='/v1/chat/completions'
        assert self.headers.get('Authorization')=='Bearer loopback-only'
        data=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        assert set(data)=={'model','messages'} and data['model']=='test-model'
        prompt=data['messages'][1]['content']
        calls.append(1)
        if "已核对的固定段" in prompt and "笔记征集" in prompt:
            assert '图文馆东厅' not in prompt and '小组邮箱' not in prompt
            reply=dict(title="笔记征集｜翻回最有用的那页",poster="纸页边的箭头",
                       summary="翻开笔记，看看你怎样把那道题想明白。",
                       body=["你的笔记上，有没有反复改过的地方？","交完就能拿奖品。","@1"])
        elif "局部返修" in prompt and "笔记征集" in prompt:
            assert '交完就能拿奖品' not in prompt
            reply=dict(changes=dict(p2="翻回那页笔记，沿着箭头再读下去。",title="乱改的标题"))
        elif "人像摄影交流" in prompt:
            if '"details"' in prompt:
                note="人像摄影的构图里，给目光前面多留些空白。" if "违规试写" not in prompt else "人像摄影的构图课有机会获得奖品。"
                reply=dict(title="人像摄影和构图",summary="留意画面中的光影。",theme="desk",
                    poster="人像里的光影",body=["看看照片里的人物。","## 光落在哪里","先看照片里的光影，再看看背景。",
                    "## 和大家交流","拍摄时遇到的难点，留到答疑时间一起聊。"],
                    details=[dict(after="先看照片里的光影",evidence="人像摄影的构图技巧",text=note)])
            elif '"order"' in prompt:
                reply=dict(order=["时地","正文1","正文2","正文3","报名"])
            else:
                reply=dict(layout="spread")
        else:
            assert '相机' in prompt
            reply=dict(question='我得自己带相机去吗？')
        message=dict(content=json.dumps(reply))
        payload=json.dumps(dict(choices=[dict(message=message,finish_reason='stop')])).encode()
        self.send_response(200)
        self.send_header('Content-Type','application/json')
        self.end_headers()
        self.wfile.write(payload)
class Local(center.Handler):
    def log_message(self,*args): pass
    def do_GET(self):
        if self.path=='/test-count': return self.send(len(calls))
        super().do_GET()
stub=center.ThreadingHTTPServer(('127.0.0.1',0),Writer)
threading.Thread(target=stub.serve_forever,daemon=True).start()
center.TEXT_API=text_api.ChatWriter.from_env({
    'XIAOXUAN_TEXT_BASE_URL':f'http://127.0.0.1:{stub.server_port}/v1',
    'XIAOXUAN_TEXT_MODEL':'test-model','XIAOXUAN_TEXT_API_KEY':'loopback-only'})
http=center.ThreadingHTTPServer(('127.0.0.1',0),Local)
print(http.server_port)
http.serve_forever()
`,folder],{stdio:['ignore','pipe','inherit']})
let browser
try{
 const [port]=await once(child.stdout,'data')
 const base='http://127.0.0.1:'+port.toString().trim()
 browser=await checker.browserEngine().launch({channel:'msedge',headless:true})
 const page=await browser.newPage({viewport:{width:1280,height:860}})
 const errors=[]
 page.on('pageerror',err=>errors.push(err.message))
 page.setDefaultTimeout(12000)
 const get=async path=>(await page.request.get(base+path)).json()
 const post=(path,data,origin=base)=>page.request.post(base+path,{data,headers:{Origin:origin}})
 const status=await get('/status')
 assert.equal(status.editor,'sqtp.editor.v1')
 assert.equal(status.textProvider,'compatible')
 assert.equal(status.ai,true)
 assert.equal(status.paint,false)
 assert.ok(!JSON.stringify(status).includes('loopback-only'))
 assert.equal((await post('/editor/preview',fixture,'http://example.invalid')).status(),403)
 assert.equal((await post('/editor/preview',{facts:{...fixture.facts,confirmed:false}})).status(),422)
 assert.equal((await post('/editor/export',fixture)).status(),422)
 assert.equal((await post('/extract',{text:'活动名称：胶片试印'})).status(),200)
 await page.goto(base)
 await page.waitForSelector('#tryCopy')
 assert.equal(await page.isChecked('#ai'),false)
 for(const f of ['name','account','date','place','signup','detail'])await page.fill('#'+f,fixture.facts[f])
 await page.fill('#style',fixture.style)
 await page.check('#confirm')
 await page.click('#tryCopy')
 await page.waitForSelector('#deskHeadline:not(:empty)')
 assert.match(await page.innerText('#deskBody'),/相机由社团提供/)
 const idle=()=>page.waitForSelector('#copyDesk[open]:not([aria-busy])')
 await idle()
 await page.selectOption('#deskStrategy','scene')
 await idle()
 await page.check('#deskQuestion')
 await idle()
 await page.click('#deskBegin')
 await page.waitForSelector('#deskTask')
 assert.match(await page.inputValue('#deskPrompt'),/相机/)
 await page.fill('#deskReply','{"question":"回答一","question":"回答二"}')
 await page.click('#deskNext')
 await page.waitForSelector('#deskError')
 assert.ok(await page.isVisible('#deskNext'))
 await page.fill('#deskReply','{"question":"我得自己带相机去吗？"}')
 await page.click('#deskNext')
 await page.waitForSelector('#deskExport')
 assert.match(await page.innerText('#deskBody'),/我得自己带相机去吗？\s+相机由社团提供/)
 for(const width of [1280,390,320]){
   await page.setViewportSize({width,height:844})
   assert.ok(await page.locator('#copyDesk').evaluate(el=>[el,...el.querySelectorAll('.deskPages,article,.deskActions')].every(i=>i.scrollWidth<=i.clientWidth+1)))
   if(process.env.EDITOR_SHOTS)await page.screenshot({path:join(process.env.EDITOR_SHOTS,'desk-'+width+'.png')})
 }
 assert.equal((await get('/projects')).length,0)
 await page.click('#deskExport')
 await page.waitForSelector('#preview:not([hidden])',{timeout:45000})
 const projects=await get('/projects')
 assert.equal(projects.length,1)
 assert.equal(await get('/test-count'),0)
 const first=projects[0]
 for(const key of ['word','lite','phone','poster']){
   const res=await page.request.get(base+'/out/'+first.id+'/'+key)
   assert.equal(res.status(),200,key)
   if(key==='word'||key==='lite')assert.equal((await res.body()).subarray(0,2).toString(),'PK')
 }
 const live=await post('/generate',{...fixture,layout:'mobile',ai:true,guided:true,localWriter:false})
 assert.equal(live.status(),200)
 const second=await live.json()
 assert.equal(await get('/test-count'),1)
 assert.equal(second.guidance.reader_question.adopted,true)
 assert.ok(second.copy.body.includes('我得自己带相机去吗？'))
 const reflow=await post('/reflow',{id:second.id,reader:'club',layout:'letter',theme:'keep',articleOnly:true})
 assert.equal(reflow.status(),200)
 assert.equal((await reflow.json()).copy.body,second.copy.body)
 assert.equal(await get('/test-count'),1)
 // The same provider endpoint handles both the writing and the layout.
 // Keep the accepted base copy when an optional detail invents a benefit.
 const portrait={layout:'mobile',reader:'club',lineStrategy:'developed',ai:true,guided:true,localWriter:false,
   facts:{mode:'预告',account:'摄影社',name:'人像摄影交流',date:'2032年3月19日',place:'文艺楼',
     confirmed:true,signup:'由社员填表。',
     detail:'活动将讲解人像摄影的构图技巧和光影运用。大家可以仔细观察照片里的人物和背景。现场还有关于拍摄难点的交流，结束前留出答疑时间。'}}
 const extra='人像摄影的构图里，给目光前面多留些空白。'
 const make=async style=>{
   const result=await post('/generate',{...portrait,style})
   assert.equal(result.status(),200)
   return result.json()
 }
 const good=await make('直接说构图')
 assert.equal(good.guidance.sections.development.added,1)
 assert.equal(good.copy.body.split(extra).length,2)
 const afterGood=await get('/test-count')
 const bad=await make('违规试写')
 assert.equal(bad.guidance.sections.development.added,0)
 assert.equal(bad.copy.body,good.copy.body.replace('\n\n'+extra,''))
 assert.equal(bad.copy.body.includes('获得奖品'),false)
 assert.equal((await get('/test-count'))-afterGood,afterGood-1)
 const restyle=await post('/reflow',{id:good.id,reader:'club',layout:'letter',theme:'keep',articleOnly:true})
 assert.equal(restyle.status(),200)
 const restyled=await restyle.json()
 assert.equal(restyled.copy.body,good.copy.body)
 assert.deepEqual(restyled.guidance.sections.development.positions,good.guidance.sections.development.positions)
 assert.equal(good.guidance.sections.development.positions.length,1)
 assert.equal((await get('/test-count'))-afterGood,afterGood-1)
 const requests=await get('/test-count')
 // Assert the selected article and its actual artwork. Network idle is
 // unreliable when the same sandboxed iframe is selected at another width.
 const loaded=async id=>{
   const root='/out/'+id+'/'
   await page.frameLocator('#article').locator('body').waitFor({state:'attached'})
   const frame=await (await page.locator('#article').elementHandle()).contentFrame()
   await frame.waitForURL(base+root+'article',{waitUntil:'load'})
   await page.waitForFunction(root=>{
     const image=document.getElementById('art')
     return image.hidden||(image.getAttribute('src')?.startsWith(root)&&image.complete&&image.naturalWidth>0)
   },root)
 }
 // Simulate a delayed history fetch after a reader has switched away from
 // the first cached version and begun comparing the short copy.
 await page.evaluate(cache=>{localStorage.studioHistory=JSON.stringify(cache)},[first,good])
 let release
 const hold=new Promise(resolve=>{release=resolve})
 await page.route(base+'/projects',async route=>{await hold;await route.continue()},{times:1})
 try{
   await Promise.all([page.waitForRequest(base+'/projects'),page.goto(base+'/center.html#preview')])
   await loaded(first.id)
   await page.selectOption('#history',good.id)
   await loaded(good.id)
   await page.click('#lengthSummary')
   await page.click('#lengthShort')
   assert.equal(await page.locator('#history option').count(),2)
 }finally{release()}
 await page.locator('#history option[value="'+bad.id+'"]').waitFor({state:'attached'})
 assert.equal(await page.inputValue('#history'),good.id)
 assert.equal(await page.getAttribute('#lengthShort','aria-pressed'),'true')
 assert.ok(await page.isVisible('#lengthEdit'))
 assert.ok(!(await page.innerText('#lengthText')).includes(extra))
 assert.ok((await page.getAttribute('#comparePhone','href')).includes(restyled.id))
 await loaded(good.id)
 const pick=async id=>{
   if(await page.inputValue('#history')!==id)await page.selectOption('#history',id)
   else if(await page.locator('#lengthPanel').evaluate(el=>el.open))await page.click('#lengthSummary')
   await loaded(id)
 }
 await pick(bad.id)
 assert.ok(await page.isHidden('#lengthPanel'))
 for(const [id,width] of [[restyled.id,320],[good.id,1280],[good.id,390]]){
   await page.setViewportSize({width,height:855})
   await pick(id)
   await page.click('#lengthSummary')
   await page.waitForSelector('#lengthText .newParagraph')
   assert.equal(await page.innerText('#lengthText .newParagraph'),extra)
   assert.ok(await page.locator('#lengthPanel').evaluate(el=>el.scrollWidth<=el.clientWidth+1))
   assert.ok(await page.locator('#lengthText').evaluate(el=>el.scrollWidth<=el.clientWidth+1))
   if(process.env.EDITOR_SHOTS){
     await page.locator('#lengthPanel').screenshot({path:join(process.env.EDITOR_SHOTS,'development-'+width+'.png')})
   }
   await page.click('#lengthShort')
   assert.equal(await page.getAttribute('#lengthShort','aria-pressed'),'true')
   assert.ok(!(await page.innerText('#lengthText')).includes(extra))
   assert.ok((await page.innerText('#lengthText')).includes('由社员填表'))
   await page.click('#lengthFull')
   assert.equal(await page.getAttribute('#lengthFull','aria-pressed'),'true')
   assert.ok((await page.innerText('#lengthText')).includes(extra))
 }
 await page.click('#lengthShort')
 await page.click('#lengthEdit')
 await page.waitForSelector('#repack')
 assert.equal(await page.inputValue('#body'),bad.copy.body)
 assert.equal(await page.inputValue('#title'),good.copy.title)
 assert.equal(await page.inputValue('#poster'),good.copy.poster)
 // The real review page sends the chosen text through the manual revision
 // route only after the reviewer confirms. No network writer is needed.
 page.once('dialog',dialog=>dialog.accept())
 const [packed]=await Promise.all([page.waitForResponse(res=>res.url()===base+'/generate',{timeout:45000}),page.click('#repack')])
 assert.equal(packed.status(),200)
 await page.waitForURL(base+'/center.html#preview',{timeout:45000})
 await page.waitForSelector('select#history',{timeout:12000})
 const revised=(await get('/projects')).find(row=>row.provider==='人工改稿')
 assert.equal(revised.provider,'人工改稿')
 assert.equal(revised.copy.body,bad.copy.body)
 assert.equal((await get('/projects')).find(row=>row.id===good.id).copy.body,good.copy.body)
 assert.equal(await get('/test-count'),requests)
 await loaded(revised.id)
 const campus={...portrait,lineStrategy:'campus',facts:{...portrait.facts,name:'社团笔记征集',account:'读书社',
    place:'图文馆东厅',signup:'把作品交到小组邮箱。',detail:'先翻一翻这学期的笔记。每份笔记至少2张，最多5张。每幅作品必须署名。现场分享完全自愿。'}}
 const attempt=await post('/generate',campus)
 assert.equal(attempt.status(),200)
 const edited=await attempt.json()
 assert.equal(await get('/test-count'),requests+2)
 assert.equal(edited.guidance.club.verified,true)
 assert.deepEqual(edited.guidance.club.accepted,['p2'])
 assert.ok(edited.copy.body.includes('沿着箭头'))
 assert.ok(edited.copy.body.includes('每份笔记至少2张，最多5张'))
 assert.ok(!edited.copy.title.includes('乱改'))
 assert.ok(!edited.copy.body.includes('交完就能拿奖品'))
 const newLayout=await post('/reflow',{id:edited.id,reader:'club',layout:'letter',theme:'keep',articleOnly:true})
 assert.equal(newLayout.status(),200)
 assert.deepEqual((await newLayout.json()).guidance.club,edited.guidance.club)
 assert.equal(await get('/test-count'),requests+2)
 await page.goto(base)
 await page.waitForSelector('#ai:enabled')
 await page.check('#ai')
 assert.ok(await page.isVisible('#remoteExtract'))
 assert.equal(await page.isChecked('#remoteExtract'),false)
 await page.check('#remoteExtract')
 await page.fill('#source','活动名称：创意节\n工作人员分工：内部名单')
 assert.equal(await page.isChecked('#remoteExtract'),false)
 await page.uncheck('#ai')
 await page.click('#useSections')
 await page.check('#ai')
 assert.ok(await page.isChecked('#guided'))
 assert.equal(await page.inputValue('#shortStrategy'),'campus')
 assert.equal(await page.isVisible('#remoteExtract'),false)
 const [extract]=await Promise.all([page.waitForResponse(r=>r.url()===base+'/extract'),page.click('#extract')])
 assert.equal(extract.request().postDataJSON().ai,false)
 assert.equal((await extract.json()).name,'创意节')
 assert.equal((await post('/extract',{text:'活动名称：午后交流',ai:true,lineStrategy:'campus'})).status(),200)
 assert.equal(await get('/test-count'),requests+2)
 await page.uncheck('#ai')
 assert.equal(await page.inputValue('#shortStrategy'),'campus')
 assert.deepEqual(errors,[])
 console.log('OK · 离线试写与导出、320/390/1280 宽度、兼容接口、选择性展开、原稿重排')
}finally{
 await browser?.close()
 child.kill()
 await rm(folder,{recursive:true,force:true})
}
