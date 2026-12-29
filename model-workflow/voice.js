/* Source documents are transient. Persist only an explicitly downloaded numeric profile. */
'use strict'
function installVoice($,post,run){
 let card=null,bound=''
 const active=$('useVoice'),state=$('voiceState'),status=$('voiceStatus')
 const fields=()=>JSON.stringify(['mode','name','account'].map(k=>$(k).value.trim()))
 function sync(){
   const match=card?.mode===$('mode').value
   if(bound!==fields()||!$('guided').checked||!match)active.checked=false
   active.disabled=!match||!$('guided').checked
   state.dataset.applied=String(active.checked)
   state.textContent=!card?'可选':active.checked?'已选 '+card.count+' 篇':match?'已分析 · 未启用':'稿型不同'
   $('voiceHint').textContent=!match?'请换用同一稿型的旧稿。':!$('guided').checked?
      '启用「分步编排与复核」后，可以勾选这组写法。':
      '写作要求和已确认的活动信息优先。切换活动或稿型后请重新勾选。'
 }
 function clear(){
   card=null;bound='';active.checked=false
   $('voiceResult').hidden=true
   for(const id of ['voiceCount','voiceSkip','voiceBars','voiceTips','voiceStatus'])$(id).replaceChildren()
   sync()
 }
 function show(data){
   clear()
   card=data.card
   const n=card.count
   const caption=document.createElement('span')
   caption.textContent='典型段长约 '+card.typical+' 字'
   $('voiceCount').replaceChildren(card.mode+' · '+n+' 篇',caption)
   for(const key of ['首句提问','首句点明时间','以短段为主','使用第二人称','正文列出时间地点']){
     const row=document.createElement('div'),bar=document.createElement('i'),fill=document.createElement('b')
     fill.style.width=100*card.hits[key]/n+'%'
     bar.append(fill);bar.setAttribute('aria-hidden','true')
     row.append(key==='正文列出时间地点'?'列出时间地点':key,bar,card.hits[key]+' / '+n)
     $('voiceBars').append(row)
   }
   $('voiceTips').textContent=data.ref.tips.join('')||'暂无一致的写法，保留本次稿件的自然顺序。'
   const excluded=Object.entries(data.skipped).map(([k,v])=>k+' '+v+' 篇')
   $('voiceSkip').textContent=(excluded.length?'已排除'+excluded.join('、')+'。':'')+'先取各篇段长中位数，再取整组中位数。'
   $('voiceResult').hidden=false
   sync()
 }
 async function analyze(files,imported){
   clear()
   const mode=$('mode').value
   try{
     if(imported){
       if(files[0].size>16384)throw Error('写法文件过大，请选择本工具下载的 JSON 文件。')
       let value
       try{value=JSON.parse(await files[0].text())}catch{throw Error('无法读取写法文件，请检查 JSON 格式。')}
       show(await post('/voice',{mode,card:value}))
       return
     }
     if(files.length<3||files.length>25)throw Error('请一次选取 3 至 25 篇同一公众号、同一稿型的旧稿。')
     const texts=[]
     for(const f of files){
       const ext=f.name.split('.').pop().toLowerCase()
       if(!['docx','txt','md'].includes(ext))throw Error('请选择 .docx、.md 或 .txt 格式的文字稿。')
       if(f.size>16000000)throw Error('单篇文件不能超过 16 MB，请先移除图片。')
       status.textContent='正在本机读取第 '+(texts.length+1)+' / '+files.length+' 篇…'
       const res=await post('/read/'+ext,f)
       if(res.text.length>60000)throw Error('每篇旧稿最多 6 万字。请确认一个文件只含一篇文章。')
       texts.push(res.text)
     }
     show(await post('/voice',{mode,texts,event:$('name').value.trim()}))
   }catch(err){status.textContent=err.message}
 }
 $('voicePanel').hidden=false
 for(const [button,input,imported] of [['voicePick','voiceFiles',false],['voiceLoad','voiceFile',true]]){
   $(button).onclick=()=>$(input).click()
   $(input).onchange=e=>{
     const files=Array.from(e.currentTarget.files)
     e.currentTarget.value=''
     if(files.length)run(()=>analyze(files,imported),'正在本机统计旧稿写法…')
   }
 }
 active.onchange=()=>{bound=fields();sync()}
 for(const key of ['name','account'])$(key).addEventListener('input',sync)
 $('voiceClear').onclick=clear
 $('voiceSave').onclick=()=>{
   if(card)ReaderEditor.saveBlob(new Blob([JSON.stringify(card,null,2)+'\n'],{type:'application/json'}),card.mode+'写法-'+card.count+'篇.json')
 }
 sync()
 return {sync,payload(){sync();return active.checked&&card?{voice:card}:{}}}
}
