/* Read a single copied HTML, change its destination offline and validate the downloaded DOCX. */
import {mkdtemp,rm,readFile,writeFile} from 'node:fs/promises'
import {execFileSync} from 'node:child_process'
import {tmpdir} from 'node:os'
import {join,resolve} from 'node:path'
import {pathToFileURL} from 'node:url'
import assert from 'node:assert/strict'
import checker from './check-word.cjs'

const python=process.argv[2]||'python3'
const root=await mkdtemp(join(tmpdir(),'sqtp-offline-'))
const book=join(root,'组内试排.html')
let browser
try{
 if(process.argv[3])await writeFile(book,await readFile(resolve(process.argv[3])))
 else execFileSync(python,['-m','model.portable','--demo','--out',book])
 const data=await readFile(book,'utf8')
 assert(!data.includes('project.json')&&!data.includes('model-output')&&!data.includes('工作区私有记录'))
 assert(data.includes("connect-src 'none'"))
 browser=await checker.browserEngine().launch({channel:'msedge',headless:true})
 const ctx=await browser.newContext({offline:true,acceptDownloads:true,viewport:{width:1400,height:900}})
 const events=[]
 ctx.on('request',r=>{if(/^https?:/.test(r.url()))events.push('network')})
 ctx.on('page',p=>p.on('pageerror',e=>events.push(e.message)))
 const page=await ctx.newPage()
 page.setDefaultTimeout(6500)
 await page.goto(pathToFileURL(book).href)
 await page.waitForSelector('#paper article h1')
 assert.equal(await page.locator('#items button').count(),5)
 assert.equal(await page.locator('#reprint').textContent(),'离线存 Word')
 const submitted=[]
 async function save(index){
   const expected=await page.evaluate(()=>{
     const root=document.querySelector('#paper article')
     return {
       title:root.querySelector('h1').textContent,
       images:root.querySelectorAll('[data-kind=image] img').length,
       rows:[...root.querySelectorAll('[data-kind]')].map(e=>{
         const kind=e.dataset.kind
         if(kind==='image')return ''
         if(kind==='rule')return '——'
         if(kind==='ornament')return '·　·　·'
         if(kind==='fact')return e.querySelector('b').textContent+'　'+e.querySelector('span').textContent
         return e.dataset.originalTitle||e.dataset.band||e.textContent
       })
     }
   })
   const downloading=page.waitForEvent('download',{timeout:18000})
   await page.locator('#reprint').click()
   const file=await downloading.catch(async err=>{console.error(await page.innerText('#printed'));throw err})
   assert(file.suggestedFilename().endsWith('.docx'))
   const target=join(root,index+'.docx')
   await file.saveAs(target)
   const status=await page.locator('#printed').textContent()
   console.log(status)
   assert(status.includes('校对这份 Word'))
   const layer=page.locator('.offline-inspector')
   assert(await layer.evaluate(e=>e.inert))
   await page.locator('#printed button').click()
   assert(!(await layer.evaluate(e=>e.inert)))
   const frame=page.frameLocator('iframe[title^=当前导出]')
   await frame.locator('#article:not([hidden])').waitFor()
   assert(await frame.locator('#follow').isHidden())
   await frame.locator('[data-view="both"]').click()
   await frame.locator('#profileFormat').click()
   await frame.locator('#proofDelta:not([hidden])').waitFor()
   if(process.env.PORTABLE_SHOTS&&index===0)
     await page.screenshot({path:join(process.env.PORTABLE_SHOTS,'proof.png')})
   await page.locator('.offline-inspector button').click()
   assert.equal(await page.locator('#bar').evaluate(e=>e.inert),false)
   const output=await checker.inspectWord(ctx,target)
   assert.equal(output.images,expected.images)
   assert.equal(output.widths.length,5)
   if(submitted[index])assert.deepEqual(submitted[index],{...expected,index})
   submitted[index]={...expected,index}
   if(process.env.PORTABLE_SHOTS)await writeFile(join(process.env.PORTABLE_SHOTS,index+'.docx'),await readFile(target))
   assert(output.widths.every(row=>row.width>0&&row.height>0))
   const remaining=output.widths.flatMap(row=>row.issues)
   assert.equal(status.includes('五档未检出'),remaining.length===0)
   console.log(index,expected.title,output.images,'images',output.widths.map(x=>x.issues.length))
 }
 for(const k of [0,1,2,3,4]){
   await page.locator('#items button').nth(k).click()
   for(const width of [320,375,430,681,875,1024,1400]){
     await page.setViewportSize({width,height:900})
     const outside=await page.evaluate(()=>[...document.querySelectorAll('html,#bar,.nav,nav,main,.m-article,[data-kind]')]
         .filter(e=>e.scrollWidth>e.clientWidth+1).map(e=>e.id||e.className||e.tagName))
     assert.deepEqual(outside,[],width+' px')
     await page.evaluate(()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done))))
     if(process.env.PORTABLE_SHOTS&&[320,1400].includes(width)&&k===0)
       await page.screenshot({path:join(process.env.PORTABLE_SHOTS,'reader-'+width+'.png')})
   }
   await save(k)
 }
 // Re-open the text-only notice without images to wait on. The inspector
 // must never classify a zero-sized iframe as five passing measurements.
 for(let attempt=0;attempt<3;attempt++)await save(4)
 // A collapsed frame must not count as a successful visual check. The
 // underlying document remains downloadable, even on unsupported browsers.
 const hide=await page.addStyleTag({content:'.offline-inspector iframe{width:0!important;height:0!important}'})
 const [unchecked]=await Promise.all([page.waitForEvent('download'),page.locator('#reprint').click()])
 const note=await page.locator('#printed').textContent()
 assert(note.includes('未完成')&&!note.includes('五档未检出'))
 const unverified=join(root,'unchecked.docx')
 await unchecked.saveAs(unverified)
 const fallback=await checker.inspectWord(ctx,unverified)
 assert(fallback.widths.every(row=>row.width>0&&row.height>0))
 assert.equal(fallback.images,0)
 await hide.evaluate(el=>el.remove())
 // Switching away during inspection must not download the wrong article.
 let stale=false
 const onFile=()=>{stale=true}
 page.on('download',onFile)
 await page.evaluate(()=>{
   const source=document.querySelector('#proofSource')
   const code=source.textContent
   source.textContent=JSON.stringify('<html><body>测试等待中的页面</body></html>')
   const observer=new MutationObserver(()=>{
     if(!document.querySelector('.offline-inspector'))return
     observer.disconnect()
     source.textContent=code
     document.querySelector('#items button').click()
   })
   observer.observe(document.body,{childList:true})
   document.querySelector('#reprint').click()
 })
 await page.locator('#reprint:enabled').waitFor()
 assert.equal(stale,false)
 assert((await page.locator('#printed').textContent()).includes('未下载'))
 assert.equal(await page.locator('.offline-inspector').count(),0)
 page.off('download',onFile)
 await page.locator('#items button').first().click()
 await page.selectOption('#editor [data-picker]','lantian')
 await page.locator('#editor [data-key=size]').fill('16')
 const change=async(k,v)=>page.locator('#editor [data-key='+k+']').evaluate((field,value)=>{
    field.value=value;field.dispatchEvent(new Event('input',{bubbles:true}))
 },v)
 await change('creditSize','13')
 await change('before','1')
 await change('after','0.5')
 await change('missing','omit')
 await change('creditAlign','right')
 await change('tracking','1.5')
 const tile=Buffer.from('iVBORw0KGgoAAAANSUhEUgAAACgAAAAICAIAAAAEMCoMAAAACXBIWXMAAAPoAAAD6AG1e1JrAAAAHElEQVQokWPQDOoaEMQwanHQaFBrjiauLqqEAQB/oEZQ0VxaYwAAAABJRU5ErkJggg==','base64')
 for(const i of [0,1]){
   const field=page.locator('#editor .re-end input[type=file]').nth(i)
   await field.setInputFiles({name:'固定图.png',mimeType:'image/png',buffer:tile})
   await page.waitForSelector('#paper [data-asset='+(i?'brandBottom':'brandTop')+'] img')
 }
 await save(5)
 assert.equal(submitted[5].images,submitted[0].images+2)
 await page.locator('#items button').nth(1).click()
 assert.equal(await page.locator('#paper [data-reading=brand]').count(),0)
 await page.locator('#items button').first().click()
 assert.equal(await page.locator('#paper [data-reading=brand]').count(),0)
 assert.deepEqual(events,[])
 await writeFile(join(root,'expected.json'),JSON.stringify(submitted))
 execFileSync(python,['-c',String.raw`
from docx import Document
from docx.oxml.ns import qn
from pathlib import Path
from zipfile import ZipFile
from lxml import etree as ET
import json,sys
root=Path(sys.argv[1])
for exp in json.loads((root/'expected.json').read_text(encoding="utf8")):
    src=root/(str(exp['index'])+'.docx')
    with ZipFile(src) as z:
        assert z.testzip() is None
        for f in z.namelist():
            assert not f.startswith('/') and '..' not in f.split('/')
            if f.endswith(('.xml','.rels')):
                tree=ET.fromstring(z.read(f))
                assert not tree.xpath('//*[@TargetMode="External"]')
    doc=Document(src)
    assert doc.core_properties.title==exp["title"]
    assert len(doc.inline_shapes)==exp['images']
    actual=[p.text.replace('\n','') for p in doc.paragraphs]
    assert actual==exp["rows"],(exp["index"],[(i,x,y) for i,(x,y) in enumerate(zip(actual,exp["rows"])) if x!=y][:3])
    if exp["index"]==5:
        assert not any('丨待填' in t for t in actual)
        assert len(doc.inline_shapes)==4
        main=next(p for p in doc.paragraphs if p.text.startswith('同一段'))
        assert main.runs[0].font.size.pt==12.0
        assert main.runs[0]._r.xpath('./w:rPr/w:spacing')[0].get(qn("w:val"))=="23"
        credit=next(p for p in doc.paragraphs if "南窗剧社" in p.text)
        assert credit.runs[0].font.size.pt==10.0 and credit.alignment==2
        hero=[p for p in doc.paragraphs if p._p.xpath('.//w:drawing')][1].paragraph_format
        assert abs(hero.space_before.pt-16*.75*1.85)<.1
        assert abs(hero.space_after.pt-16*.75*1.85*.5)<.1
`,root],{stdio:'inherit'})
 console.log('PASS | 单文件、5 份试读、格式与固定图、6 份原生 Word、全文及署名离线回读')
}finally{
 if(browser)await browser.close()
 await rm(root,{recursive:true,force:true})
}
