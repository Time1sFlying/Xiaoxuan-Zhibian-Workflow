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
        assert '相机' in data['messages'][1]['content']
        calls.append(1)
        message=dict(content=json.dumps(dict(question='我得自己带相机去吗？')))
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
 assert.deepEqual(errors,[])
 console.log('OK · 离线试写与导出、320/390/1280 宽度、兼容接口、原稿重排')
}finally{
 await browser?.close()
 child.kill()
 await rm(folder,{recursive:true,force:true})
}
