// Exercise the actual command the teams run. Close Edge and the temporary studio on all exits.
import assert from 'node:assert/strict'
import {spawn} from 'node:child_process'
import {once} from 'node:events'
import {fileURLToPath} from 'node:url'
import {join} from 'node:path'
import {mkdtemp,readFile,rm} from 'node:fs/promises'
import {tmpdir} from 'node:os'
import checker from './check-word.cjs'

const tmp=await mkdtemp(join(tmpdir(),'sqtp-ui-test-'))
const server=spawn(process.argv[2]||'python3',['-u','-m','model.team_preview'],{
  cwd:fileURLToPath(new URL('.',import.meta.url)),stdio:['ignore','pipe','inherit'],
  env:{...process.env,TMPDIR:tmp,TEMP:tmp,TMP:tmp}
})
let browser
try{
  const [banner]=await Promise.race([once(server.stdout,'data'),once(server,'exit').then(()=>{throw Error('联调服务未启动')})])
  const origin=String(banner).match(/http:\/\/127\.0\.0\.1:\d+/)[0]
  browser=await checker.browserEngine().launch({channel:'msedge',headless:true})
  const page=await browser.newPage({viewport:{width:1180,height:828}})
  const errors=[],calls=[]
  page.on('pageerror',e=>errors.push(e.message))
  page.on('request',req=>{if(req.method()==='POST')calls.push(new URL(req.url()).pathname)})
  await page.route('**/*',route=>{
    if(new URL(route.request().url()).origin===origin)return route.continue()
    errors.push('外部请求');return route.abort()
  })
  const check=async name=>{
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
    if(process.argv[3])await page.screenshot({path:join(process.argv[3],'ui-'+name+'.png'),fullPage:true})
  }
  await page.goto(origin)
  const packs=page.locator('#packs')
  await page.waitForSelector('#try:enabled',{timeout:8000})
  assert.equal(await packs.inputValue(),'darkroom')
  assert.deepEqual(calls,[])
  assert.deepEqual(await (await page.request.get(origin+'/projects')).json(),[])
  for(const name of ['updates','clubs','darkroom']){
    await packs.selectOption(name)
    await page.locator('#try').click()
    await page.waitForSelector('#export:enabled',{timeout:8000})
    assert.match(await page.locator('#state').textContent(),/^ready/)
  }
  await check('desktop')
  assert.deepEqual(await (await page.request.get(origin+'/projects')).json(),[])
  await page.locator('#export').click()
  await page.waitForSelector('#files a[href$="/styled"]',{timeout:25000})
  const [word]=await Promise.all([page.waitForEvent('download'),page.locator('#files a[href$="/styled"]').click()])
  assert.equal(word.suggestedFilename(),'排版 Word.docx')
  assert.equal((await readFile(await word.path())).subarray(0,2).toString(),'PK')
  assert.equal((await (await page.request.get(origin+'/projects')).json()).length,1)
  await page.setViewportSize({width:353,height:840});await check('mobile')
  assert.deepEqual(calls,['/editor/preview','/editor/preview','/editor/preview','/editor/export'])
  const recovery=await page.evaluate(async()=>{
    const {createClient}=await import('/team/client.mjs')
    const api=createClient()
    const {schema,items}=await api.drafts()
    const doc=await fetch(api.fileURL(items[0],'styled'))
    const {text}=await api.readPlan(new File([await doc.blob()],'带空格 的排版稿.DOCX'))
    const plain='活动名称：胶片试印体验\n活动地点：松影楼暗房'
    const md=await api.readPlan(new File([plain],'测试策划.md'))
    const proposed=await api.extract(md)
    return {schema,fields:Object.keys(items[0]).sort(),length:items.length,mode:items[0].mode,
      published:text.includes('暗房试印体验'),parsed:md.text===plain,place:proposed.place}
  })
  assert.deepEqual(recovery,{schema:'sqtp.team.v1',fields:['available','id','mode','time','title'],
    length:1,mode:'预告',published:true,parsed:true,place:'松影楼暗房'})
  assert.deepEqual(calls.slice(-3),['/read/docx','/read/md','/extract'])
  assert.equal((await (await page.request.get(origin+'/team/drafts')).json()).items.length,1)
  assert.equal((await page.request.get(origin+'/model/center.py')).status(),404)
  assert.equal((await page.request.post(origin+'/generate',{data:{ai:true},headers:{Origin:origin}})).status(),404)
  assert.deepEqual(errors,[])
  console.log('临时联调页的 3 个稿型、稿库隔离、手机布局、下载恢复与文件回读通过。')
}finally{
  try{await browser?.close()}finally{
    if(server.pid&&server.exitCode===null){
      const ended=once(server,'exit');server.kill('SIGINT');await ended
    }
    await rm(tmp,{force:true,recursive:true})
  }
}
