import {chromium} from 'playwright-core'
import {spawn} from 'node:child_process'
import {once} from 'node:events'
import assert from 'node:assert/strict'
const child=spawn(process.argv[2],['-u','-c',`from model import center
import tempfile
temp=tempfile.TemporaryDirectory()
center.OUT=center.Path(temp.name)
center.bailian.KEY=None
http=center.ThreadingHTTPServer(('127.0.0.1',0),center.Handler)
print(http.server_port)
http.serve_forever()`],{stdio:['ignore','pipe','ignore']})
let browser
try{
 const [port]=await once(child.stdout,'data')
 browser=await chromium.launch({channel:'msedge'})
 const page=await browser.newPage()
 page.setDefaultTimeout(30000)
 page.on('pageerror',console.error)
 page.on('dialog',d=>d.accept())
 page.on('response',async r=>{if(r.status()>=400&&!r.url().includes('favicon'))console.log(await r.text())})
 await page.goto('http://127.0.0.1:'+port.toString().trim())
 await page.click('#sample')
 await page.click('#extract')
 await page.check('#confirm')
 await page.click('#submit')
 await page.waitForSelector('#art')
 await page.locator('#art').evaluate(e=>e.decode())
 await page.screenshot({path:'../../studio-preview.png'})
 const download=page.waitForEvent('download')
 await page.click('#zip')
 assert.ok(await (await download).path())
 const original=await page.textContent('#title')
 await page.selectOption('#retheme','orbit')
 await page.setInputFiles('#replaceHero','themes/lake.png')
 await page.check('#articleOnly')
 const calls=[]
 page.on('request',r=>{if(r.method()==='POST')calls.push(new URL(r.url()).pathname)})
 await page.click('#reflow')
 await page.waitForFunction(()=>document.querySelector('#history').options.length===2)
 assert.deepEqual(calls,['/reflow'])
 assert.equal(await page.textContent('#title'),original)
 assert.equal(await page.locator('#tabs button').nth(1).isVisible(),false)
 await page.click('#edit')
 await page.fill('#title','摄影漫步 · 新版')
 await page.click('#repack')
 await page.waitForSelector('#art')
 assert.equal(await page.textContent('#title'),'摄影漫步 · 新版')
 assert.equal(await page.locator('#history option').count(),3)
 await page.click('a[href="#create"]')
 await page.setViewportSize({width:390,height:844})
 assert(await page.evaluate(()=>document.documentElement.scrollWidth<=390))
 console.log('PASS')
}finally{child.kill();await browser?.close()}
