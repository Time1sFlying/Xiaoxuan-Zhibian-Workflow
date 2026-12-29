/* Offline end-to-end test. Pass an unlabelled HTML sheet and its paired organiser report. */
import assert from 'node:assert/strict'
import {readFile, mkdir} from 'node:fs/promises'
import {resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import checker from './check-word.cjs'

const [unmasked,report,shots]=process.argv.slice(2)
if (!unmasked || !report) throw new Error("请提供试读页和同组编辑报告。")
if (shots) await mkdir(shots,{recursive:true})
const b=await checker.browserEngine().launch({channel:'msedge'})
const c=await b.newContext({acceptDownloads:true,viewport:{width:1200,height:1024}})
const p=await c.newPage()
const faults=[]
p.on('pageerror',e=>faults.push(e.message))
p.on('request',r=>{if (/^https?:/.test(r.url()))faults.push(r.url())})
p.setDefaultTimeout(6000)
p.on('dialog',d=>d.accept())
const select=(s,v)=>p.selectOption(s,String(v))
const goto=async file=>{
 await p.goto(pathToFileURL(resolve(file)).href)
 await p.waitForSelector('#case option',{state:'attached'})
}
const packet=()=>p.locator('#packet').evaluate(el=>JSON.parse(el.textContent))
const read=async selector=>(await p.locator(selector).textContent()).trim()
const mark=async name=>{
 if(shots)await p.screenshot({path:resolve(shots,name+'.png')})
}
const measured=async name=>{
 for(const width of [320,360,390,415,430,699,820,1000,1380]){
   await p.setViewportSize({width,height:1080})
   for(const part of ['body','full']){
     await p.click('#'+part)
     const bounds=await p.evaluate(()=>({
       extra:document.documentElement.scrollWidth-innerWidth,
       cut:[...document.querySelectorAll('h1,h2,h3,button,.words p,.track,.line,dd')].filter(n=>n.clientWidth>0&&n.scrollWidth>n.clientWidth+2).map(n=>n.textContent.slice(0,32)),
       count:document.querySelectorAll('#papers article').length
     }))
     assert.ok(bounds.extra<=1&&bounds.cut.length===0&&bounds.count>0,JSON.stringify({width,name,...bounds}))
     await p.evaluate(()=>scrollTo(0,0))
     if([320,390,1380].includes(width)&&part==='full')await mark(name+'-'+width)
   }
 }
}
const file=(payload)=>({name:"fixture.json",mimeType:"application/json",buffer:Buffer.from(JSON.stringify(payload))})
async function load(batch,expect){
 await p.locator('#files').setInputFiles(batch.map(file))
 await p.waitForFunction(txt=>document.querySelector('#notice').textContent.includes(txt),expect)
}
try{
 await goto(unmasked)
 const {sheet,report:privateKey}=await packet()
 assert.ok(!privateKey)
 assert.equal(await p.locator('#scores').isVisible(),false)
 const i=sheet.cases.findIndex(q=>q.full.filter(o=>o.copy).length>1)
 assert.ok(i>=0)
 await select('#case',i)
 await measured("sheet")
 assert.equal(await p.locator('#papers .review').count(),0)
 assert.ok(await p.locator('#save').isDisabled())
 await p.locator('.pick').first().click()
 await p.locator('.pick').nth(1).click()
 await p.locator('#tags input').first().check()
 assert.equal(await p.locator('.pick[aria-pressed=true]').count(),2)
 await p.click('#body')
 await p.click('#none')
 await p.click('#nextFree')
 assert.notEqual(await p.locator('#case').inputValue(),String(i))
 const dl=p.waitForEvent('download')
 await p.click('#save')
 const feedback=JSON.parse(await readFile(await (await dl).path(),'utf8'))
 assert.deepEqual(feedback.votes.map(v=>v.choices.length),[2,0])
 assert.equal(feedback.set,sheet.set)
 assert.ok(feedback.votes[0].tags.includes(sheet.tags[0]))
 assert.deepEqual(Object.keys(feedback).sort(),['ballot','schema','set','votes'])
 await goto(unmasked)
 await load([feedback],"已找回 2 题")
 assert.equal(await p.locator('.pick[aria-pressed=true]').count(),2)
 await p.click('#body')
 assert.equal(await p.locator('#none').getAttribute('aria-pressed'),'true')
 await p.click('#cancel')
 assert.equal(await p.locator('#none').getAttribute('aria-pressed'),'false')
 await p.click('#full')
 await p.click('#cancel')
 assert.ok(await p.locator('#save').isDisabled())
 await load([{...feedback,set:'not-here'}],"不属于这组")
 await goto(report)
 const key=await packet()
 assert.deepEqual(key.sheet,sheet)
 assert.ok(key.report)
 assert.equal(await p.locator('#feedback').isVisible(),false)
 await measured('report')
 if(key.report.graded){
    assert.equal(await p.locator('#stats .line').count(),key.report.versions.length*2)
    await p.click('#hide')
    assert.equal(await p.locator('.paper .review').count(),0)
    await p.click('#hide')
    assert.equal(await p.locator('.paper .review').count(),2)
 }
 await p.click('#students')
 assert.ok((await read('#limits')).includes('没有导入'))
 await load([feedback],"共 2 个题次")
 const good=await read('#stats')
 assert.ok(good.includes('有 1 题次选择都还要改'))
 const counts=await p.evaluate(()=>[...document.querySelectorAll('#stats section')].map(s=>
  Object.fromEntries([...s.querySelectorAll('.line')].map(x=>[x.dataset.version,Number(x.querySelector('b').textContent.split('/')[0])]))))
 for(const [idx,row] of counts.entries()){
    const vote=feedback.votes.find(v=>v.part===['body','full'][idx])
    for(const [method,num] of Object.entries(row))
       assert.equal(num,Number(vote.choices.includes(key.report.byCase[vote.case][vote.part][method].id)))
 }
 await load([feedback,feedback],"两份反馈")
 assert.equal(good,await read('#stats'))
 await load([{...feedback,votes:[{...feedback.votes[0],choices:["000000"]}]}],"无法对应")
 assert.equal(good,await read('#stats'))
 await load([{...feedback,set:"wrong"}],"不属于这组")
 assert.equal(good,await read('#stats'))
 await load([feedback,{...feedback,ballot:"ba".repeat(16)}],"共 4 个题次")
 assert.ok((await read('#stats')).includes("有 2 题次"))
 for(let i=0;i<sheet.cases.length;i++){
   await select('#case',i)
   for(const part of ['body','full']){
     await p.click('#'+part)
     for(const v of key.report.versions){
       await p.locator('.paper select').first().selectOption(v)
       const q=sheet.cases[i],id=key.report.byCase[q.id][part][v].id
       const ex=q[part].find(x=>x.id===id).copy
       const article=p.locator('.paper').first()
       if(ex){
         const strip=s=>s.replace(/[\s>#*]/g,'')
         assert.equal(strip(await article.locator('.words').textContent()),strip(ex.body))
         if(part==='full')assert.equal(await article.locator('h3').textContent(),ex.title||'未给标题')
       }
     }
   }
 }
 assert.deepEqual(faults,[])
 console.log('试读和汇总均检查九档宽度，反馈的续读、并列、重复、错组、跨题核对通过。',sheet.cases.length,'场',key.report.versions.length,'组')
}finally{await b.close()}
