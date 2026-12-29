/* A local export and the same offline Word reader used by the group. */
import {pathToFileURL} from 'node:url'
import {resolve,join} from 'node:path'
import {tmpdir} from 'node:os'
import {mkdtemp,mkdir,rm,readFile} from 'node:fs/promises'
import assert from 'node:assert/strict'
import checker from './check-word.cjs'
const uri=pathToFileURL(resolve(process.argv[2])).href,out=process.argv[3]
if(out)await mkdir(out,{recursive:true})
const temp=await mkdtemp(join(tmpdir(),'sqtp-readers-'))
let browser
try{
 browser=await checker.browserEngine().launch({channel:'msedge'})
 const ctx=await browser.newContext({acceptDownloads:true,offline:true})
 const errors=[]
 ctx.on('page',p=>p.on('pageerror',e=>errors.push(e.message)))
 ctx.on('request',r=>{if(/^https?:/i.test(r.url()))errors.push('network')})
 const p=await ctx.newPage()
 p.setDefaultTimeout(10000)
 await p.goto(uri+'?first=0')
 await p.locator('#read article').waitFor()
 const n=await p.locator('#index option').count()
 const widths=[320,360,390,430,820,880,1080,1440]
 let count=0,checked=0
 const clip=async name=>{if(out)await p.screenshot({path:join(out,name+'.png')})}
 const measure=async(width,key,kind)=>{
  const m=await p.evaluate(async()=>{
   await document.fonts.ready
   const list=[...document.querySelectorAll('img')].filter(x=>x.clientWidth)
   await Promise.all(list.map(x=>x.decode()))
   const bad=[...document.querySelectorAll('button,select,h1,h2,#source,.m-article,.m-article p,.m-article figure,#art,#frame')].filter(x=>{
     const box=x.getBoundingClientRect()
     return x.offsetWidth&&(x.scrollWidth>x.clientWidth+2||box.left< -1||box.right>innerWidth+1)
   }).map(x=>x.id||x.nodeName+':'+x.textContent.slice(0,22))
   return [document.documentElement.scrollWidth-innerWidth,bad]
  })
  assert(m[0]<2&&!m[1].length,[width,key,kind,JSON.stringify(m)].join(' '))
  count++
 }
 for(let i=0;i<n;i++){
   for(const w of widths){
     await p.setViewportSize({width:w,height:940})
     if(w<=860)await p.click('#small [data-view=draft]')
     await p.selectOption('#index',String(i))
     await measure(w,i,'original')
     if(i<2&&[390,1440].includes(w))await clip(i+'-source-'+w)
     assert.equal(await p.locator('#source .pickedByBot').count(),1)
     for(const view of ['read','post']){
       await p.click((w<=860?'#small':'.big')+' [data-view='+view+']')
       await measure(w,i,view)
       if(view==='read'&&w===390){
         const visible=await p.locator('#read article').evaluate(article=>{
          const title=article.querySelector('h1').textContent
          return [...article.querySelectorAll('[data-masthead-repeat]')].every(
             el=>!el.getClientRects().length&&title.endsWith(el.textContent.trim()))
         })
         assert(visible)
       }
       if(i<2&&[390,1440].includes(w))await clip(i+'-'+view+'-'+w)
     }
   }
   const a=p.waitForEvent('download')
   await p.click('.big .words')
   const d=await a
   assert.match(d.suggestedFilename(),/试稿\.docx$/)
   const file=join(temp,i+'.docx')
   await d.saveAs(file)
   const text=await p.locator('#saying span').textContent()
   const subjects=await p.locator('#read [data-masthead-repeat]').allTextContents()
   const r=await checker.inspectWord(ctx,file,async page=>{
      const doc=(await page.locator('#article').textContent()).replaceAll('\n','')
      for(const line of [text,...subjects])assert(doc.includes(line))
   })
   assert(r.images>=1);checked++
   console.log(i,r.images,r.widths.map(r=>r.issues.length).join(','))
 }
 await p.goto(uri+'?first=1')
 assert(await p.locator('#viewer').isHidden())
 assert.equal(await p.locator('.pickedByBot').count(),0)
 assert(await p.locator('.big .words').isDisabled())
 await measure(1440,0,'first');await clip('first-1440')
 await p.locator('[data-select="0"]').press('Enter')
 assert.equal(await p.locator('[data-select="0"]').getAttribute('aria-pressed'),'true')
 await p.click('#show')
 assert(await p.locator('#viewer').isVisible())
 assert.equal(await p.locator('#source .pickedByBot').count(),1)
 await p.click('#next');await p.click('#none')
 await p.click('#undo')
 assert.equal(await p.locator('#none').getAttribute('aria-pressed'),'false')
 await p.click('#show');await p.click('#none')
 const file=join(out||temp,'feedback.json')
 const z=p.waitForEvent('download');await p.click('#save');await(await z).saveAs(file)
 const data=JSON.parse(await readFile(file,'utf8'))
 assert.deepEqual(data.picks.map(x=>[x.index,x.before]),[[0,true],[-1,false]])
 assert(!JSON.stringify(data).match(/[\u4e00-\u9fff]/))
 assert(await p.locator('#merge').isHidden())
 await p.goto(uri+'?first=0')
 await p.click('#merge summary')
 const picker=p.locator('#files')
 await picker.setInputFiles([file,file])
 await p.locator('#receipt').getByText(/重复/).waitFor()
 assert(await p.locator('#report').isHidden())
 await picker.setInputFiles({name:'other.json',mimeType:'application/json',buffer:Buffer.from('{}')})
 await p.locator('#receipt').getByText(/未汇总/).waitFor()
 await picker.setInputFiles(file)
 await p.locator('#report').waitFor()
 assert.equal(await p.locator('#totals .report').count(),2)
 const save=p.waitForEvent('download')
 await p.click('#report')
 const stats=join(out||temp,'report.json')
 await (await save).saveAs(stats)
 const report=JSON.parse(await readFile(stats,'utf8'))
 assert.equal(report.文件数,1)
 assert.equal(report.分组.先读来稿.选择数,1)
 assert.equal(report.分组.看过推荐.都不选,1)
 for(const w of [320,390,1440]){
   await p.setViewportSize({width:w,height:940})
   await p.locator('#totals').scrollIntoViewIfNeeded()
   await measure(w,0,'report')
   await clip('report-'+w)
 }
 await p.locator('#totals .report:last-child button').first().click()
 assert.equal(await p.locator('#index').inputValue(),'1')
 assert.deepEqual(errors,[])
 console.log('校读页通过',n,'篇',count,'个视图',checked,'个 Word，先选后看与导出已核对')
}finally{
 await browser?.close()
 await rm(temp,{recursive:true,force:true})
}
