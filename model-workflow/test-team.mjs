// Actual browser client + temporary loopback service. No real project, pack or supplier is touched.
import assert from 'node:assert/strict'
import {spawn} from 'node:child_process'
import {once} from 'node:events'
import {copyFile, cp, mkdtemp, mkdir, readFile, readdir, rm, writeFile} from 'node:fs/promises'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {fileURLToPath} from 'node:url'
import checker from './check-word.cjs'

const root = fileURLToPath(new URL('.',import.meta.url))
const base = await mkdtemp(join(tmpdir(),'sqtp-team-'))
const packs = join(base,'packs'), store=join(base,'out'), photo=join(packs,'darkroom')
let child, browser
try {
  await mkdir(store)
  await cp(join(root,'examples/team/styles/darkroom'),photo,{recursive:true})
  const job=JSON.parse(await readFile(join(root,'examples/team/cases/01-darkroom.json'),'utf8')).input
  delete job.stylePack
  child=spawn(process.argv[2]||'python3',['-u','-c',`
import sys
from model import center, team_styles
center.configure_writers(True)
center.OUT=center.Path(sys.argv[1])/'out'
team_styles.ROOT=center.Path(sys.argv[1])/'packs'
class Local(center.Handler):
    def log_message(self,*args): pass
with center.ThreadingHTTPServer(('127.0.0.1',0),Local) as server:
    print(server.server_port)
    server.serve_forever()
`,base],{cwd:root,stdio:['ignore','pipe','inherit']})
  const exited=once(child,'exit').then(([code])=>{throw Error('本机服务提前退出 '+code)})
  const [port]=await Promise.race([once(child.stdout,'data'),exited])
  const url='http://127.0.0.1:'+String(port).trim()
  browser=await checker.browserEngine().launch({channel:'msedge',headless:true})
  const page=await browser.newPage()
  const other=[]
  await page.route('**/*',route=>{
    if(new URL(route.request().url()).origin===url)return route.continue()
    other.push(route.request().url()); return route.abort()
  })
  await page.goto(url+'/center.html')
  const first=await page.evaluate(async job=>{
    const {createClient,packRef}=await import('/team/client.mjs')
    const api=createClient()
    window.ticket=async()=>packRef((await api.catalog()).packs.find(x=>x.id==='darkroom'))
    window.api=api
    window.job={...job,stylePack:await ticket()}
    const result=await api.preview(window.job)
    return [(await api.status()).team,(await api.catalog()).schema,result.state,result.stylePack.id,
      (await api.preview({...window.job,source:'answers'})).state]
  },job)
  assert.deepEqual(first,['sqtp.team.v1','sqtp.team.v1','ready','darkroom','needs_answer'])
  assert.equal((await page.request.post(url+'/editor/preview',{data:job,headers:{Origin:'http://127.0.0.1:1'}})).status(),403)
  assert.deepEqual(await readdir(store),[])

  // A pack that changes the palette only must keep the old art during reflow.
  await cp(photo,join(packs,'palette'),{recursive:true})
  const file=join(photo,'pack.json')
  const manifest=JSON.parse(await readFile(file,'utf8'))
  manifest.reader.size=16
  manifest.assets={hero:'hero.png',header:'header.png'}
  manifest.generatedPhoto=false
  await writeFile(file,JSON.stringify(manifest))
  for(const [key,name] of [['hero','print_foley'],['header','print_shadow']])
    await copyFile(join(root,'themes',name+'.png'),join(photo,key+'.png'))
  const before=await page.evaluate(async()=>{
    try { await api.exportDraft(job); return null } catch (e) {
      job.stylePack=await ticket()
      const {images}= (await api.catalog()).packs[0]
      return [e.status,e.message,images.hero,(await fetch(images.header)).headers.get('Content-Type')]
    }
  })
  assert.equal(before[0],422); assert.match(before[1],/更新/); assert.equal(before[3],'image/png')
  assert.deepEqual(await readdir(store),[])
  await copyFile(join(root,'themes/print_shadow.png'),join(photo,'hero.png'))
  assert.equal((await page.request.get(url+before[2])).status(),404)
  const result=await page.evaluate(async()=>{
    let stale
    try { await api.preview(job) } catch(e){stale=e.status}
    job.stylePack=await ticket()
    const peek=await api.preview(job)
    const out=await api.exportDraft(job)
    const doc=await fetch(api.fileURL(out,'styled'))
    if(!doc.headers.get('Content-Type')?.includes('wordprocessingml.document'))throw Error('排版稿类型错误')
    const format=await (await fetch(api.fileURL(out,'format'))).json()
    const proof=await fetch(api.fileURL(out,'proof'))
    const poster=await fetch(api.fileURL(out,'poster'))
    const {packs}=await api.catalog()
    const {packRef}=await import('/team/client.mjs')
    const preset=packs.find(p=>p.id==='palette')
    const change=await api.reflow({id:out.id,stylePack:packRef(preset),articleOnly:true})
    async function hero(item){
      const bytes=await (await fetch(api.fileURL(item,'hero'))).arrayBuffer()
      return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))).join('.')
    }
    if(preset.reflowHero!=='keep'||await hero(change)!==await hero(out))throw Error('只换版式应保留主图')
    const fresh=await api.exportDraft({...job,stylePack:packRef(preset)})
    const themed=await api.reflow({id:fresh.id,stylePack:job.stylePack,articleOnly:true})
    if(packs.find(p=>p.id==='darkroom').reflowHero!=='replace'||
       await hero(themed)===await hero(fresh)||await hero(themed)!==await hero(out))throw Error('包内主图替换失败')
    return {stale,state:out.state,copy:peek.copy.body===out.copy.body&&out.copy.body===change.copy.body,
      tag:out.stylePack.revision===job.stylePack.revision&&change.stylePack.id==='palette'&&themed.stylePack.id==='darkroom',
      different:out.id!==change.id,doc:[...(new Uint8Array(await doc.arrayBuffer(),0,2))],format:format.size,
      xiumi:out.xiumi?.style,proof:proof.status,poster:poster.headers.get('Content-Type')}
  })
  assert.deepEqual(result,{stale:422,state:'exported',copy:true,tag:true,different:true,doc:[80,75],
      format:16,xiumi:'film',proof:200,poster:'image/png'})
  assert.equal((await readdir(store)).length,4)
  assert.deepEqual(other,[])
  console.log('已验证同源取目录、试写、过期设置及换图、导出、下载、重排与正文一致。')
} finally {
  try { await browser?.close() } finally {
    if(child&&child.exitCode===null&&child.pid){
      const end=once(child,'exit')
      child.kill()
      await end
    }
    await rm(base,{recursive:true,force:true})
  }
}
