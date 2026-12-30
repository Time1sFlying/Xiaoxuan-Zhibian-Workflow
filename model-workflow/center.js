const $=id=>document.getElementById(id)
const fields=['name','account','date','place','signup','detail']
const store=JSON.parse(localStorage.studioHistory||'[]')
let theme='auto', image='', current, busy=false
function message(s){$('message').hidden=!s;$('message').textContent=s}
async function run(action,status){
 if(busy)return
 busy=true;document.querySelector('main').inert=true;message(status)
 try{await action();message('')}catch(e){message(e.message)}
 finally{busy=false;document.querySelector('main').inert=false}
}
async function post(url,data){
 const r=await fetch(url,{method:'POST',body:data instanceof File?data:JSON.stringify(data)})
 const result=await r.json()
 if(!r.ok)throw Error(result.error||'本机服务异常')
 return result
}
function mode(){
 const on=$('mode').value==='预告'
 $('signupBox').hidden=!on;$('signup').required=false
}
$('mode').onchange=mode
function update(){
 const on=$('ai').checked
 $('state').textContent=on?'千问 Plus':'本地模板'
 $('hint').textContent=on?'提取时发送原文，生成时发送确认字段和风格要求。图片在本机处理，API 按量计费。':'仅按字段识别和模板排版。开启千问写作需配置百炼密钥。'
}
$('ai').onchange=update
function fill(data){
 for(const k of fields)$(k).value=data[k]||''
 $('confirm').checked=false
}
$('create').oninput=e=>{if(e.target.id!=='confirm')$('confirm').checked=false}
$('sample').onclick=()=>{
 $('mode').value='预告';mode()
 const s={account:'校园摄影社（示例）',name:'春日校园摄影漫步',date:'3月20日 14:00',place:'图书馆南门',signup:'社团群内报名',detail:'沿着校园小径观察春日光影，学习手机构图，在湖边交流拍摄作品。'}
 fill(s);$('source').value=fields.map((k,i)=>['活动名称','主办方','时间','地点','报名方式','活动内容'][i]+'：'+s[k]).join('\n')
 $('remove').click();$('style').value=''
}
$('doc').onchange=e=>run(async()=>{
 const f=e.target.files[0];if(!f)return
 const r=await post('/read/'+f.name.split('.').pop().toLowerCase(),f)
 if(!r.text.trim())throw Error('未识别到文字，请手动粘贴')
 $('source').value=r.text;fill({})
},'正在读取文件…')
$('extract').onclick=()=>{
 if($('ai').checked&&$('source').value.length>40000&&!confirm('材料较长，AI 只提取前 40000 字。继续提取并手动核对剩余内容？'))return
 return run(async()=>fill(await post('/extract',{text:$('source').value,ai:$('ai').checked})),'正在提取活动资料…')
}
$('remove').onclick=()=>{image='';$('photo').value='';$('pic').hidden=true;$('confirm').checked=false}
$('photo').onchange=e=>run(async()=>{
 const file=e.target.files[0];if(!file)return
 if(file.size>10000000||!['image/png','image/jpeg'].includes(file.type))throw Error('请使用 10 MB 以内 JPG 或 PNG')
 const reader=new FileReader()
 await new Promise((ok,no)=>{reader.onload=ok;reader.onerror=no;reader.readAsDataURL(file)})
 $('pic').querySelector('img').src=reader.result;image=reader.result.split(',')[1];$('pic').hidden=false
},'正在读取主视觉…')
function buttons(id,items,fn){
 for(const [key,text] of Object.entries(items)){
 const b=document.createElement('button');b.type='button';b.textContent=text
 if(id==='themes'&&key!=='auto'){const img=new Image();img.src='/themes/'+key+'.png';img.alt='';b.prepend(img)}
 b.onclick=()=>{for(const a of $(id).children)a.classList.toggle('active',a===b);fn(key,text)}
 $(id).append(b)
 }
}
buttons('themes',{auto:'✳  根据活动自动选款',garden:'花园手记',lake:'湖畔暮色',orbit:'星际轨道',festival:'缤纷庆典',radar:'雷达实验室',folio:'折页来信',pulse:'节拍现场'},k=>theme=k)
$('themes').firstChild.click()
buttons('tabs',{hero:'主视觉',poster:'海报',wide:'横封面',square:'方封面',double:'拼接封面'},(key,text)=>{
 $('art').src=$('saveArt').href='/out/'+current.id+'/'+key
 $('saveArt').download=text+'.png'
})
function show(){
 current=store[$('history').selectedIndex]
 $('empty').hidden=!!current;$('result').hidden=$('history').hidden=!current
 if(!current)return
 const root='/out/'+current.id+'/'
 const has=k=>!current.available||current.available.includes(k)
 for(const k of ['zip','word','md','report']){
   $(k).href=root+k
   $(k).hidden=k!=='zip'&&!has(k)
 }
 $('article').src=root+'article'
 $('title').textContent=current.copy.title;$('summary').textContent=current.copy.summary
 $('warnings').textContent=[...current.warnings,'请核对时间地点、图片授权和封面裁切。'].join('\n')
 const tabs=[...$('tabs').children]
 tabs.forEach((b,i)=>b.hidden=!has(['hero','poster','wide','square','double'][i]))
 const first=has('poster')?tabs[1]:tabs.find(b=>!b.hidden)
 $('art').hidden=$('saveArt').hidden=!first
 if(first)first.click()
}
function historyList(){
 $('history').replaceChildren(...store.map(x=>new Option(x.copy.title+'　·　'+x.provider+(x.painted?' + 千问绘图':'')+'　'+x.time,x.id)))
 show()
}
function clearReflow(){
 $('replaceHero').value=''
 $('retheme').value='keep'
 $('articleOnly').checked=false
}
$('history').onchange=()=>{clearReflow();show()}
$('reflow').onclick=()=>run(async()=>{
 const file=$('replaceHero').files[0]
 const request={id:current.id,theme:$('retheme').value,articleOnly:$('articleOnly').checked}
 if(file){
   if(file.size>10000000||!['image/png','image/jpeg'].includes(file.type))throw Error('请选择 10 MB 以内 JPG 或 PNG')
   const reader=new FileReader()
   await new Promise((ok,no)=>{reader.onload=ok;reader.onerror=no;reader.readAsDataURL(file)})
   request.image=reader.result.split(',')[1]
 }
 const item=await post('/reflow',request)
 save(item)
 $('title').scrollIntoView({block:'center'})
},'正在本机校验原稿并重新排版…')

