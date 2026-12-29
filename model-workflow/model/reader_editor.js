/* Shared by the localhost editor and the portable reading proof. No network calls. */
'use strict'
const ReaderEditor=(()=>{
 const storageKey='sqtp.destinations.v1'
 function presets(catalog,id) {
   const s=Object.hasOwn(catalog.presets,id)&&catalog.presets[id]
   if(!s)throw Error('无法识别投稿规范')
   return Object.assign({preset:id,name:s.name},Object.fromEntries(catalog.fields.map(([k,,v])=>[k,v])),s.defaults||{},s.fixed)
 }
 function imageSrc(v) {
   if(typeof v!=='string'||v.length>2800000||!/^(iVBORw0KGgo|\/9j\/)[A-Za-z0-9+/]+=*$/.test(v))throw Error('请选择 2 MB 以内的 PNG 或 JPG 固定图')
   return 'data:image/'+(v.startsWith('/')?'jpeg':'png')+';base64,'+v
 }
 function normalize(catalog,raw){
   if(!raw||typeof raw!=='object'||Array.isArray(raw)||!Object.hasOwn(raw,'preset'))throw Error('请导入由本工具导出的投稿格式 JSON')
   const base=presets(catalog,raw.preset)
   if(Object.keys(raw).some(k=>!Object.hasOwn(base,k)&&!['headerImage','footerImage','reminders'].includes(k)))throw Error('发现未知字段，请核对格式文件')
   const P={...base,...raw}
   if(typeof P.name!=='string'||!/^[^<>\\/\x00-\x1f]{1,40}$/.test(P.name.trim()))throw Error('请填写 1 至 40 字的格式名称，不含斜线及尖括号')
   P.name=P.name.trim()
   for(const [k,label,,spec] of catalog.fields){
     const v=P[k]
     const ok=Array.isArray(spec)? Number.isFinite(v)&&v>=spec[0]&&v<=spec[1]&&Math.abs(Math.round(v/spec[2])*spec[2]-v)<1e-7:
       spec==='color'?typeof v==='string'&&/^#[0-9A-Fa-f]{6}$/.test(v):typeof v==='string'&&Object.hasOwn(spec,v)
     if(!ok)throw Error('请检查「'+label+'」的值')
     if(spec==='color')P[k]=v.toUpperCase()
   }
   if(Object.hasOwn(P,'reminders')){
     const s=P.reminders
     if(typeof s!=='string'||s.length>600||s.split('\n').length>12||/[\x00-\x09\x0b-\x1f]/.test(s))throw Error('其他核对要求限 12 行、600 字，请按行填写')
     P.reminders=s.split('\n').map(x=>x.trim()).filter(Boolean).join('\n')
     if(!P.reminders)delete P.reminders
   }
   for(const field of ['headerImage','footerImage'])if(Object.hasOwn(P,field))imageSrc(P[field])
   return P
 }
 function saved(catalog){
   let list
   try{list=JSON.parse(localStorage.getItem(storageKey)||'[]')}catch{return []}
   if(!Array.isArray(list))return []
   return list.flatMap(x=>{try{return [normalize(catalog,x)]}catch{return []}})
 }
 function saveBlob(blob,name){
   const a=document.createElement('a'),url=URL.createObjectURL(blob)
   a.href=url;a.download=name;document.body.append(a);a.click();a.remove()
   setTimeout(()=>URL.revokeObjectURL(url),5000)
 }
// Parse only explicit values in a short pasted passage. The passage is never
 // sent to a model, run as code, added to the document, or saved in the profile.
 function suggest(catalog,text){
   const values=new Map(),ambiguous=new Set(),notes=new Set()
   const labels=new Map(catalog.fields.map(([k,title])=>[k,title]))
   const add=(key,val,from)=>{
     try{normalize(catalog,{preset:'club',[key]:val})}
     catch{ambiguous.add(key);return}
     if(values.has(key)&&values.get(key).val!==val)ambiguous.add(key)
     values.set(key,{key,val,from,label:labels.get(key)})
   }
   let section='body'
   const normalized=text.normalize('NFKC').replace(/[*_\u200b]/g,'').replace(/(?:\r\n?|\n)+/g,'\n').replace(/rgb\s*\(?\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*\)?/gi,
     (s,r,g,b)=>[r,g,b].some(x=>+x>255)?s:'#'+[r,g,b].map(x=>Number(x).toString(16).padStart(2,'0')).join(''))
   for(const sentence of normalized.split(/[\n。;!?]/)){
     for(let part of sentence.split(/[,、]/)){
       part=part.replace(/\s+/g,'').trim()
       if(!part||part.length>180)continue
       if(/尾标|文末(?:信息|署名|落款)|署名|落款/.test(part))section='footer'
       if(/正文|纯文字|文段|同一类型文案/.test(part))section='body'
       const foot=section==='footer'
       const isCaption=/图注|图片说明/.test(part)
       const isHeading=/小标题|节标题/.test(part)
       if(/(?:不使用|不能使用|禁止使用|避免)半角标点|使用全角标点/.test(part))add('punctuation','yes',part)
       if(/示例|反例|不建议|比如|例如|或者|(?:不|勿)要用|不可|不能|至少|最多|大于|小于|不超过/.test(part))continue
       const interval=/\d\s*(?:[-~—–至到]|或)\s*\d/.test(part)
       const number=(key,regex)=>{
         const m=part.match(regex)
         if(!m)return
         if(interval||/pt|磅|厘米|毫米|em|%/i.test(part)){ambiguous.add(key);return}
         add(key,Number(m[1]),part)
       }
       const sizeKey=isHeading?'heading':isCaption?'caption':foot?'creditSize':'size'
       if(!/封面|分辨率|视频|海报/.test(part)){
         number(sizeKey,/(?:字号|字体大小|正文字体|正文|尾标|署名|落款|小标题|图注)(?:统一)?(?:为|是|用|设置为|设为|要求为|保持一致\(学园要求为|:)?(\d+(?:\.\d+)?)/)
       }
       if(!isHeading&&!isCaption){
         number(foot?'creditLeading':'leading',/行(?:间)?距(?:为|是|用|设为|:)?(\d+(?:\.\d+)?)/)
         number(foot?'creditTracking':'tracking',/字(?:间)?距(?:为|是|用|设为|:)?(\d+(?:\.\d+)?)/)
         if(!/上|下|段前|段后|图片/.test(part))number(foot?'creditInset':'inset',/(?:页边距|左右边距|边距)(?:为|是|用|各|均为|:)?(\d+(?:\.\d+)?)/)
         if(!foot)number('gap',/段(?:间)?距(?:为|是|用|设为|:)?(\d+(?:\.\d+)?)/)
         if(!/图|勿|不|禁止|标题/.test(part)){
           const match=part.match(/两端对齐|左对齐|右对齐|居中/)
           if(match)add(foot?'creditAlign':'alignment',{'两端对齐':'justify','左对齐':'left','右对齐':'right','居中':'center'}[match[0]],part)
         }
         if(/秀米默认字体/.test(part))add('font','default',part)
         if(/首行(?:缩进|空)(?:两个|两|二|2)(?:字|个字|字符)/.test(part))add('indent',2,part)
         const color=part.match(/#[0-9a-fA-F]{6}(?![0-9a-fA-F])/)
         if(color)add(foot?'creditColor':'color',color[0].toUpperCase(),part)
         else if(/灰色|浅灰/.test(part))notes.add('灰色未指定色号，请手动核对。')
       }
       const pic=part.match(/(?:图片|图)(前后|上下|前|后|上方|下方)/)
       if(pic&&/行/.test(part)){
         const count=part.match(/不(?:用|必|需)?(?:留|要|加|插入)?空行|无空行|(?:留|空|加|插入)(?:出)?([一二两零半012])(?:个)?(?:空)?行/)
         if(count){
           const n=count[1]?({一:1,二:2,两:2,零:0,半:.5})[count[1]]??Number(count[1]):0
           if(/[前上]/.test(pic[1]))add('before',n,part)
           if(/[后下]/.test(pic[1]))add('after',n,part)
         }
         else if(/空行/.test(part))notes.add('图片留白未写明行数，请手动选择。')
       }else if(/图.*(?:上下|前后).*空行/.test(part))notes.add('要求图片上下留白，未写行数，请手动选择。')
       if(/责任编辑.*(?:指导老师|指导教师)/.test(part))add('teacher','yes',part)
       if(/头尾图.*(?:统一|必须|使用)|(?:统一|必须).*头尾图/.test(part))add('requireEnds','yes',part)
       if(/^(?:图片|配图|摄影)丨/.test(part))add('photoLabel',part.split('丨')[0],part.split('丨')[0]+'丨')
       if(/^组织名称丨/.test(part))add('orgLabel','org','组织名称丨')
     }
   }
   for(const k of ambiguous){
     notes.add(labels.get(k)+'的数值、单位或范围需要手动核对。');values.delete(k)
   }
   return {fields:[...values.values()],notes:[...notes]}
 }
 function attachPaste(container,catalog,get,set){
   const box=document.createElement('details')
   box.className='re-paste'
   box.innerHTML='<summary>粘贴投稿要求</summary><p>粘贴正文、图片、尾标规范。只在本地识别明确的数值与规则，未选中的设置保持原样。</p>'+
      '<textarea rows="4" maxlength="12000" aria-label="投稿要求" placeholder="正文 15px，字距 1，行距 1.8。图片前后各空一行。尾标 12px，左对齐。"></textarea>'+
      '<button type="button" data-find>识别设置</button><div class="re-proposals"></div><button type="button" data-take hidden>应用勾选项</button>'
   container.querySelector('.re-sections').before(box)
   const area=box.querySelector('textarea'),results=box.querySelector('.re-proposals'),apply=box.querySelector('[data-take]')
   let proposals=[]
   area.oninput=()=>{results.replaceChildren();apply.hidden=true}
   function explain(s){const t=document.createElement('p');t.textContent=s;results.append(t)}
   box.querySelector('[data-find]').onclick=()=>{
     const {fields,notes}=suggest(catalog,area.value)
     results.replaceChildren();proposals=[]
     if(!fields.length)explain('没有找到明确的格式数值，可以展开下方各项手动填写。')
     for(const {key,val,from,label} of fields){
       const entry=document.createElement('label'),check=document.createElement('input'),text=document.createElement('span')
       check.type='checkbox';check.checked=true;check.dataset.proposed=key
       const [,,,limits,section]=catalog.fields.find(([k])=>k===key)
       const value=limits&&Object.hasOwn(limits,val)&&!Array.isArray(limits)?limits[val]:val
       text.textContent=(section==='文末署名'&&!label.includes('尾标')?'尾标':'')+label+'　'+value
       entry.title=from;entry.append(check,text);results.append(entry);proposals.push({key,val,check})
     }
     for(const n of notes)explain(n)
     apply.hidden=!fields.length
   }
   apply.onclick=()=>{
     try{
       const profile=get(),selected=proposals.filter(o=>o.check.checked)
       if(!selected.length)return explain('请先勾选要采用的设置。')
       selected.forEach(({key,val})=>{profile[key]=val})
       set(profile);results.replaceChildren();apply.hidden=true;area.value=''
       explain('已应用 '+selected.length+' 项。其他字段保持原样，可在下方继续核对和另存。')
     }catch(e){explain(e.message)}
   }
 }

 function mount(root,catalog,initial,changed){
   root.classList.add('reader-editor')
   root.innerHTML='<div class="re-title"><label>投稿格式<select data-picker aria-label="投稿格式"></select></label><button type="button" data-reset>恢复预设</button></div>'+
   '<div class="re-summary"></div><details class="re-origin"><summary>查看规范与建议值</summary><p></p><a target="_blank" rel="noopener noreferrer" hidden>打开原指南 ↗</a></details>'+
   '<div class="re-sections"></div><details class="re-assets"><summary>固定头尾图</summary><p>上传有使用权限的头图、尾图，随格式复用。每张限 2 MB。缺图会在核对清单中提示。</p></details>'+
   '<div class="re-save"><label>另存名称<input data-name maxlength="40" placeholder="例如，吉他社活动预告"></label><button type="button" data-save>存到本机</button></div>'+
   '<div class="re-tools"><button type="button" data-export>导出格式 ↓</button><button type="button" data-open>导入格式 ↑</button><input type="file" data-import accept=".json,application/json" hidden></div><div role="status" class="re-status" aria-live="polite"></div>'
   const $=s=>root.querySelector(s), picker=$('[data-picker]'), status=$('.re-status'), name=$('[data-name]')
   let current, savedItems=[], assets={}, groups={}, controls={}
   function msg(s,fail=false){status.textContent=s;status.classList.toggle('re-error',fail)}
   for(const [key,label,,spec,group] of catalog.fields){
     if(!groups[group]){
       const section=document.createElement('details'),summary=document.createElement('summary'),grid=document.createElement('div')
       grid.className='re-grid';section.open=group==='正文';summary.textContent=group
       section.append(summary,grid);$('.re-sections').append(section);groups[group]=grid
     }
     const box=document.createElement('label'), t=document.createElement('span')
     t.textContent=label
     const limited=Array.isArray(spec)
     const field=document.createElement(limited||spec==='color'?'input':'select')
     if(limited){
       field.type='number';[field.min,field.max,field.step]=spec;field.inputMode='decimal';field.required=true
     }else if(spec==='color'){field.type='color'}
     else for(const [v,title] of Object.entries(spec))field.add(new Option(title,v))
     field.dataset.key=key
     box.append(t,field);controls[key]=field;groups[group].append(box)
     field.addEventListener('input',()=>{try{update();msg('')}catch(e){msg(e.message,true)}})
   }
   const more=document.createElement('label')
   more.className='re-more';more.textContent='其他核对要求（每行一条）'
   const reminders=document.createElement('textarea')
   reminders.rows=3;reminders.maxLength=600;reminders.dataset.reminders=''
   reminders.placeholder='例如，请在周五前提交社团负责人审核。'
   reminders.oninput=()=>{try{update();msg('')}catch(e){msg(e.message,true)}}
   more.append(reminders)
   const hint=document.createElement('small')
   hint.textContent='加入人工核对清单，随格式保存。不会进入推文或模型提示。'
   more.append(hint);groups['交稿核对'].append(more)
   for(const [k,label] of [['headerImage','头图'],['footerImage','尾图']]){
     const row=document.createElement('div')
     row.className='re-end';row.innerHTML='<img hidden alt=""><button type="button">选择'+label+'</button><input hidden type="file" accept="image/png,image/jpeg"><button type="button" hidden>移除</button>'
     const [img,btn,file,erase]=row.children
     btn.onclick=()=>file.click()
     file.onchange=async()=>{
       const f=file.files[0];file.value=''
       if(!f)return
       try{
         if(f.size>2000000||!['image/png','image/jpeg'].includes(f.type))throw Error('请选 2 MB 内的 PNG 或 JPG')
         const data=await new Promise((yes,no)=>{const r=new FileReader();r.onload=()=>yes(r.result.split(',')[1]);r.onerror=()=>no(Error('读图失败'));r.readAsDataURL(f)})
         const check=new Image();check.src=imageSrc(data);await check.decode()
         if(check.naturalWidth*check.naturalHeight>12000000)throw Error('请先缩小至 1200 万像素以内')
         assets[k]=data;showImg();update();msg('已载入'+label+'，核对版本后可保存这份格式。')
       }catch(e){msg(e.message,true)}
     }
     erase.onclick=()=>{delete assets[k];showImg();update()}
     function showImg(){
       img.hidden=erase.hidden=!assets[k];btn.textContent=(assets[k]?'更换':'选择')+label
       if(assets[k])img.src=imageSrc(assets[k]);else img.removeAttribute('src')
     }
     row.showImg=showImg;$('.re-assets').append(row)
   }
   function matchOption(p){
     const id=savedItems.findIndex(s=>Object.keys({...s,...p}).every(k=>s[k]===p[k]))
     picker.value=id>=0?'s'+id:JSON.stringify(p)===JSON.stringify(presets(catalog,p.preset))?p.preset:'active'
   }
   function options(){
     savedItems=saved(catalog)
     picker.replaceChildren(...Object.entries(catalog.presets).map(([k,s])=>new Option(s.name,k)))
     if(savedItems.length){
       const group=document.createElement('optgroup');group.label='本机已存'
       savedItems.forEach((p,i)=>group.append(new Option(p.name,'s'+i)))
       picker.append(group)
     }
     picker.add(new Option('本稿设置','active'));picker.lastElementChild.disabled=true
   }
   function value(){
     const data={preset:current.preset,name:name.value.trim()||current.name,...assets}
     for(const [k,f] of Object.entries(controls))data[k]=f.type==='number'?f.valueAsNumber:f.value
     if(reminders.value.trim())data.reminders=reminders.value
     return normalize(catalog,data)
   }
   function update(silent=false){
     const p=value(),src=catalog.presets[p.preset],fixed=src.fixed,changes=[]
     matchOption(p)
     for(const [k,title] of catalog.fields){
       const field=controls[k], guide=Object.hasOwn(fixed,k),diff=guide&&p[k]!==fixed[k]
       const label=field.closest('label')
       label.classList.toggle('re-fixed',guide);label.classList.toggle('re-changed',diff)
       label.title=guide?'规范基准值 '+(field.tagName==='SELECT'?[...field.options].find(o=>o.value===fixed[k])?.text:fixed[k]):'项目建议值，可自行调整'
       if(diff)changes.push(title)
     }
     $('.re-summary').textContent=p.size+' px · 行距 '+p.leading+' · 图前 '+p.before+' / 后 '+p.after+' 行 · 尾标 '+p.creditSize+' px '+controls.creditAlign.selectedOptions[0].text
     const details=$('.re-origin')
     details.querySelector('p').textContent=src.source+'。'+src.note+' 蓝点表示规范基准，橙点表示已调整。未标记的值为项目建议。'
     details.querySelector('summary').textContent=changes.length?'已调整 '+changes.length+' 项规范值 · 查看依据':'查看规范与建议值'
     const a=details.querySelector('a');a.hidden=!src.url
     if(src.url)a.href=src.url;else a.removeAttribute('href')
     if(!silent)changed(p)
   }
   function set(value,silent=false){
     const p=normalize(catalog,value)
     current=p;assets={}
     for(const k of ['headerImage','footerImage'])if(p[k])assets[k]=p[k]
     for(const r of root.querySelectorAll('.re-end'))r.showImg()
     for(const [key,field] of Object.entries(controls))field.value=p[key]
     name.value=p.name
     reminders.value=p.reminders||''
     msg('');update(silent)
   }
   picker.onchange=()=>{const id=picker.value;set(id.startsWith('s')?savedItems[Number(id.slice(1))]:presets(catalog,id))}
   $('[data-reset]').onclick=()=>set(presets(catalog,current.preset))
   $('[data-save]').onclick=()=>{
     try{
       const p=value()
       if(!name.value.trim()||Object.values(catalog.presets).some(b=>b.name===p.name)){
         name.focus();name.select();throw Error('请给自定义格式起一个新名称，内置预设会保留。')
       }
       const items=saved(catalog)
       localStorage.setItem(storageKey,JSON.stringify([p,...items.filter(x=>x.name!==p.name)]))
       options();set(p);msg('已存入本浏览器。换电脑或分享给组员请导出格式。')
     }catch(e){msg(e.name==='QuotaExceededError'?'本机空间不足，请先导出格式或缩小头尾图。':e.message,true)}
   }
   $('[data-export]').onclick=()=>{
     try{
       const p=value();saveBlob(new Blob([JSON.stringify(p,null,2)+'\n'],{type:'application/json'}),p.name+'-投稿格式.json')
       msg('已导出设置，可在创作中心导入后用原稿重排。')
     }catch(e){msg(e.message,true)}
   }
   $('[data-open]').onclick=()=>$('[data-import]').click()
   $('[data-import]').onchange=async e=>{
     const f=e.target.files[0];e.target.value=''
     if(!f)return
     try{
       if(f.size>6000000)throw Error('格式文件过大，请控制在 6 MB 内')
       const imported=JSON.parse((await f.text()).replace(/^\uFEFF/,''))
       set(imported);msg('已导入本次设置，可另存为本机预设。')
     }catch(e){msg('导入失败。'+e.message,true)}
   }
   attachPaste(root,catalog,value,set)
   options();set(initial,true)
   return {set, value, refresh:()=>{const p=value();options();set(p,true)}, message:msg}
 }
 return {mount,presets,normalize,imageSrc,saveBlob,saved,suggest}
})()
