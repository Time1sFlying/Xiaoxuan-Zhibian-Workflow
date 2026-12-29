// Compare two real Word exports offline. Only the bundled reader runs in Edge.
// Do not navigate to HTML supplied alongside a document, or attach to a signed-in profile.
const fs = require('node:fs')
const path = require('node:path')
const os = require('node:os')
const {inspectWord, browserEngine} = require('./check-word.cjs')
const template = path.join(__dirname,'model','word_compare.html')
const models = path.join(__dirname,'model')
const runtime = path.join(os.homedir(),'.cache/codex-runtimes/codex-primary-runtime/dependencies/node')
const maximum = 24*1024*1024
const label = '秀米带图稿.docx'

function input(item) {
  const root = path.resolve(item)
  const pack = fs.statSync(root).isDirectory()
  const file = pack ? path.join(root,label) : root
  if (path.extname(file).toLowerCase()!=='.docx' || !fs.statSync(file).isFile()) throw Error('请选择 Word 文件或含秀米带图稿的目录')
  if (fs.statSync(file).size > maximum) throw Error('对照稿请使用 24 MB 以内的 Word 文件')
  return {file, pack:pack ? root : null}
}

function readReport(folder) {
  if(!folder)return {}
  const file=path.join(folder,'审核.json')
  if(!fs.existsSync(file)||fs.statSync(file).size>2*1024*1024)return {}
  const report=JSON.parse(fs.readFileSync(file,'utf8'))
  const by=report?.paragraph_sources
  const parts=by && typeof by==='object' ? Object.entries(by)
    .filter(([k,v])=>typeof v==='string'&&k.length<18&&v.length<62) : []
  const notes=[]
  const flow=report?.guidance
  if(flow?.schema==='sqtp.guidance.v1'){
    const compact=x=>typeof x==='string'?x.slice(0,150):''
    const count=n=>Number.isInteger(n)&&n>=0?n:0
    const labels={column:'左图右竖题',spread:'完整横图与日程',gallery:'作品图录',original:'原版式'}
    if(compact(flow.purpose))notes.push('编辑判断　'+compact(flow.purpose))
    if(Array.isArray(flow.order))notes.push('推文顺序　'+flow.order.slice(0,24).map(compact).join(' → '))
    if(Object.hasOwn(labels,flow.actual_layout))notes.push('海报构图　'+labels[flow.actual_layout])
    const steps=Array.isArray(flow.stages)?flow.stages:[]
    const size=k=>steps.reduce((n,s)=>n+(Array.isArray(s?.[k])?s[k].length:0),0)
    notes.push('文字请求　写稿 '+count(flow.draft_calls)+' 次，编排与返修 '+count(flow.calls)+' 次')
    if(steps.length)notes.push('编排结果　模型改动 '+size('changed')+' 项，返修通过 '+size('repaired')+' 项，程序补齐 '+size('local')+' 项')
    if(flow.interrupted||flow.skipped)notes.push('编排未完整执行，请查看该稿的审核记录。')
    if(Array.isArray(flow.issues)&&flow.issues.length)notes.push('导出检查有 '+flow.issues.length+' 项提醒，请查看审核记录。')
  }
  return {provider:String(report?.provider||'').slice(0,60),parts,notes,artSource:String(report?.art_source||'').slice(0,90)}
}

async function artPreviews(folder) {
  if(!folder)return {}
  let sharp
  try {sharp=require(require.resolve('sharp',{paths:[models,runtime]}))}
  catch (err) {if(err.code==='MODULE_NOT_FOUND')return {};throw err}
  const output={}
  for (const [key,name,width] of [['poster','海报',930],['wide','横封面',1200],
       ['square','方封面',775],['safe','秀米居中裁切封面',1200]]) {
    const file=path.join(folder,'海报与封面',name+'.png')
    if(!fs.existsSync(file)||fs.statSync(file).size>maximum)continue
    const raw=fs.readFileSync(file)
    if(!raw.subarray(0,8).equals(Buffer.from('89504e470d0a1a0a','hex')))continue
    const small=await sharp(raw,{limitInputPixels:32e6}).resize({width,withoutEnlargement:true}).jpeg({quality:92}).toBuffer()
    output[key]='data:image/jpeg;base64,'+small.toString('base64')
  }
  return output
}

async function capture(context, item, save) {
  const {file,pack}=input(item)
  const output={...readReport(pack), pictures:await artPreviews(pack),
    doc:fs.readFileSync(file).toString('base64'), screens:{}}
  const stats=await inspectWord(context,file,async (page,metrics)=>{
    const article=page.locator('#article')
    if(metrics.widths.some(({height})=>height>24000))throw Error('稿件过长，请分篇试排')
    await article.locator('img').evaluateAll(list=>Promise.all(list.map(pic=>pic.decode())))
    const content=await article.evaluate(el=>({
      title:el.querySelector('h1')?.textContent||'图文对照',
      text:[...el.children].map(p=>p.textContent.trim()).filter(Boolean).join('\n\n'),
      historical:el.textContent.includes('往期活动')||el.textContent.includes('历史活动')
    }))
    Object.assign(output,content)
    for(const row of metrics.widths){
      const width=row.width
      await page.locator('#widths button').filter({hasText:String(width)}).click()
      await page.waitForFunction(w=>document.querySelector('#article').offsetWidth===w,width)
      await page.mouse.move(0,0)
      await article.evaluate(el=>{
        // A half-pixel origin makes an odd-width screenshot one pixel too wide.
        el.style.position='relative'
        el.style.left='0px'
        const x=el.getBoundingClientRect().x
        el.style.left=(Math.round(x)-x)+'px'
      })
      const png=await article.screenshot({animations:'disabled'})
      if(png.readUInt32BE(16)!==width)throw Error('阅读截图宽度不符')
      output.screens[width]={...row,src:'data:image/png;base64,'+png.toString('base64')}
      if(save)save(row,png)
    }
  })
  output.images=stats.images
  return output
}

async function compare(previous,current,dest) {
  if(path.extname(dest).toLowerCase()!=='.html'||fs.existsSync(dest))throw Error('请使用一个未占用的 .html 输出路径')
  const browser=await browserEngine().launch({channel:'msedge',headless:true})
  const both=[]
  try {
    const context=await browser.newContext({offline:true,viewport:{width:1440,height:2350}})
    for(const file of [previous,current])both.push(await capture(context,file))
  } finally {await browser.close()}
  const page=fs.readFileSync(template,'utf8')
  const payload=JSON.stringify(both).replaceAll('<','\\u003c').replaceAll('>','\\u003e').replaceAll('&','\\u0026')
  const html=page.replace('{{VERSIONS}}',()=>payload)
  fs.mkdirSync(path.dirname(dest),{recursive:true})
  fs.writeFileSync(dest,html,{flag:'wx'})
  return both.map(v=>({title:v.title,author:v.provider,images:v.images,
    widths:Object.values(v.screens).map(({src,...metrics})=>metrics)}))
}

if(require.main===module){
  const args=process.argv.slice(2)
  if(args.length!==3||args.includes('--help')){
    console.log('node compare-word.cjs 旧稿目录 新稿目录 两版对照.html\n可直接指定两个 .docx 文件。导出目录会附带海报、封面缩略图和写作来源。页面内含两份原稿，仅交给有权查看的人。')
    if(!args.includes('--help'))process.exitCode=1
  }else compare(...args).then(items=>console.log(JSON.stringify(items,null,2))).catch(err=>{
    console.error(err.message.split('\n')[0])
    process.exitCode=1
  })
}
module.exports={compare,capture,input}
