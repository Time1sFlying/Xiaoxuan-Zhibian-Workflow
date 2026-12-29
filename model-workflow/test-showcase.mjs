/* Check a gallery and the optional matching portable HTML. No accounts or network. */
import {pathToFileURL} from 'node:url'
import {join,resolve} from 'node:path'
import {mkdtemp,mkdir,rm} from 'node:fs/promises'
import {tmpdir} from 'node:os'
import assert from 'node:assert/strict'
import checker from './check-word.cjs'
const file=process.argv[2]
if(!file)throw Error('请提供 model.showcase 导出的 HTML 路径')
const out=process.argv[3]
if(out)await mkdir(out,{recursive:true})
const temp=await mkdtemp(join(tmpdir(),'sqtp-art-'))
const errors=[]
let browser
try{
 browser=await checker.browserEngine().launch({channel:'msedge',headless:true})
 const ctx=await browser.newContext({offline:true,acceptDownloads:true,viewport:{width:1190,height:940}})
 ctx.on('request',r=>{if(/^https?:/.test(r.url()))errors.push('network')})
 ctx.on('page',p=>p.on('pageerror',e=>errors.push(e.message)))
 const page=await ctx.newPage()
 page.setDefaultTimeout(12500)
 await page.goto(pathToFileURL(resolve(file)).href)
 const tabs=page.locator('#tabs button')
 await tabs.first().waitFor()
 const n=await tabs.count()
 let checks=0,books=0
 const url=page.url()
 for(let i=0;i<n;i++){
   await tabs.nth(i).click()
   const modes=await page.locator('#versions').isHidden()?['new']:['both','new','old']
   const title=await page.locator('#title').textContent()
   for(const kind of ['poster','safe','separate']){
     await page.locator('#view [data-value='+kind+']').click()
     for(const v of modes){
       if(modes.length>1)await page.locator('#versions [data-value='+v+']').click()
       const pictures=page.locator('#board img')
       assert.equal(await pictures.count(),(v==='both'?2:1)*(kind==='poster'?1:2))
       await pictures.evaluateAll(items=>Promise.all(items.map(img=>img.decode())))
       for(const width of [320,375,415,620,740,970,980,1190,1440]){
         await page.setViewportSize({width,height:940})
         const result=await page.evaluate(()=>{
            const opts=[...document.querySelectorAll('#board img')]
            return [document.documentElement.scrollWidth-innerWidth,opts.every(img=>{
              const r=img.getBoundingClientRect(),square=img.closest('.crop')||img.closest('.square')
              return r.width>50&&r.right<=innerWidth+1&&img.complete&&img.naturalWidth>0&&(!square||Math.abs(r.width-r.height)<1)
            })]
         })
         assert(result[0]<=1&&result[1],[i,kind,v,width,result].join('/'))
         if(out&&i===0&&((width===1190&&v===modes[0])||(width===375&&v==='new'))){
           await page.evaluate(()=>window.scrollTo(0,0))
           await page.screenshot({path:join(out,kind+width+'.png'),fullPage:true})
         }
         checks++
       }
       await pictures.last().click()
       assert(await page.locator('#zoom').isVisible())
       await page.locator('#large').evaluate(img=>img.decode())
       await page.locator('#actual').click()
       await page.keyboard.press('Escape')
       assert(await page.locator('#zoom').isHidden())
     }
   }
   if(await page.locator('#read').isVisible()){
     await page.locator('#read').click()
     await page.locator('#paper article h1').waitFor()
     assert.equal(await page.locator('#pagePicker').inputValue(),String(i))
     const label=await page.locator('#items [aria-pressed=true]').textContent()
     const expected=await page.locator('#paper article [data-kind=image] img').count()
     const [item]=await Promise.all([page.waitForEvent('download',{timeout:23000}),page.locator('#reprint').click()])
     assert(item.suggestedFilename().endsWith('.docx'))
     const target=join(out||temp,i+'.docx')
     await item.saveAs(target)
     const verified=await checker.inspectWord(ctx,target)
     assert.equal(verified.images,expected)
     assert.equal(verified.widths.length,5)
     assert(verified.widths.every(o=>o.width>0&&o.height>0))
     console.log(i,label,title,expected,'图',verified.widths.map(o=>o.issues.length))
     books++
     await page.goto(url)
   }
 }
 assert.deepEqual(errors,[])
 console.log(n+' 组，'+checks+' 个画面，'+books+' 份 Word 回读通过。')
}finally{
 await browser?.close()
 await rm(temp,{recursive:true,force:true})
}
