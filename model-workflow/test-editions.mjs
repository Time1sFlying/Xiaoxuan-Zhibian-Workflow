/* Verify the book produced by training.writing.edition_book, offline.
   node test-editions.mjs <book.html> [screenshots-directory] */
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {readFile,mkdir} from 'node:fs/promises'
import {resolve,join} from 'node:path'
import {pathToFileURL} from 'node:url'
import checker from './check-word.cjs'

const input=process.argv[2]
if(!input)throw Error('请指定要检查的离线试读册。')
const dir=process.argv[3]
if(dir)await mkdir(dir,{recursive:true})
const browser=await checker.browserEngine().launch({channel:'msedge'})
const stats={topics:0,variants:0,documents:0,measurements:0,downloads:0,events:[]}
try{
 const context=await browser.newContext({offline:true,acceptDownloads:true,viewport:{width:1400,height:950}})
 await context.addInitScript(()=>{
   Object.defineProperty(navigator,'clipboard',{value:{writeText:async value=>{window.sampleCopy=value}}})
 })
 const p=await context.newPage()
 p.on('request',r=>{if(/^https?:/.test(r.url()))stats.events.push('external')})
 p.on('pageerror',e=>stats.events.push(e.message))
 p.setDefaultTimeout(9000)
 await p.goto(pathToFileURL(resolve(input)).href)
 const $=id=>p.locator('#'+id)
 const chosen=async id=>$(id).locator('[aria-pressed=true]').getAttribute('data-pick')
 const picks=async id=>$(id).locator('button').evaluateAll(xs=>xs.map(x=>x.dataset.pick))
 const change=async(id,key)=>{
   await $(id).locator('button[data-pick="'+key+'"]').click()
   await p.waitForSelector('#reader[data-read]',{state:'attached'})
   assert.equal(await chosen(id),key)
 }
 const topics=await picks('topics')
 stats.topics=topics.length
 for(const n of topics){
   await change('topics',n)
   const ready=await $('reader').getAttribute('data-read')
   if(await $('copyReview').isVisible()){
     const proposed=await $('reviewShortcut').isVisible()
     await $('copyReview').click()
     assert.equal(await $('draftTitle').textContent(),await $('headline').textContent())
     assert.equal(await $('compareMode').isVisible(),proposed)
     if(proposed){
       const first=await $('baseTitle').textContent()
       assert(first&&await $('firstExtras').isVisible())
       if(await $('chooseFirst').textContent()==='原短稿'){
         const delta=await p.evaluate(()=>{
           const select=s=>[...document.querySelectorAll(s)].map(e=>e.innerText)
           return {old:select('#base > div'),kept:select('#draft > div:not(.addition)'),
             added:select('#draft > div.addition').length}
         })
         assert.deepEqual(delta.kept,delta.old)
         assert.equal(await $('draftLabel').textContent(),delta.added?'适度展开':'保留短稿')
       }
       if(n==='0'&&dir)await p.screenshot({path:join(dir,'first-reply.png')})
       await $('chooseBase').click()
       assert(await $('firstExtras').isHidden())
       assert(await $('base').textContent())
       await $('chooseFirst').click()
       assert.equal(await $('baseTitle').textContent(),first)
     }
     await $('comparison').locator('button.close').click()
   }
   const [download]=await Promise.all([p.waitForEvent('download'),$('download').click()])
   const digest=createHash('sha256').update(await readFile(await download.path())).digest('hex')
   assert.equal(digest,await $('download').getAttribute('data-sha'))
   stats.downloads++
   if(n==='0'){
     for(const w of [1400,1120,980,771,768,390,353,320]){
       await p.setViewportSize({width:w,height:960})
       await p.evaluate(()=>new Promise(end=>requestAnimationFrame(()=>requestAnimationFrame(end))))
       const overflow=await p.evaluate(()=>[document.documentElement.scrollWidth-innerWidth,
         ...[...document.querySelectorAll('#headingList button,.proof,.desk')].map(e=>e.scrollWidth-e.clientWidth)])
       if(dir&&[1400,390,320].includes(w))await p.screenshot({path:join(dir,'book-'+w+'.png')})
       assert(Math.max(...overflow)<=2,String(w)+' '+overflow)
       if(w<=770){
         assert(await $('topicPicker').isVisible())
         if(await $('reviewShortcut').isVisible()){
           await $('reviewShortcut').click()
           assert(await $('comparison').isVisible())
           assert(await $('comparison').evaluate(el=>el.scrollWidth<=el.clientWidth+1))
           await $('comparison').locator('button.close').click()
         }
         assert(await $('desk').isHidden())
         await $('toggleDesk').click()
         assert(await $('desk').isVisible())
         assert(await $('desk').evaluate(el=>el.scrollWidth<=el.clientWidth+1))
         await $('toggleDesk').click()
         assert((await $('reader').boundingBox()).y<440)
         assert.equal(await $('mobileDownload').getAttribute('href'),await $('download').getAttribute('href'))
       }
     }
     await p.setViewportSize({width:1400,height:950})
     await $('copyTitle').click()
     assert.equal(await p.evaluate(()=>window.sampleCopy),await $('headline').textContent())
     await $('copySummary').click()
     assert(await p.evaluate(()=>window.sampleCopy===document.querySelector('#copyText').value&&!!window.sampleCopy))
     await change('width','353')
     await $('readMore').click()
     await p.frameLocator('#full').locator('#deviceWidths button[aria-pressed=true]').filter({hasText:'353'}).waitFor()
     await $('tool').locator('button.close').click()
     await change('width','414')
   }
   for(const medium of await picks('looks')){
     stats.variants++
     await change('looks',medium)
     for(const theme of await picks('headingList')){
       await change('headingList',theme)
       assert.equal(await $('reader').getAttribute('data-read'),[n,medium,theme].join('-'))
       const state=await p.evaluate(async()=>{
         const link=document.getElementById('download')
         const bytes=await file.arrayBuffer()
         const sha=[...new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))]
           .map(x=>x.toString(16).padStart(2,'0')).join('')
         const frame=document.querySelector('#reader'),doc=frame.contentDocument
         const article=doc.querySelector('#article')
         return {hash:sha===link.dataset.sha,flow:article.dataset.flow,
          ok:[...article.querySelectorAll('img')].every(e=>e.complete&&e.naturalWidth>0),
          text:article.innerText.length,bottom:Math.ceil(article.getBoundingClientRect().bottom)-frame.clientHeight}
       })
       assert(state.hash&&state.ok&&state.text>0&&state.bottom<=1,ready+' '+JSON.stringify(state))
       if(theme!=='lite')assert.equal(state.flow,'phone')
       stats.documents++
       for(const w of [320,353,390,414,430]){
         const measure=await p.evaluate(async width=>{
           document.querySelector('#width [data-pick="'+width+'"]').click()
           await new Promise(end=>requestAnimationFrame(()=>requestAnimationFrame(end)))
           const frame=document.querySelector('#reader'),article=frame.contentDocument.getElementById('article')
           const rect=article.getBoundingClientRect()
           return [Math.round(rect.width),article.scrollWidth-article.clientWidth,rect.bottom-frame.clientHeight]
         },w)
         assert(measure[0]===w&&measure[1]<2&&measure[2]<2,[n,medium,theme,w,measure].join(' '))
         stats.measurements++
       }
     }
   }
   await $('reset').click()
   await p.waitForSelector('#reader[data-read]',{state:'attached'})
   assert.equal(await $('reader').getAttribute('data-read'),ready)
   console.log(ready,stats.documents,stats.measurements)
 }
 assert.deepEqual(stats.events,[])
 console.log(JSON.stringify(stats))
}finally{
 await browser.close()
}
