// Run in model-workflow. Only the synthetic fixture and an isolated offline browser are used.
import checker from './check-word.cjs'
import assert from 'node:assert/strict'
import {execFileSync} from 'node:child_process'
import {mkdtempSync,readFileSync,rmSync} from 'node:fs'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {pathToFileURL} from 'node:url'
const {expand,inspectWord}=checker
const chromium=checker.browserEngine()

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
studio.generate(fixture["facts"],None,root/"invite",reuse_from=root/"demo",
                theme=dict(fixture["theme"],layout="invite",decoration="auto"),posters=False)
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
        text:text.map(px),
        slots:[...a.querySelectorAll('.lost,img:not([hidden])')].map(px),
        sizes:[...a.querySelectorAll('img:not([hidden])')].map(e=>{
          const r=e.getBoundingClientRect()
          return [r.width,Math.round(r.height*10)/10]
        }),
        landmarks:['时间','地点','报名'].map(k=>px(text.find(e=>e.textContent.startsWith(k))))}
    })
    const expected=measurements[key]
    assert.equal(dims.width,measurements.width)
    assert.deepEqual(dims.profile,measurements.profile)
    assert.deepEqual(dims.boxes,expected.boxes)
    // The signed-in editor was measured directly; anonymous slots are screenshot estimates.
    if(key==='signedIn'){
      for(const group of ['slots','sizes','text','landmarks','height'])assert.deepEqual(dims[group],expected[group])
    }
    for(const group of ['slots','landmarks','height']){
      const actual=[].concat(dims[group]), reference=[].concat(expected[group])
      assert.equal(actual.length,reference.length)
      actual.forEach((y,i)=>assert(Math.abs(y-reference[i])<=4,
        key+' '+group+' #'+(i+1)+' at '+y+' px, expected about '+reference[i]+' px'))
    }
    console.log(key,dims.height,dims.landmarks,dims.boxes.length+' boxes')
  }
  async function scan(){
    const prior=await page.locator('#article').boundingBox()
    await page.click('#scanWidths')
    const rows=await page.locator('#widthRows tr').evaluateAll(rs=>rs.map(row=>
      [...row.cells].map(cell=>parseInt(cell.textContent,10))))
    assert.equal(rows.length,5)
    assert.equal(await page.locator('.widthProbe').count(),0)
    assert.equal((await page.locator('#article').boundingBox()).height,prior.height)
    await page.click('#closeReport')
    return rows
  }
  await measure('original')
  assert.deepEqual((await scan())[3].slice(0,4),[415,2588,1904,1968])
  await page.click('#quickMissing')
  await measure('signedIn')
  assert.deepEqual((await scan())[3].slice(0,4),[415,1337,951,1015])
  assert.match(await page.textContent('#flags'),/正文末行仅一字/)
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
  await page.setViewportSize({width:1480,height:920})
  const invite=join(work,'invite')
  await page.goto(pathToFileURL(join(invite,'Word导入预览.html')).href)
  await page.waitForSelector('#article h1')
  const body=await page.locator('#article').textContent()
  assert(body.indexOf('报名') < body.indexOf('我只路过'))
  for(const [id,file] of [['orig','秀米带图稿.docx'],['other','秀米分节对照稿.docx'],['lite','秀米轻量稿.docx']]){
    await page.click('#'+id)
    await page.waitForSelector('#'+id+'[aria-pressed=true]')
    if(id!=='lite')assert.equal(await page.locator('#article').textContent(),body)
    const save=page.waitForEvent('download')
    await page.click('#download')
    assert.deepEqual(readFileSync(await (await save).path()),readFileSync(join(invite,file)))
    const report=await scan()
    for(const [width,height,time,signup] of report){
      await page.locator('#widths button',{hasText:String(width)}).click()
      const actual=await page.locator('#article').evaluate(a=>{
        const b=a.getBoundingClientRect()
        return [b.width,Math.round(b.height),...['时间','报名'].map(key=>{
          const el=[...a.querySelectorAll('p')].find(e=>e.textContent.startsWith(key))
          return Math.round(el.getBoundingClientRect().top-b.top)
        })]
      })
      assert.deepEqual(actual,[width,height,time,signup])
      assert(signup < 620)
    }
  }
  await page.click('#scanWidths')
  const original=await page.textContent('#article')
  await page.locator('#widthReport .try').first().click()
  const trial=page.locator('#widthReport textarea')
  await trial.fill('借你看一眼月亮')
  assert.match(await page.textContent('#widthReport output'),/五档均未发现/)
  await trial.fill('标题过长'.repeat(12))
  assert.match(await page.textContent('#widthReport output'),/320 px/)
  await trial.fill('<img src=x>')
  assert.equal(await page.locator('#widthReport img,.widthProbe').count(),0)
  assert.equal(await page.textContent('#article'),original)
  await page.locator('#widthReport .excerpt').first().click()
  assert.equal(await page.locator('#article .located').count(),1)
  assert.equal(await page.locator('#widthReport').isVisible(),false)
  const first=join(output,'秀米带图稿.docx')
  assert.equal(expand([first,output,invite]).length,5)
  const fresh=await inspectWord(context,first)
  assert.equal(fresh.images,5)
  assert.equal(fresh.widths.length,5)
  assert.deepEqual(fresh.widths.map(row=>row.width),[320,360,390,415,430])
  assert.equal(fresh.widths[3].signup,measurements.signedIn.landmarks[2])
  assert.equal(fresh.widths[3].issues[0].kind,'正文末行仅一字')
  assert.deepEqual(errors,[])
  console.log('PASS | Xiumi offline calibration')
}finally{
  await browser?.close()
  rmSync(work,{recursive:true,force:true})
}
