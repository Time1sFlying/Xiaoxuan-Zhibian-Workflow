// Only these invented examples have preconfirmed facts. Never auto-approve an imported plan.
import {createClient,packRef} from '/team/client.mjs'
const api=createClient()
const $=id=>document.getElementById(id)
const fixtures={
  预告:{name:'暗房试印体验',account:'远星摄影社',date:'4月19日 14:00—15:30',place:'松影楼暗房',
    signup:'请在社团群里填写报名表。',detail:'同学们把底片放在相纸上，看照片慢慢显影。\n相机由社团提供，不用自己带。'},
  回顾:{name:'影子散步',account:'远星摄影社',date:'4月20日',place:'东侧回廊',
    detail:'十六位同学在回廊集合，沿着长廊找能接在一起的两道影子。\n一组拍下了树影和自行车把拼出的鹿角。\n大家围坐在台阶上，把各自拍到的照片放在一起看。'},
  通知:{name:'暗房开放时间调整',account:'远星摄影社',date:'4月21日 16:00—17:00',place:'松影楼暗房',
    detail:'原定于4月21日14:00开始的试印调整至当日16:00，地点不变。请已登记的同学按新时间到场。'}
}
let packs=[],job
function select(){
  const pack=packs[$('packs').selectedIndex]
  job={facts:{...fixtures[pack.mode],mode:pack.mode,demo:true,confirmed:true},source:'rules',stylePack:packRef(pack)}
  $('payload').textContent=JSON.stringify(job,null,2)
  $('art').hidden=!pack.images.hero
  if(pack.images.hero)$('art').src=api.assetURL(pack.images.hero)
  $('kind').textContent=pack.mode+'　·　'+pack.id
  $('meta').textContent=pack.reader.size+' px 正文，'+pack.reader.creditSize+' px 署名，'+(pack.images.hero?'指定主图':'按活动选图')
  $('state').textContent='试读只返回数据。确认格式后可以另行导出。'
  $('try').disabled=false
  $('export').disabled=$('details').hidden=true
  $('text').textContent=''
  $('files').replaceChildren()
}
async function run(save){
  $('try').disabled=$('packs').disabled=$('export').disabled=true
  $('state').textContent=save?'正在排版并检查文件…':'正在试读…'
  $('files').replaceChildren()
  $('details').hidden=true
  $('text').textContent=''
  try{
    const out=save?await api.exportDraft(job):await api.preview(job)
    $('details').hidden=false
    // Export results can contain the original working notes. Keep the developer
    // display limited to a few fields instead of logging the whole project.
    const {schema,state,stylePack,available,errors,warnings,copy}=out
    $('response').textContent=JSON.stringify({schema,state,stylePack,available,errors,warnings,copy},null,2)
    $('state').textContent=out.state+' · '+(out.errors?.[0]||out.warnings?.[0]||'仅供联调')
    if(out.copy){
      const heading=document.createElement('h3')
      heading.textContent=out.copy.title
      $('text').append(heading)
      for(const line of out.copy.body.split(/\n+/)){
        const p=document.createElement(line.startsWith('## ')?'h4':'p')
        p.textContent=line.replace(/\*\*|^## /gm,'')
        $('text').append(p)
      }
    }
    $('export').disabled=out.state!=='ready'
    const links={styled:'排版 Word',lite:'轻量 Word',word:'原版 Word',proof:'导入预览',phone:'手机试读',poster:'海报'}
    for(const key of out.available||[]){
      if(!Object.hasOwn(links,key))continue
      const a=document.createElement('a')
      a.href=api.fileURL(out,key);a.textContent=links[key]
      if(!['proof','phone'].includes(key))a.download=links[key]+(key==='poster'?'.png':'.docx')
      $('files').append(a)
    }
  }catch(e){$('state').textContent=e.message}
  finally{$('try').disabled=$('packs').disabled=false}
}
try{
  const book=await api.catalog()
  if(book.schema!=='sqtp.team.v1'||!book.packs.length)throw Error('请检查版本和已安装的风格包。')
  packs=book.packs
  for(const p of packs)$('packs').add(new Option(p.name,p.id))
  if(packs.some(x=>x.id==='darkroom'))$('packs').value='darkroom'
  $('packs').disabled=false
  $('packs').onchange=select
  $('try').onclick=()=>run(false)
  $('export').onclick=()=>run(true)
  select()
  if(book.issues.length)$('state').textContent='有风格包未通过检查，请运行 python3 -m model.team_styles。'
}catch(e){$('state').textContent=e.message}
