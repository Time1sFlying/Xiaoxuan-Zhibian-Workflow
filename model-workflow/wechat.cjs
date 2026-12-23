const fs = require('node:fs')
const path = require('node:path')
const assert = require('node:assert/strict')
const {chromium} = require(require.resolve('playwright', {paths:[__dirname,
  path.join(require('node:os').homedir(),'.cache/codex-runtimes/codex-primary-runtime/dependencies/node')]}))

function extract() {
  const text = sel => document.querySelector(sel)?.innerText.trim() || ''
  const root = document.querySelector('#js_content')
  const title = text('#activity-name') || text('.rich_media_title')
  if (!root || !title || !root.getClientRects().length) return null
  const body = root.innerText.trim()
  const images = Array.from(root.querySelectorAll('img'), img => img.dataset.src || img.currentSrc || img.src)
    .filter(src => /^https?:\/\//.test(src))
  if (!body && !images.length) return null
  return {title,account:text('#js_name') || text('#profileBt'),date:text('#publish_time'),
    body,images,html:root.outerHTML}
}

async function main(){
  const test = process.argv[2] === '--test'
  const list = path.join(__dirname,'private','链接.txt')
  const urls = test ? [] : process.argv.length > 2 ? process.argv.slice(2) :
    fs.readFileSync(list,'utf8').split(/\s+/).filter(Boolean)
  if (!test && !urls.length) throw Error('请在 private/链接.txt 中填写微信文章链接')
  for (const link of urls) {
    const u = new URL(link)
    if (u.origin !== 'https://mp.weixin.qq.com' || !/^\/s(\/|$)/.test(u.pathname) || u.username || u.password)
      throw Error('仅接受 https://mp.weixin.qq.com/s 开头的文章链接')
  }
  const browser = await chromium.launch({channel:'chrome',headless:test})
  try {
    const page = await browser.newPage({viewport:null})
    if(test){
      await page.setContent('<h2>环境异常</h2><p>请完成验证</p>')
      assert.equal(await page.evaluate(extract),null)
      await page.setContent('<h1 id="activity-name">测试</h1><span id="js_name">样例号</span><span id="publish_time">昨天</span><div id="js_content"><p style="color:red">活动回顾</p><img data-src="https://example.org/a.jpg"></div>')
      const data = await page.evaluate(extract)
      assert.deepEqual([data.title,data.account,data.date,data.body,...data.images],['测试','样例号','昨天','活动回顾','https://example.org/a.jpg'])
      assert.match(data.html,/color:red/)
      console.log('离线样例通过')
      return
    }
    for(const url of new Set(urls)){
      console.log('正在打开文章，如遇验证请在 Chrome 中手动完成。最多等待 5 分钟。')
      try {
        await page.goto(url,{waitUntil:'domcontentloaded',timeout:45000})
        await page.waitForFunction(() => {
          const root = document.querySelector('#js_content')
          return location.origin === 'https://mp.weixin.qq.com' &&
            root?.getClientRects().length && (root.innerText.trim() || root.querySelector('img')) &&
            document.querySelector('#activity-name,.rich_media_title')?.innerText.trim()
        },null,{timeout:300000,polling:700})
        await page.waitForTimeout(1500)
        if(new URL(page.url()).origin!=='https://mp.weixin.qq.com') throw Error('已离开微信页面')
        const data=await page.evaluate(extract)
        if(!data) throw Error('未找到可见正文')
        const folder=path.join(__dirname,'private','推文',Date.now()+'-'+data.title.replace(/[\\/:*?"<>|\s]/g,'_').slice(0,50))
        fs.mkdirSync(folder,{recursive:true})
        const {html,...record}=data
        fs.writeFileSync(path.join(folder,'文章.json'),JSON.stringify({...record,url},null,2))
        fs.writeFileSync(path.join(folder,'正文.txt'),[data.title,data.account,data.date,data.body].join('\n'))
        fs.writeFileSync(path.join(folder,'正文.html.txt'),html)
        console.log('已保存',folder,'正文字符',data.body.length,'图片链接',data.images.length)
      } catch(e){
        console.error('本篇未完成',e.message.split('\n')[0])
        process.exitCode=1
        if(page.isClosed() || e.name==='TimeoutError') break
      }
    }
  } finally {await browser.close()}
}
main().catch(e=>{console.error(e.message);process.exitCode=1})
