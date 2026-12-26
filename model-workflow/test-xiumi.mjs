// Run in model-workflow. Only the synthetic fixture and an isolated offline browser are used.
import {chromium} from 'playwright-core'
import assert from 'node:assert/strict'
import {execFileSync} from 'node:child_process'
import {mkdtempSync,readFileSync,rmSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {pathToFileURL} from 'node:url'

const python=process.argv[2]||(process.platform==='win32'?'python':'python3')
const {measurements}=JSON.parse(readFileSync('tests/stargazing.json','utf8'))
const work=mkdtempSync(join(tmpdir(),'xiumi-proof-')), output=join(work,'demo')
let browser
try {
  // Keep the real aspect ratio without checking an illustration into the repository.
  execFileSync(python,['-c',`from model import studio
from pathlib import Path
from PIL import Image
import json, sys
root = Path(sys.argv[1])
fixture = json.loads(Path("tests/stargazing.json").read_text(encoding="utf8"))
art = root / "main.png"
Image.new("RGB",(1536,1024),"#323156").save(art)
studio.generate(fixture["facts"],lambda _:fixture["copy"],root/"demo",art=art,
                theme=fixture["theme"],posters=False)
`,work])
  browser=await chromium.launch({channel:'msedge',headless:true})
  const context=await browser.newContext({offline:true,viewport:{width:1480,height:920}})
  const page=await context.newPage(),errors=[]
  page.setDefaultTimeout(6000)
  page.on('pageerror',e=>errors.push(e.message))
  page.on('request',r=>{if(/^https?:/.test(r.url()))errors.push(r.url())})
  await page.goto(pathToFileURL(join(output,'Word导入预览.html')).href+'#missing')
  await page.waitForSelector('#article .lost')
  async function measure(key) {
    await page.evaluate(async()=>{
      await document.fonts.ready
      await new Promise(end=>requestAnimationFrame(()=>requestAnimationFrame(end)))
    })
    const dims=await page.locator('#article').evaluate(a=>{
      const rect=a.getBoundingClientRect(), style=getComputedStyle(a)
      const px=el=>Math.round(el.getBoundingClientRect().top-rect.top)
      const text=[...a.querySelectorAll('[data-box]')], groups={}
      for(const x of text)groups[x.dataset.box]=(groups[x.dataset.box]||0)+1
      const line=el=>parseFloat(getComputedStyle(el).lineHeight)
      return {width:rect.width,height:Math.round(rect.height),boxes:Object.values(groups),
        profile:[parseFloat(style.fontSize),line(a)/parseFloat(style.fontSize),
          parseFloat(style.letterSpacing),parseFloat(getComputedStyle(a.querySelector('.continued')).marginTop),
          parseFloat(style.paddingLeft)-16],
        slots:[...a.querySelectorAll('.lost')].map(px),
        landmarks:['时间','地点','报名'].map(k=>px(text.find(e=>e.textContent.startsWith(k))))}
    })
    const expected=measurements[key]
    assert.equal(dims.width,measurements.width)
    assert.deepEqual(dims.profile,measurements.profile)
    assert.deepEqual(dims.boxes,expected.boxes)
    // Editor positions are measured from screenshots, with a few pixels of reading error.
    for(const group of ['slots','landmarks','height']){
      const actual=[].concat(dims[group]), reference=[].concat(expected[group])
      assert.equal(actual.length,reference.length)
      actual.forEach((y,i)=>assert(Math.abs(y-reference[i])<=4,
        key+' '+group+' #'+(i+1)+' at '+y+' px, expected about '+reference[i]+' px'))
    }
    console.log(key,dims.height,dims.landmarks,dims.boxes.length+' boxes')
  }
  await measure('original')
  await page.click('#assetToggle')
  await page.click('[data-pick=marks]')
  assert.equal(await page.locator('#article .lost').count(),4)
  const download=page.waitForEvent('download')
  await page.click('#packPics')
  const archive=await (await download).path()
  execFileSync(python,['-c',`from zipfile import ZipFile
import sys
with ZipFile(sys.argv[1]) as z:
    assert z.testzip() is None and len(z.namelist())==3
    lines=z.read("图位清单.txt").decode("utf-8-sig").splitlines()[2:]
    assert len(lines)==4 and all("图01" not in row for row in lines)
`,archive])
  await page.click('[data-pick=all]')
  await page.click('#seeImages')
  await page.click('#lite')
  await page.waitForSelector('#lite[aria-pressed=true]')
  await measure('light')
  await page.click('#quickMissing')
  assert.equal(await page.locator('#article .lost').count(),0)
  await page.setViewportSize({width:320,height:760})
  await page.waitForFunction(()=>document.querySelector('#flags').textContent.includes('标题末行仅一字'))
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=320))
  assert.deepEqual(errors,[])
  console.log('PASS | Xiumi offline calibration')
}finally{
  await browser?.close()
  rmSync(work,{recursive:true,force:true})
}
