// Compare a user-provided white-background phone PNG with our bundled DOCX
// reader. No OCR, network, installed extensions or personal browser profile.
const fs = require('node:fs')
const path = require('node:path')
const {inspectWord,browserEngine} = require('./check-word.cjs')

function checkFile(file,suffix,limit) {
  const info=fs.statSync(file)
  if(!info.isFile() || path.extname(file).toLowerCase()!==suffix || info.size>limit*1024*1024)
    throw Error('请提供不超过 '+limit+' MB 的 '+suffix+' 文件')
}
function pngSize(png){
  if(png.length<24 || png.subarray(0,8).toString('hex')!=='89504e470d0a1a0a' ||
     png.subarray(12,16).toString()!=='IHDR') throw Error('只支持 PNG 截图')
  const width=png.readUInt32BE(16),height=png.readUInt32BE(20)
  if(width<100||height<60||width>4096||width*height>18e6) throw Error('请截取手机正文区域，保留白边并避免超长截图')
  return {width,height}
}

// Consecutive ink rows are a visible band. A band can be a line of type,
// photo or decoration. Do not infer content, fonts, or alignment labels.
async function bands(page,png) {
  const size=pngSize(png)
  const rows=await page.evaluate(async base64=>{
    const blob=new Blob([Uint8Array.from(atob(base64),c=>c.charCodeAt(0))],{type:'image/png'})
    const image=await createImageBitmap(blob)
    const w=image.width,h=image.height,c=document.createElement('canvas')
    c.width=w;c.height=h
    const ctx=c.getContext('2d')
    ctx.fillStyle='#fff';ctx.fillRect(0,0,w,h);ctx.drawImage(image,0,0);image.close()
    const pixels=ctx.getImageData(0,0,w,h).data
    const result=[]
    for(let y=0;y<h;y++){
      let left=w,right=0,count=0
      for(let x=8;x<w-8;x++){
        const i=(y*w+x)*4
        if(Math.min(pixels[i],pixels[i+1],pixels[i+2])<224){
          left=Math.min(left,x);right=x;count++
        }
      }
      if(count<4)continue
      const last=result.at(-1)
      if(!last||y-last.end>3)result.push({y,end:y,left,right})
      else {last.end=y;last.left=Math.min(last.left,left);last.right=Math.max(last.right,right)}
    }
    return result.filter(b=>b.end>b.y && b.y>0 && b.end<h-1)
      .map(b=>({y:b.y,height:b.end-b.y+1,width:b.right-b.left+1}))
  },png.toString('base64'))
  return {...size,rows}
}

function compare(sample,reference,skip=0,offset=0) {
  const a=sample.rows.slice(skip),b=reference.rows.slice(offset)
  const n=Math.min(a.length,b.length)
  if(n<2)throw Error('可比区域不足。请核对截图范围和跳过的行数。')
  const rows=Array.from({length:n},(_,i)=>{
    const actual=a[i].y-a[0].y, local=b[i].y-b[0].y
    return {band:i+1,actual,local,deltaTop:local-actual,
            deltaWidth:b[i].width-a[i].width,deltaHeight:b[i].height-a[i].height}
  })
  return {visible:n,unpaired:Math.max(0,a.length-n),
          maxTopError:Math.max(...rows.map(r=>Math.abs(r.deltaTop))),
          maxWidthError:Math.max(...rows.map(r=>Math.abs(r.deltaWidth))),rows}
}

async function measure(page,png,{width,skip,offset}) {
  await page.addStyleTag({content:'body>header{visibility:hidden!important}'})
  await page.evaluate(async w=>{
    document.documentElement.style.setProperty('--width',w+'px')
    changeFormat([15,1.6,2,8,10])
    await document.fonts.ready
    await Promise.all([...document.querySelectorAll('#article img')].map(i=>i.decode()))
  },width)
  const article=page.locator('#article')
  const box=await article.boundingBox()
  const scale=await page.evaluate(()=>devicePixelRatio)
  if(!box||Math.round(box.width)!==width || box.width*box.height*scale*scale>18e6)
    throw Error('正文过长或栏宽与指定值不符，请用短稿或较低倍率校准')
  const sample=await bands(page,png)
  const reference=await bands(page,await article.screenshot())
  return {width,scale,skip,offset,format:[15,1.6,2,8,10],
          note:'按首个匹配区对齐，单位为截图像素。白底墨迹区域按顺序匹配，换行或漏图会错位。请结合原图复核，不能推断样式保留率。',
          ...compare(sample,reference,skip,offset)}
}

// Share the exact local reader algorithm including partial shots and the
// confidence fallback. The older positional interface uses raw image pixels.
async function locate(page,png,width=415){
  pngSize(png)
  if(!Number.isInteger(width)||width<320||width>480)throw Error('正文阅读宽度必须在 320 到 480 之间')
  await page.click('#screenOpen')
  try{
    await page.fill('#sxWidth',String(width))
    await page.locator('#sxWidth').blur()
    await page.setInputFiles('#sxFile',{name:'screen.png',mimeType:'image/png',buffer:png})
    await page.waitForFunction(()=>!document.querySelector('#sxResult').hidden||
        document.querySelector('#sxStatus').dataset.warn==='true')
    if(await page.locator('#sxResult').isHidden())throw Error(await page.textContent('#sxStatus'))
    await page.click('#sxTry')
    await page.waitForFunction(()=>!document.querySelector('#sxTry').disabled&&
        document.querySelector('#sxSuggest').textContent.length>0)
    const [file]=await Promise.all([page.waitForEvent('download'),page.click('#sxSave')])
    try {
      const report=JSON.parse(fs.readFileSync(await file.path(),'utf8'))
      if(report.alignment!=='suggested')throw Error('未能可靠定位，打开离线试读并手动对准截图起点。')
      return report
    } finally { await file.delete() }
  } finally { await page.click('#sxClose') }
}

async function main(args){
  if(!args.length||args.includes('--help')){
    console.log('node compare-screen.cjs --auto 带图稿.docx 片段.png [阅读宽度 415]  自动定位并试算三档，单位为阅读像素')
    console.log('以下手动命令的结果单位为原图像素')
    console.log('node compare-screen.cjs 带图稿.docx 正文.png [栏宽 414] [倍率 2] [跳过截图顶部区域数 0] [跳过预估顶部区域数 0]')
    return
  }
  const auto=args[0]==='--auto'
  if(auto)args=args.slice(1)
  const [word,screen,w=auto?415:414,d=2,s=0,o=0]=args
  const [width,scale,skip,offset]=[w,d,s,o].map(Number)
  if(args.length<2||args.length>(auto?3:6)||![width,scale,skip,offset].every(Number.isInteger)||
     width<320||width>480||scale<1||scale>3||Math.min(skip,offset)<0)throw Error('请核对参数，运行 --help 查看用法')
  checkFile(word,'.docx',50);checkFile(screen,'.png',16)
  const png=fs.readFileSync(screen)
  pngSize(png)
  const browser=await browserEngine().launch({channel:'msedge',headless:true})
  try {
    const context=await browser.newContext({offline:true,viewport:{width:1500,height:980},deviceScaleFactor:scale})
    await inspectWord(context,word,async page=>{
      const report=auto?await locate(page,png,width):await measure(page,png,{width,skip,offset})
      console.log(JSON.stringify(report,null,2))
    })
  } finally {await browser.close()}
}
if(require.main===module)main(process.argv.slice(2)).catch(e=>{console.error(e.message);process.exitCode=1})
module.exports={compare,measure,pngSize,locate}
