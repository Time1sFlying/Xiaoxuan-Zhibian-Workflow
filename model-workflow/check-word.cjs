// Batch-check local DOCX files with exactly the same reader and rules as the preview.
// The headless browser only opens the bundled template. No user HTML is executed.
const fs = require('node:fs')
const path = require('node:path')
const {pathToFileURL} = require('node:url')

const reader = pathToFileURL(path.join(__dirname, 'model', 'word_preview.html')).href

function browserEngine() {
  // Resolve the project install first. Reuse the same optional local runtime as sharp.
  const paths=[path.join(__dirname,'model'),
    path.join(require('node:os').homedir(),'.cache/codex-runtimes/codex-primary-runtime/dependencies/node')]
  return require(require.resolve('playwright-core',{paths})).chromium
}

function expand(inputs) {
  const files = new Set()
  for (const input of inputs) {
    if (fs.statSync(input).isDirectory()) {
      for (const entry of fs.readdirSync(input, {withFileTypes:true})) {
        if (entry.isFile() && !entry.name.startsWith('~$') && /\.docx$/i.test(entry.name)) {
          files.add(path.resolve(input, entry.name))
        }
      }
    } else if (/\.docx$/i.test(input) && fs.statSync(input).isFile()) {
      files.add(path.resolve(input))
    } else throw Error('请选择本地 .docx 文件或其所在目录')
  }
  if (!files.size) throw Error('未找到 Word 文件。目录只检查第一层。')
  return Array.from(files)
}

async function inspectWord(context, file, afterRead) {
  const page = await context.newPage()
  try {
    page.setDefaultTimeout(20000)
    await page.goto(reader)
    await page.locator('#picker').setInputFiles(file)
    await page.waitForSelector('#article:not([hidden]),#result.error', {state:'attached'})
    const result = await page.evaluate(async () => {
      if (document.querySelector('#article').hidden) throw Error(document.querySelector('#result').textContent)
      await document.fonts.ready
      const rows = [...document.querySelector('#article').children]
      return {
        images: rows.filter(el => el.tagName === 'FIGURE').length,
        widths: measureWidths(null,true).map(({w,height,time,signup,issues}) => ({
          width:w, height, time:time==='—'?null:time, signup:signup==='—'?null:signup,
          issues:issues.map(({i,kind}) => ({block:i+1,kind}))
        }))
      }
    })
    // Keep the original five-width comparison interface stable. Real phone presets
    // are extra observations and never silently change the legacy width list.
    const deviceWidths=result.widths.filter(r=>[353,414].includes(r.width))
    if(deviceWidths.length){
      result.widths=result.widths.filter(r=>![353,414].includes(r.width))
      result.deviceWidths=deviceWidths
    }
    if (afterRead) await afterRead(page, result)
    return result
  } finally {
    await page.close()
  }
}

async function main(args) {
  if (!args.length || args.includes('--help')) {
    console.log('node check-word.cjs [--json] 文件.docx [目录 ...]\n离线检查五档宽度，秀米排版稿另测 353 和 414。目录不递归。需要 playwright-core 和 Edge。')
    return
  }
  const files = expand(args.filter(arg => arg !== '--json'))
  const chromium = browserEngine()
  const browser = await chromium.launch({channel:'msedge',headless:true})
  const results=[]
  try {
    const context = await browser.newContext({offline:true,viewport:{width:1480,height:920}})
    for (const file of files) {
      const label=path.join(path.basename(path.dirname(file)),path.basename(file))
      try {
        const result=await inspectWord(context,file)
        results.push({file:label,...result})
        if (!args.includes('--json')) {
          console.log(label+' · '+result.images+' 图')
          for(const r of result.widths.concat(result.deviceWidths||[]).sort((a,b)=>a.width-b.width)) {
            const notes=r.issues.map(i=>'第 '+i.block+' 块'+i.kind).join('、')
            console.log('  '+r.width+' px　全文 '+r.height+'　时间 '+(r.time??'—')+
              '　报名 '+(r.signup??'—')+'　'+(notes||'未发现换行或溢出问题'))
          }
        }
      } catch (err) {
        const error=err.message.split('\n')[0].replace(/^page\.evaluate: Error: /,'')
        results.push({file:label,error})
        if (!args.includes('--json')) console.error(label+' · '+error)
        process.exitCode=1
      }
    }
  } finally {
    await browser.close()
  }
  if (args.includes('--json')) console.log(JSON.stringify(results,null,2))
}

if (require.main === module) main(process.argv.slice(2)).catch(err=>{
  console.error(err.code==='MODULE_NOT_FOUND' ? '批量试排需要 playwright-core。单篇检查可直接打开离线试排工具。' : err.message)
  process.exitCode=1
})
module.exports={expand,inspectWord,browserEngine}
