// Render exported SVG without scripts, remote fonts, or external resources.
const fs=require('node:fs'), path=require('node:path')
const sharp=require(require.resolve('sharp',{paths:[__dirname,
  path.join(require('node:os').homedir(),'.cache/codex-runtimes/codex-primary-runtime/dependencies/node')]}))
;(async()=>{
  for (const input of process.argv.slice(2)){
    const file=path.resolve(input)
    const bytes=fs.readFileSync(file)
    const info=await sharp(bytes).png().toFile(file.replace(/\.svg$/i,'.png'))
    console.log(path.basename(file),info.width,info.height)
  }
  const sources=process.argv.slice(2)
  const square=sources.find(f=>path.basename(f)==='方封面.svg')
  const wide=sources.find(f=>path.basename(f)==='横封面.svg')
  if(square && wide){
    const right=await sharp(square).resize(1000,1000).png().toBuffer()
    const left=await sharp(wide).png().toBuffer()
    await sharp({create:{width:3350,height:1000,channels:4,background:'white'}})
      .composite([{input:left,top:0,left:0},{input:right,top:0,left:2350}])
      .png().toFile(path.join(path.dirname(square),'双图封面.png'))
  }
})().catch(e=>{console.error(e.message);process.exitCode=1})