function route(){
 const preview=location.hash==='#preview'
 $('create').hidden=preview;$('preview').hidden=!preview
 for(const a of document.querySelectorAll('nav a'))a.classList.toggle('active',a.hash===(preview?'#preview':'#create'))
 window.scrollTo(0,0)
}
window.onhashchange=route
$('edit').onclick=()=>{sessionStorage.reviewJob=JSON.stringify(current);location.href='index.html#edit'}
$('paint').onchange=()=>{
 const enabled=$('paint').checked
 $('localArt').hidden=enabled
 $('brief').hidden=!enabled
 $('confirm').checked=false
}
$('create').onsubmit=e=>{
 e.preventDefault()
 run(async()=>{
 const facts=Object.fromEntries([...fields,'mode'].map(k=>[k,$(k).value.trim()]))
 facts.confirmed=$('confirm').checked
 const result=await post('/generate',{ai:$('ai').checked,style:$('style').value,theme:$('paint').checked?'auto':theme,image:$('paint').checked?'':image,paint:$('paint').checked,direction:$('direction').value,facts})
 save(result)
 },$('paint').checked?'正在起草、核查并绘制主视觉，请勿重复提交…':'正在起草、核查并排版，请稍候…')
}
function save(x){
 clearReflow()
 x.time=new Date().toLocaleString()
 store.unshift(x);historyList();location.hash='preview';route()
 try{localStorage.studioHistory=JSON.stringify(store.slice(0,40))}catch{$('warnings').textContent+='\n浏览器空间不足，作品仍保存在本机输出目录。'}
}
historyList();route();update()
if(location.protocol==='file:')message('请双击同目录的 start.bat 启动创作中心。')
else fetch('/status').then(r=>r.json()).then(s=>{
 if(s.version!=='2.2'){
   message('此窗口仍连接旧后台，请运行新版 start.bat 并使用自动打开的页面。')
   $('submit').disabled=true
   return
 }
 $('version').textContent='v'+s.version
 fetch('/projects').then(r=>r.json()).then(items=>{
   const missing=items.filter(x=>!store.some(y=>y.id===x.id))
   if(missing.length){
     store.push(...missing)
     historyList()
   }
 }).catch(()=>{})

 $('paint').disabled=!s.paint;if(s.paint)$('paintHint').textContent='按活动内容生成配图，自动匹配版面颜色';$('ai').disabled=!s.ai;$('ai').checked=s.ai;update()})
if(sessionStorage.revised){const item=JSON.parse(sessionStorage.revised);sessionStorage.removeItem('revised');save(item)}
