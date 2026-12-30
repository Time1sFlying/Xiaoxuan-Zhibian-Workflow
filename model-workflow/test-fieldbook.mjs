// Exercise the offline viewer on user-selected local files. No existing browser is used.
import {createHash} from 'node:crypto'
import {mkdir,readFile} from 'node:fs/promises'
import {join,resolve} from 'node:path'
import {fileURLToPath,pathToFileURL} from 'node:url'
import assert from 'node:assert/strict'
import checker from './check-word.cjs'

const [book,shots]=process.argv.slice(2)
if (!book || !book.endsWith('.html'))throw Error('请指定本地试读册及可选的截图目录')
const browser=await checker.browserEngine().launch({channel:'msedge',headless:true})
try{
 const page=await browser.newPage({viewport:{width:1400,height:986},acceptDownloads:true})
 const errors=[]
 const blocked=[]
 page.setDefaultTimeout(15000)
 page.on('pageerror',e=>errors.push(e.message))
 page.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,140))})
 await page.route(/^https?:\/\//,r=>{blocked.push(new URL(r.request().url()).host);return r.abort()})
 if(shots)await mkdir(shots,{recursive:true})
 const $=id=>page.locator('#'+id)
 const tab=key=>page.locator('#tabs [data-tab="'+key+'"]').click()
 const snap=async name=>{
  if(shots)await page.screenshot({path:join(shots,name+'.png')})
 }
 const ready=()=>page.waitForFunction(()=>{
  const all=[...document.querySelectorAll('.column[data-active=true]')]
  return all.length>0&&all.every(c=>{
   const f=c.querySelector('iframe')
   return f.dataset.read&&f.dataset.read===c.querySelector('[download]').dataset.sha&&c.querySelector('.status').hidden&&f.offsetHeight>5
  })
 })
 async function nextFrame(){
  await page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r()))))
 }
 async function verifyViewport(label){
  const log=await page.evaluate(()=>{
   const data={width:document.documentElement.scrollWidth,viewport:innerWidth,excess:[],text:0,images:0}
   for(const pane of document.querySelectorAll('.column[data-active=true]')){
    const f=pane.querySelector('iframe')
    const body=f.contentDocument.getElementById('article')
    const paper=pane.querySelector('.scale')
    data.text+=body.textContent.trim().length
    data.images+=body.querySelectorAll('img').length
    const rect=body.getBoundingClientRect()
    if(rect.right>f.clientWidth+1||rect.left< -1||rect.bottom>f.clientHeight+1)data.excess.push(['frame',f.clientHeight,rect.bottom,rect.left,rect.right,f.clientWidth])
    if(paper.clientHeight<f.getBoundingClientRect().height-2)data.excess.push(['height',paper.clientHeight,f.getBoundingClientRect().height])
    for(const img of body.querySelectorAll('img'))if(!img.complete||!img.naturalWidth)data.excess.push(['blank'])
    for(const el of body.querySelectorAll('p,h1,h2,h3,figure')){
     if(el.clientWidth&&el.scrollWidth>el.clientWidth+3)data.excess.push([el.tagName,el.clientWidth,el.scrollWidth])
    }
   }
   return data
  })
  assert.ok(log.text>0,label)
  assert.ok(log.width<=log.viewport+1,label+' 页面横向溢出')
  assert.deepEqual(log.excess,[],label+' 内容越界')
  return log.images
 }
 async function verifyDownload(col,ext){
  const d=col.locator('[download]')
  const expected=await d.getAttribute('data-sha')
  const [got]=await Promise.all([page.waitForEvent('download'),d.click()])
  assert.ok(got.suggestedFilename().endsWith(ext))
  const result=createHash('sha256').update(await readFile(await got.path())).digest('hex')
  assert.equal(result,expected)
  await got.delete()
 }
 await page.goto(pathToFileURL(resolve(book)).href)
 await ready();await nextFrame()
 const rows=$('items').locator('button'),count=await rows.count(),cols=page.locator('.column[data-active=true]')
 const n=await cols.count()
 const end=cols.last()
 const saved=await end.locator('[download]').getAttribute('data-sha')
 await snap('桌面')
 await verifyDownload(end,'.docx')
 await tab('text')
 assert.equal(await end.locator('.plain').isVisible(),true)
 await snap('文案')
 await tab('poster')
 if(await end.locator('.poster').getAttribute('src')){
  await end.locator('.poster').evaluate(img=>img.decode())
  const btn=end.locator('[download]')
  const posterSHA=await btn.getAttribute('data-sha')
  await btn.click()
  await $('artFull').evaluate(img=>img.decode())
  assert.ok(await $('artView').isVisible())
  assert.equal(createHash('sha256').update(await readFile(fileURLToPath(await $('artFull').getAttribute('src')))).digest('hex'),posterSHA)
  await $('artClose').click()
  await snap('海报')
 }
 await tab('word');await ready()
 await $('info').click()
 assert.ok(await $('how').isVisible())
 const proof=await $('notes').locator('.audit-item').count()
 if(proof){
   assert.equal(await $('infoLabel').innerText(),'依据与缺项')
   assert.equal(await $('notes').locator('.audit-steps span').count(),2*proof)
   for(const d of await $('notes').locator('details>summary').all())await d.click()
   await $('how').evaluate(el=>{el.scrollTop=0})
   await snap('核对')
 }
 await page.keyboard.press('Escape')
 for(const size of [320,353,390,414,430]){
  await $('size').selectOption(String(size));await nextFrame()
  await verifyViewport('纸面宽度 '+size)
 }
 const sheets=end.locator('.theme'),looks=end.locator('.look')
 const options=await sheets.locator('option').evaluateAll(xs=>xs.map(el=>el.value))
 const styles=await looks.locator('option').evaluateAll(xs=>xs.map(el=>el.value))
 // Exercise stale frame handling with consecutive requests to the same reader.
 for(const val of [...options,options[0],'lite'])await sheets.selectOption(val)
 await ready();await nextFrame()
 assert.notEqual(await end.locator('[download]').getAttribute('data-sha'),saved)
 await verifyDownload(end,'.docx')
 await verifyViewport('轻量稿')
 if(styles.length>1){
   for(const key of styles){
    await looks.selectOption(key)
    await sheets.selectOption(options[0]);await ready();await nextFrame()
    await verifyViewport('画风 '+key)
   }
 }
 if(styles.length>1)await looks.selectOption(styles[0])
 await sheets.selectOption(options[0]);await ready()
 assert.equal(await end.locator('[download]').getAttribute('data-sha'),saved)
 await $('size').selectOption('390')
 const widths=[1191,1041,1040,893,786,785,540,430,414,390,353,320]
 for(const width of widths){
  await page.setViewportSize({width,height:844})
  await nextFrame();await ready();await nextFrame()
  if(width<=785){
    assert.equal(await cols.count(),1)
    if(n>1){
      const b=$('versions').locator('button')
      await b.first().click();await ready();await nextFrame()
      await verifyViewport('左稿 '+width)
      await b.last().click();await ready();await nextFrame()
    }
  }
  await verifyViewport('窗口宽度 '+width)
  if(width===320&&proof){
    await $('info').click()
    for(const d of await $('notes').locator('details>summary').all())await d.click()
    await $('how').evaluate(el=>{el.scrollTop=0})
    assert.ok(await $('how').evaluate(el=>el.scrollWidth<=el.clientWidth+1))
    await snap('手机核对')
    await page.keyboard.press('Escape')
  }
  if(width===390){
    await snap('手机');await tab('poster')
    for(const img of await cols.locator('.poster[src]').all())await img.evaluate(el=>el.decode())
    await nextFrame();await snap('手机海报');await tab('word');await ready()
  }
 }
 await $('toggle').click()
 assert.ok(await $('chapters').isVisible())
 assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),320)
 await rows.last().click()
 assert.ok(!await $('chapters').isVisible())
 await ready()
 await page.setViewportSize({width:1400,height:986})
 await nextFrame()
 let versions=0,images=0,posters=0
 for(let i=0;i<count;i++){
  await rows.nth(i).click()
  await ready();await nextFrame()
  assert.equal(await rows.nth(i).getAttribute('aria-current'),'true')
  images+=await verifyViewport('第 '+(i+1)+' 篇')
  versions+=await cols.count()
  await tab('poster')
  for(const p of await cols.locator('img.poster[src]').all()){
    const natural=await p.evaluate(async img=>{await img.decode();return img.naturalWidth})
    assert.ok(await p.isVisible())
    assert.ok(natural>100)
    posters++
  }
  await tab('word');await ready()
 }
 const filters=$('filters').locator('button')
 if(await $('filters').isVisible()){
  await filters.nth(1).click()
  assert.ok(await $('items').locator('button:visible').count()>0)
  await filters.first().click()
  assert.equal(await $('items').locator('button:visible').count(),count)
 }
 assert.deepEqual(blocked,[])
 assert.deepEqual(errors,[])
 console.log(JSON.stringify({count,versions,images,posters,widths,styles,themes:options,external:blocked.length}))
}finally{await browser.close()}
