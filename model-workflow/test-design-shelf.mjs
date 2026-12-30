import assert from 'node:assert/strict'
import {chromium} from 'playwright-core'
import fs from 'node:fs'
const designs=JSON.parse(fs.readFileSync('themes/designs.json','utf8'))
const browser=await chromium.launch({channel:'msedge'})
try{
 const page=await browser.newPage()
 page.setDefaultTimeout(6000)
 const errors=[]
 page.on('pageerror',e=>errors.push(e.message))
 await page.goto(process.argv[2]+'#create')
 const toggle=page.locator('#designShelf summary')
 assert.equal(await page.locator('#designShelf').evaluate(e=>e.open),false)
 await toggle.click()
 await page.waitForSelector('#designCards button')
 for(const group of ['Simple','Scene','Prints']){
   const btn=page.locator('#show'+group)
   if(!await btn.isVisible())continue
   await btn.click()
   const cards=page.locator('#themes button[data-group]:visible:not([data-key=auto])')
   assert.equal(await cards.count(),Number((await btn.textContent()).split(' · ')[1]))
   await cards.first().click()
   await toggle.click()
   assert.equal(await page.textContent('#libraryChoice'),await cards.first().evaluateAll(()=>document.querySelector('#themes .active').textContent))
   await toggle.click()
 }
 await page.click('#showSets')
 for(const [key,d] of Object.entries(designs)){
  const card=page.locator('[data-design="'+key+'"]')
  await card.click()
  assert.equal(await card.getAttribute('aria-pressed'),'true')
  assert.equal(await page.inputValue('#layout'),d.layout)
  assert.equal(await page.inputValue('#decoration'),d.decoration)
  assert.ok(await card.locator('img').evaluate(e=>e.naturalWidth>0))
  await page.selectOption('#designAgain',key,{force:true})
  for(const [id,value] of Object.entries({retheme:key,relayout:d.layout,redecorate:d.decoration,designAgain:key}))assert.equal(await page.inputValue('#'+id),value)
 }
 for(const width of [1280,390]){
  await page.setViewportSize({width,height:900})
  const box=await page.locator('#designShelf').boundingBox()
  assert.ok(box.x>=0&&box.x+box.width<=width+1,JSON.stringify(box))
  console.log(width,box)
 }
 await page.click('#closeLibrary')
 assert.equal(await page.locator('#designShelf').evaluate(e=>e.open),false)
 assert.equal(await page.textContent('#libraryChoice'),Object.values(designs).at(-1).label)
 assert.deepEqual(errors,[])
 console.log('PASS')
}finally{await browser.close()}
