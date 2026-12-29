/* The real form and HTTP server. A fixed offline writer, no MLX or cloud credentials. */
import {spawn} from 'node:child_process'
import {once} from 'node:events'
import assert from 'node:assert/strict'
import checker from './check-word.cjs'
const processCode=`from model import center
import tempfile
temp=tempfile.TemporaryDirectory()
center.OUT=center.Path(temp.name)
center.bailian.KEY=None
center.local_writer.available=lambda:True
center.local_writer.lines_ready=lambda:True
center.local_writer.question_ready=lambda:True
def read_question(prompt):
    assert '答复原文' in prompt and '不用自己带' in prompt and '凭确认邮件入场' not in prompt
    return {"question":"画纸要自己带吗？"}
center.local_writer.write_question=read_question
def choose_line(prompt):
    assert "候选原句" in prompt and "确认邮件" not in prompt and "备用钢夹" not in prompt
    return {"pick":next(int(s.split("）")[0]) for s in prompt.splitlines() if s.endswith("两片旧书页叠起来，刚好拼成一只小船。"))}
center.local_writer.write_opening=choose_line
center.local_writer.workshop_ready=lambda:True
def generate(prompt):
    if prompt.startswith("你在改大学社团的推文。"):
        return dict(title="和同桌交换书签",poster="去别的地方打卡",body=[])
    if "可提改句的编号" in prompt:
        return dict(title="和同桌交换书签",poster="凭报名表就能参加晚会",
                    body=[dict(id=1,text="你可以照纸样裁出书签。"),dict(id=3,text="确认全员合影。")])
    return {}
center.local_writer.write=generate
server=center.ThreadingHTTPServer(('127.0.0.1',0),center.Handler)
print(server.server_port)
server.serve_forever()`
const child=spawn(process.argv[2],['-u','-c',processCode],{stdio:['ignore','pipe','inherit']})
let browser
try{
 const [port]=await once(child.stdout,'data')
 const base='http://127.0.0.1:'+port.toString().trim()
 browser=await checker.browserEngine().launch({channel:'msedge'})
 const p=await browser.newPage({viewport:{width:1250,height:925}})
 p.setDefaultTimeout(18000)
 const errors=[],requests=[]
 p.on('pageerror',e=>errors.push(e.message))
 p.on('request',req=>{
   if(/^https?:/.test(req.url())&&!req.url().startsWith(base+'/'))errors.push('external')
   if(req.url()===base+'/generate')requests.push(JSON.parse(req.postData()))
 })
 const $=id=>p.locator('#'+id)
 await p.goto(base)
 await $('localWriter').waitFor()
 assert(await $('lineOption').isHidden())
 await $('guided').check()
 await $('lineOption').waitFor()
 assert(!await $('lineEditing').isChecked())
 assert(!await $('readerQuestion').isChecked())
 await $('readerQuestion').check()
 assert.match(await $('questionHint').textContent(),/提问微调版/)
 await $('lineEditing').check()
 assert(await $('shortOption').isVisible())
 assert.equal(await $('shortStrategy').inputValue(),'joint')
 await $('shortStrategy').selectOption('focus')
 await $('workshopLora').check()
 assert(await $('shortOption').isHidden())
 assert.equal(await $('shortStrategy').inputValue(),'joint')
 assert(!await $('lineEditing').isChecked())
 await $('lineEditing').check()
 assert(!await $('workshopLora').isChecked())
 await $('localWriter').uncheck()
 assert(await $('lineOption').isHidden())
 assert(!await $('lineEditing').isChecked())
 await $('localWriter').check()
 await $('lineEditing').check()
 await $('guided').uncheck()
 assert(!await $('lineEditing').isChecked())
 await $('guided').check()
 assert(!await $('readerQuestion').isChecked())
 await $('readerQuestion').check()
 await $('mode').selectOption('回顾')
 assert(await $('questionOption').isHidden())
 assert(!await $('readerQuestion').isChecked())
 assert(await $('workshopOption').isHidden())
 await $('mode').selectOption('预告')
 for(const [k,v] of Object.entries({name:'小小书签交换会',account:'青禾书社',date:'2030 年 3 月 10 日 14:00',place:'图书馆 101',
    detail:'参加者可根据纸样裁出书签。和同桌交换书签，读读背面的字。是否展示由本人决定，未经同意不拍照。',
    signup:'报名表在社团主页，凭确认邮件入场。'}))await $(k).fill(v)
 await $('layout').selectOption('letter')
 await $('lineEditing').check()
 for(const width of [320,375,414,830,1250]){
   await p.setViewportSize({width,height:920})
   const excess=await $('lineOption').evaluate(e=>Math.max(e.scrollWidth-e.clientWidth,e.getBoundingClientRect().right-innerWidth))
   assert(excess<=1,width+' '+excess)
 }
 await $('confirm').check()
 const [res]=await Promise.all([p.waitForResponse(base+'/generate'),$('submit').click()])
 const item=await res.json()
 assert(res.ok(),item.error)
 await $('reviewFlow').waitFor()
 await p.click('#reviewFlow summary')
 const shown=await $('reviewFlow').textContent()
 assert.match(shown,/采用了第 1 句/)
 assert.match(shown,/原句锁定或编号不符/)
 assert.match(shown,/保留本地写法/)
 assert.match(shown,/海报副句未采用/)
 assert(shown.includes(item.guidance.line_edit.caption_reasons.poster))
 assert(!shown.includes('凭报名表就能参加晚会'))
 assert.deepEqual(item.guidance.line_edit.adopted,[1])
 assert.equal(item.guidance.draft_calls,1)
 assert.equal(item.copy.title,'和同桌交换书签')
 assert.equal(item.copy.body.split('你可以照纸样裁出书签。').length,2)
 assert(item.copy.body.includes('未经同意不拍照。'))
 assert(!JSON.stringify(item).includes('全员合影'))
 assert.equal(requests.length,1)
 assert(requests.every(r=>r.guided&&r.lineEditing&&!r.ai&&!r.workshopLora&&r.localWriter))
 assert.deepEqual(item.guidance.line_edit.retained,['title'])
 assert.equal(requests[0].lineStrategy,'joint')
 await p.locator('nav a[href="#create"]').click()
 await $('shortStrategy').selectOption('focus')
 assert.match(await $('shortHint').textContent(),/正文也可以不改/)
 for(const width of [320,375,414,830,1250]){
   await p.setViewportSize({width,height:910})
   const extra=await $('shortOption').evaluate(e=>Math.max(e.scrollWidth-e.clientWidth,e.getBoundingClientRect().right-innerWidth))
   assert(extra<=1,width+' '+extra)
 }
 await $('confirm').check()
 const [resp]=await Promise.all([p.waitForResponse(base+'/generate'),$('submit').click()])
 const other=await resp.json()
 assert(resp.ok(),other.error)
 assert.equal(requests.length,2)
 assert.equal(requests[1].lineStrategy,'focus')
 assert.equal(other.guidance.draft_calls,1)
 assert.equal(other.guidance.line_edit.brief,'sqtp.line-focus.v4')
 assert.equal(other.guidance.line_edit.adopted.length,0)
 assert(!JSON.stringify(other).includes("去别的地方打卡"))
 await p.waitForFunction(()=>document.querySelector('#reviewFlow').textContent.includes('给写手的提示'))
 const trace=await $('reviewFlow').textContent()
 assert.match(trace,/标题沿用模型提案/)
 assert.match(trace,/海报副句由本地材料整理/)
 assert(requests.every(r=>!r.readerQuestion))
 await p.locator('nav a[href="#create"]').click()
 await $('lineEditing').uncheck()
 await $('detail').fill('挑一片落叶夹在书签里。画纸由社团提供，不用自己带。')
 await $('readerQuestion').check()
 for(const width of [320,375,414,830,1250]){
   await p.setViewportSize({width,height:910})
   const extra=await $('questionOption').evaluate(e=>Math.max(e.scrollWidth-e.clientWidth,e.getBoundingClientRect().right-innerWidth))
   assert(extra<=1,width+' '+extra)
 }
 await $('confirm').check()
 const [res3]=await Promise.all([p.waitForResponse(base+'/generate'),$('submit').click()])
 const third=await res3.json()
 assert(res3.ok(),third.error)
 const qa=third.guidance.reader_question
 assert(requests[2].readerQuestion)
 assert(qa.adopted,JSON.stringify(qa))
 assert.equal(qa.calls,1)
 assert.equal(qa.answer,'画纸由社团提供，不用自己带。')
 assert.match(third.copy.body,/画纸要自己带吗？\*\*\n\n画纸由社团提供/)
 await p.waitForFunction(()=>document.querySelector('#reviewFlow').textContent.includes('紧随其后的答复'))
 assert.match(await $('reviewFlow').textContent(),/画纸要自己带吗？/)
 await p.locator('nav a[href="#create"]').click()
 await $('readerQuestion').uncheck()
 await $('lineEditing').check()
 await $('shortStrategy').selectOption('scene')
 await $('detail').fill('两片旧书页叠起来，刚好拼成一只小船。每组把两枚书签放在一起，看看能不能拼出一只鸟。\n物料清单（内部）：备用钢夹两只。')
 for(const width of [320,375,414,830,1250]){
   await p.setViewportSize({width,height:910})
   const extra=await $('shortOption').evaluate(e=>Math.max(e.scrollWidth-e.clientWidth,e.getBoundingClientRect().right-innerWidth))
   assert(extra<=1,width+' '+extra)
 }
 await $('confirm').check()
 const [res4]=await Promise.all([p.waitForResponse(base+'/generate'),$('submit').click()])
 const fourth=await res4.json()
 assert(res4.ok(),fourth.error)
 assert.equal(requests[3].lineStrategy,'scene')
 assert.equal(fourth.guidance.scene_opening?.origin,'模型选句',JSON.stringify(fourth.guidance.scene_opening))
 assert.equal(fourth.guidance.draft_calls,1)
 assert.equal(fourth.guidance.calls,0)
 assert.equal(fourth.copy.summary,'两片旧书页叠起来，刚好拼成一只小船。')
 assert(!JSON.stringify(fourth.copy).includes('钢夹'))
 await p.waitForFunction(()=>document.querySelector('#reviewFlow').textContent.includes('现场摘要'))
 assert.match(await $('reviewFlow').textContent(),/模型选句/)
 assert.deepEqual(errors,[])
 console.log('三种短稿与读者提问表单通过，五档宽度、互斥开关、采纳记录、保护原句和海报退回均已核对')
}finally{
 await browser?.close()
 child.kill()
}
