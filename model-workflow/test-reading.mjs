/* Local studio writing review, blind copy and vote tally. No personal history or paid writer. */
import {readFile} from 'node:fs/promises'
import {spawn} from 'node:child_process'
import {once} from 'node:events'
import assert from 'node:assert/strict'
import checker from './check-word.cjs'
const child=spawn(process.argv[2],['-u','-c',`from model import center, studio
import tempfile, json
tm=tempfile.TemporaryDirectory()
center.OUT=center.Path(tm.name)
center.bailian.KEY=None
center.local_writer.available=lambda:False
for i in range(7):
    uid=("%032x" % (i+1))
    root=center.OUT/uid
    root.mkdir()
    f=dict(name="社团乐器体验",account="新社团",mode="预告",date="下周" if i==0 else "周四",detail="编辑用内部资料")
    copy=dict(title="来听钢琴",body="往期活动试稿，请勿据此报名。\\n\\n一起试试第"+str(max(2,i))+"种方法。\\n\\n**报名** 现场登记。",summary="内部摘要")
    info=dict(id=uid,facts=f,copy=copy,available=["article"],warnings=[],palette={},provider="测试版本"+str(i))
    for name,d in [("project",info),("审核",dict(response_hash=studio.checksum(copy),errors=[])),("稿件",copy)]:
        (root/(name+".json")).write_text(json.dumps(d),encoding="utf8")
    (root/"图文预览.html").write_text("<p>演示预览</p>", encoding="utf8")
http=center.ThreadingHTTPServer(('127.0.0.1',0),center.Handler)
print(http.server_port)
http.serve_forever()`],{stdio:['ignore','pipe','inherit']})
let browser
try{
 const [port]=await once(child.stdout,'data')
 browser=await checker.browserEngine().launch({channel:'msedge'})
 const base='http://127.0.0.1:'+port.toString().trim()
 const ctx=await browser.newContext({viewport:{width:1180,height:840},acceptDownloads:true})
 ctx.setDefaultTimeout(7000)
 const issues=[]
 ctx.on('page',p=>p.on('pageerror',e=>issues.push(e.message)))
 ctx.on('request',r=>{if(/^https?:/.test(r.url())&&!r.url().startsWith(base+'/'))issues.push('unexpected external request')})
 const p=await ctx.newPage()
 await p.goto(base+'/#preview')
 await p.waitForSelector('#history option:nth-child(7)',{state:'attached'})
 const edition=n=>n.toString(16).padStart(32,'0')
 await p.selectOption('#history',edition(1))
 assert(await p.locator('#readEditions').isHidden())
 await p.selectOption('#history',edition(7))
 await p.click('#readEditions summary')
 const boxes=p.locator('#editionList input')
 assert.equal(await boxes.count(),4)
 await p.waitForSelector('#readEditions[open] #editionList label')
 for(let i=0;i<3;i++){
   // The text label must toggle the actual choice. Settle layout after a
   // history change, including the sticky local status before clicking.
   const label=p.locator('#editionList label span').nth(i)
   await label.evaluate(x=>x.scrollIntoView({block:'center'}))
   await label.click()
   await p.waitForFunction(i=>document.querySelectorAll('#editionList input')[i].checked,i)
 }
 assert(await boxes.nth(3).isDisabled())
 await boxes.first().click()
 assert(!await boxes.first().isChecked())
 assert(await boxes.nth(3).isEnabled())
 await p.setViewportSize({width:360,height:830})
 assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
 const [main]=await Promise.all([ctx.waitForEvent('page'),p.click('#readPair')])
 await main.waitForSelector('#paper article')
 assert.equal(await main.locator('#paper article').count(),3)
 assert((await main.locator('#paper').innerText()).includes('测试版本'))
 const [d]=await Promise.all([p.waitForEvent('download'),p.click('#readBlind')])
 const blindText=await readFile(await d.path(),'utf8')
 assert.equal(d.suggestedFilename(),'组内盲读.html')
 for(const token of ['内部摘要','测试版本','编辑用内部资料',edition(7),'/out/','/reading/','http://127.0.0.1'])assert(!blindText.includes(token))
 const blind=await ctx.newPage()
 await blind.setContent(blindText)
 assert(await blind.locator('#countReview').isHidden())
 await blind.locator('#votes button').first().click()
 await blind.getByRole('button',{name:'信息 · 都想改'}).click()
 const note='喜欢第一句</p><img src=x>。'
 await blind.fill('#note',note)
 const [ballot]=await Promise.all([blind.waitForEvent('download'),blind.click('#download')])
 const response=JSON.parse(await readFile(await ballot.path(),'utf8'))
 assert.equal(response.blind,true)
 const file=x=>({name:'本轮反馈.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(x))})
 await main.click('#countReview summary')
 await main.setInputFiles('#files',[file(response),file(response),file({...response,ballot:'other',note:'另一条',picks:{正文:'none'}}),
  file({...response,group:'not-this'}),file({...response,picks:{bad:'wrong'}})])
 const view=main.locator('#readResults')
 await view.locator('table').waitFor()
 assert.match(await view.innerText(),/有效 2 份，重复 1 份，无法识别或不属于这组 2 份/)
 assert((await view.innerText()).includes(note))
 assert.equal(await view.locator('img').count(),0)
 assert.equal(await view.locator('tr').count(),5)
 assert.deepEqual(await view.locator('tr:last-child td').allTextContents(),['0 / 1','1 / 1','1 / 1'])
 for(const w of [320,390,430,700,1100]){
    await main.setViewportSize({width:w,height:810})
    assert(await main.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
 }
 await main.setInputFiles('#files',[file({...response,group:'wrong'})])
 await view.locator('table').waitFor({state:'detached'})
 assert((await view.innerText()).includes('有效 0 份'))
 assert.deepEqual(issues,[])
 console.log('Distinct versions, blind export, note escaping, duplicates and partial votes OK')
}finally{
 if(browser)await browser.close()
 child.kill()
}
