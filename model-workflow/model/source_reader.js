/* Manual handoff only. Neither the task nor the reply belongs in project history. */
'use strict'
window.connectSourceReader=function($,post,notes){
 if(!notes?.jump||!notes?.apply||!notes?.readerScope||location.hostname!=='127.0.0.1')return
 const panel=$('sourceReader'),source=$('source'),mode=$('mode'),reply=$('readerReply')
 const prepare=$('readerPrepare'),check=$('readerCheck'),apply=$('readerApply'),copy=$('readerCopy')
 const back=$('readerBack')
 const labels=new Map(Array.from($('sourceTarget').options,o=>[o.value,o.text]))
 let task=null,pending=null,checkedReply=null,choices=[],filled=[],marks=null
 function keepLines(){
   if(marks&&(marks.source!==source.value||marks.mode!==mode.value||
              marks.scope!==notes.readerScope()||marks.text!==$('detail').value))marks=null
   return marks?.binding
 }

 function status(text,error=false){
   $('readerStatus').textContent=text
   $('readerStatus').dataset.error=String(error)
 }
 function warnings(items){
   $('readerWarnings').textContent=items.join('\n')
   $('readerWarnings').hidden=!items.length
 }
 function forgetChoices(){
   pending=checkedReply=null
   choices=[]
   filled=[]
   back.hidden=true
   back.onclick=null
   $('readerChoices').replaceChildren()
   $('readerResult').hidden=true
   warnings(task?.warnings||[])
   status('')
 }
 function clear(message=''){
   task=marks=null
   forgetChoices()
   $('readerTask').hidden=true
   $('readerTask').open=false
   $('readerTaskTitle').textContent='核对任务与答复'
   $('readerPrompt').value=reply.value=''
   copy.textContent='复制核对任务'
   status(message)
   sync()
 }
 function sync(){
   keepLines()
   const scope=notes.readerScope()
   if(task&&(source.value!==task.text||mode.value!==task.mode||scope!==task.scope)){
     clear('原文、所选活动或稿件类型已更新，请重新整理任务。')
     return
   }
   if(checkedReply!==null&&checkedReply!==reply.value)forgetChoices()
   if(filled.some(c=>$(c.field).value!==c.value)){
     filled=[]
     status('已更新可选项，请核对下方活动资料。')
   }
   prepare.hidden=!!task?.id
   prepare.disabled=!!pending||!source.value.trim()
   prepare.textContent='整理原文片段（'+mode.value+rangeLabel(scope)+'）'
   check.disabled=!!pending||!reply.value.trim()
   let count=0
   for(const {field,value,pick,label} of choices){
     const current=$(field).value
     const hidden=mode.value!=='预告'&&['signup','deadline','audience'].includes(field)
     pick.disabled=hidden||current!==''
     if(pick.disabled)pick.checked=false
     if(pick.checked)count++
     label.textContent=labels.get(field)+(hidden?' · 仅供核对':current===value?' · 已填写':current?' · 保留原值':'')
   }
   apply.disabled=!count
   apply.textContent=count?'补入选中项（'+count+'）':filled.length?'已补入 '+filled.length+' 栏':'补入选中项'
 }
 function rangeLabel(scope){
   return scope.part?' · 第 '+scope.part+'–'+scope.end+' 行':''
 }
 // The API measures the right edge from the last line. Source notes measure
 // both edges from the first line. JS string indices use the same UTF-16 units.
 function locate(lines,{line,end,left,right},field){
   if(![line,end,left,right].every(Number.isInteger)||line<1||end<line||end>lines.length||
      (task.scope.part&&(line<task.scope.part||end>task.scope.end))||
      left<0||left>lines[line-1].length||right<0||right>lines[end-1].length) return
   const span=lines.slice(line-1,end).join('\n')
   right+=span.length-lines[end-1].length
   if(right<=left)return
   return {quote:span.slice(left,right),ref:{field,line,end,left,right,readonly:true}}
 }
 function jumpBack(link,ref){
   sync()
   if(!link.isConnected)return
   notes.jump(ref)
   back.hidden=false
   back.onclick=()=>{
     back.hidden=true
     panel.open=true
     link.focus({preventScroll:true})
     link.scrollIntoView({block:'center'})
   }
 }
 function show(result){
   const lines=task.text.split('\n')
   const messages=[...result.warnings]
   for(const {field,value,refs,keepLines:binding} of result.suggestions){
     const parts=refs.map(ref=>locate(lines,ref,field))
     if(!labels.has(field)||choices.some(c=>c.field===field)||!value.trim()||
        parts.some(p=>!p)||parts.map(p=>p.quote).join('\n')!==value||
        (field!=='detail'&&value.includes('\n'))){
       messages.push('有建议无法对应原文，已略过。')
       continue
     }
     const row=document.createElement('div'),head=document.createElement('div')
     const pick=document.createElement('input'),label=document.createElement('span')
     const title=document.createElement('label')
     pick.type='checkbox'
     pick.onchange=sync
     title.append(pick,label)
     head.append(title)
     row.dataset.field=field
     row.append(head)
     const marked=field==='detail'&&/^[0-9a-f]{64}$/.test(binding?.digest)&&Array.isArray(binding.lines)&&
       binding.lines.length>0&&binding.lines.length<=6&&binding.lines.every((n,i,L)=>Number.isInteger(n)&&
       n>(L[i-1]||0)&&n<=parts.length)?binding:null
     for(const [idx,{ref,quote}] of parts.entries()){
       const link=document.createElement('button')
       link.type='button'
       link.textContent='第 '+ref.line+(ref.line===ref.end?'':'–'+ref.end)+' 行 ↗'
       link.title=quote
       link.setAttribute('aria-label','核对'+labels.get(field)+'原文，'+link.textContent+' '+quote)
       link.onclick=()=>jumpBack(link,ref)
       const text=document.createElement('p')
       text.textContent=quote
       if(marked?.lines.includes(idx+1)){
         text.dataset.marked='true'
         const line=document.createElement('span'),tag=document.createElement('strong')
         tag.textContent='重点'
         line.append(tag,quote)
         text.replaceChildren(line)
       }
       if(parts.length===1)head.append(link)
       else text.append(link)
       row.append(text)
     }
     $('readerChoices').append(row)
     choices.push({field,value,pick,label,marked})
   }
   warnings(messages)
   for(const point of (Array.isArray(result.review)?result.review:[])){
     if(!point?.ref||typeof point.message!=='string')continue
     const target=locate(lines,point.ref,'detail')
     if(!target)continue
     const link=document.createElement('button')
     link.type='button'
     link.textContent='核对第 '+target.ref.line+' 行 ↗'
     link.onclick=()=>jumpBack(link,target.ref)
     const box=$('readerWarnings')
     box.hidden=false
     box.append(document.createElement('br'),point.message,link)
   }
   checkedReply=reply.value
   $('readerResult').hidden=!choices.length
   $('readerTask').open=!choices.length
   status(choices.length?'找到 '+choices.length+' 项有原文依据的建议。':'没有可补入的建议。可修改答复后重新核对。')
 }
 async function request(checking){
   sync()
   if(pending||(checking?check:prepare).disabled)return
   if(checking&&!task?.id)return
   if(!checking)task={text:source.value,mode:mode.value,scope:notes.readerScope()}
   forgetChoices()
   const data={text:task.text,mode:task.mode}
   if(task.scope.part)data.part=task.scope.part
   if(checking)Object.assign(data,{id:task.id,reply:reply.value})
   pending=data
   sync()
   status(checking?'正在比对原文…':'正在本机整理片段…')
   try{
     // Keep the original JSON string intact so the server can reject duplicate keys.
     const result=await post(checking?'/source/check':'/source/prepare',data,{mode:'same-origin',redirect:'error'})
     if(pending!==data)return
     if(checking){
       if(data.reply===reply.value)show(result)
     }else{
       task.id=result.id
       task.warnings=result.warnings
       warnings(task.warnings)
       $('readerTaskTitle').textContent=task.mode+rangeLabel(task.scope)+' · 核对任务与答复'
       $('readerPrompt').value=result.prompt
       $('readerTask').hidden=false
       $('readerTask').open=true
       status('')
     }
   }catch(e){
     if(pending===data)status(e.message,true)
   }finally{
     if(pending===data){pending=null;sync()}
   }
 }
 prepare.onclick=()=>request(false)
 check.onclick=()=>request(true)
 copy.onclick=async()=>{
   sync()
   const current=task,prompt=$('readerPrompt')
   if(!current?.id)return
   try{
     await navigator.clipboard.writeText(prompt.value)
     if(current===task)copy.textContent='已复制'
   }catch{
     if(current!==task)return
     copy.textContent='复制核对任务'
     prompt.focus()
     prompt.select()
     status('已选中任务全文，请手动复制。')
   }
 }
 apply.onclick=()=>{
   sync()
   const selected=choices.filter(c=>c.pick.checked&&!c.pick.disabled&&$(c.field).value==='')
   if(!selected.length)return
   notes.apply(Object.fromEntries(selected.map(c=>[c.field,c.value])),'核对过的原文')
   const detail=selected.find(c=>c.field==='detail')
   if(detail)marks=detail.marked?{source:task.text,mode:task.mode,scope:task.scope,text:detail.value,binding:detail.marked}:null
   filled=selected
   sync()
   status('已补入 '+selected.length+' 栏。可在原文下方撤销，请核对活动资料。')
 }
 $('readerClear').onclick=()=>clear()
 reply.oninput=()=>{forgetChoices();sync()}
 // Editing a pending reply has no effect on the confirmation of existing facts.
 panel.oninput=e=>e.stopPropagation()
 for(const field of labels.keys())$(field).addEventListener('input',sync)
 for(const input of [source,mode]){
   input.addEventListener('input',sync)
   input.addEventListener('change',sync)
 }
 panel.hidden=false
 sync()
 return {sync,keepLines}
}
