// Optional offline check for Studio documents. Keep all decisions local to the
// bundled reader. Return candidate text split at existing phrase boundaries only.
const {browserEngine, inspectWord} = require('./check-word.cjs')
const path = require('node:path')

const trialInReader = require('./model/trial_in_reader.js')

async function main(files) {
  if(!files.length)throw Error('需要项目生成的 Word 路径')
  const browser=await browserEngine().launch({channel:'msedge',headless:true})
  const results=[]
  try {
    const context=await browser.newContext({offline:true,viewport:{width:1480,height:920}})
    for(const file of files) {
      const data=await inspectWord(context,path.resolve(file),async(page,data)=>{
        data.changes=await page.evaluate(trialInReader)
      })
      results.push(data)
    }
  } finally {await browser.close()}
  process.stdout.write(JSON.stringify(results))
}
if(require.main===module)main(process.argv.slice(2)).catch(e=>{
  console.error(e.message.split('\n')[0])
  process.exitCode=1
})
