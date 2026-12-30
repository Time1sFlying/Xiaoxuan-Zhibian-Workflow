/* In-memory source navigation. The source stays in its textarea. */
window.connectSourceNotes=function($,fields,sync,choosePart){
 const source=$('source'),target=$('sourceTarget'),panel=$('sourceProof')
 const labels={name:'活动名称',account:'主办单位',date:'时间',place:'地点',signup:'报名方式',
               detail:'活动内容',audience:'活动对象',deadline:'报名截止',relatedClub:'活动社团'}
 let undo=null,range=null,scope={}
 let refreshExtras=()=>{},refreshQuestions=()=>{}
 const selected=()=>source.value.slice(source.selectionStart,source.selectionEnd).trim()
 for(const field of fields)target.add(new Option(labels[field],field))
 function status(text,canUndo=false){
   $('choiceStatus').hidden=!text
   $('choiceLabel').textContent=text
   $('sourceUndo').hidden=!canUndo
 }
 function current(){
   const text=selected()
   $('selectionRow').hidden=!text
   if(!text)return
   $('selectionHint').textContent='已选 '+[...text].length+' 字'
   $('sourceApply').disabled=!!range?.readonly||!!range?.partial&&target.value==='date'
   $('sourceApply').textContent=range?.readonly?'仅定位，选定原文后可填入':$('sourceApply').disabled?'仅结束时刻，请选完整时间':$(target.value).value?'替换这一栏':'填入'
 }
 function onSelection(){
   if(document.activeElement!==source)return
   if(!range||range.start!==source.selectionStart||range.end!==source.selectionEnd){
     range=null
     if(selected().includes('\n'))target.value='detail'
   }
   current()
 }
 function bounds(ref){
   const lines=source.value.split('\n')
   if(ref.line<1||ref.end>lines.length||ref.end<ref.line)return
   const offset=lines.slice(0,ref.line-1).reduce((n,s)=>n+s.length+1,0)
   const last=lines.slice(ref.line-1,ref.end).join('\n').length
   const start=offset+(ref.left??0),end=offset+(ref.right??last)
   if(end<=start||start<offset||end>offset+last)return
   return {start,end}
 }
 function jump(ref){
   const pos=bounds(ref)
   if(!pos)return
   const {start,end}=pos
   source.focus({preventScroll:true})
   range={start,end,partial:!!ref.partial,readonly:!!ref.readonly}
   source.setSelectionRange(start,end)
   source.scrollIntoView({block:'center'})
   target.value=ref.field||'detail'
   current()
 }
 function clear(){
   // A fresh extraction supersedes earlier tasks even for identical text and lines.
   scope={}
   undo=null
   if(range?.readonly&&source.selectionStart===range.start&&source.selectionEnd===range.end){
     source.setSelectionRange(range.end,range.end)
   }
   range=null
   status('')
   refreshExtras=()=>{}
   refreshQuestions=()=>{}
   $('sourceQuestions').replaceChildren()
   $('sourceQuestions').hidden=true
   $('extraChoices').replaceChildren()
   $('sourceExtras').hidden=true
   panel.hidden=true
   panel.open=false
   $('selectionRow').hidden=true
   $('sourceLines').replaceChildren()
   $('sourcePairs').replaceChildren()
   $('sourcePairs').hidden=true
 }
 function supplements(refs){
   const options=[],box=$('sourceExtras'),accept=$('applyExtras'),note=$('extraNote')
   for(const ref of refs){
     const b=bounds(ref)
     if(!b||!['name','account','date','place','detail','signup'].includes(ref.field))continue
     const value=source.value.slice(b.start,b.end)
     if(!value.trim())continue
     const row=document.createElement('div'),label=document.createElement('label')
     const pick=document.createElement('input'),what=document.createElement('span')
     const read=document.createElement('button'),line=document.createElement('p')
     pick.type='checkbox'
     pick.setAttribute('aria-label','补入'+ref.label+'，第 '+ref.line+' 行')
     pick.onchange=()=>{
       if(pick.checked&&ref.field!=='detail'){
         for(const item of options)if(item.ref.field===ref.field&&item.pick!==pick)item.pick.checked=false
       }
       refreshExtras()
     }
     what.textContent=ref.label
     read.type='button'
     read.textContent='第 '+ref.line+' 行 ↗'
     read.onclick=()=>jump(ref)
     line.textContent=value
     label.append(pick,what)
     row.append(label,read,line)
     $('extraChoices').append(row)
     options.push({pick,ref,value,what})
   }
   if(!options.length)return
   box.hidden=false
   const compact=s=>s.replace(/\s+/g,'').replace(/[。；;]+$/,'')
   refreshExtras=()=>{
     let count=0
     for(const {pick,ref,value,what} of options){
       const text=$(ref.field).value.trim()
       const there=compact(text).includes(compact(value))
       const busy=ref.field!=='detail'&&!!text
       pick.disabled=there||busy
       if(pick.disabled)pick.checked=false
       else if(pick.checked)count++
       what.textContent=ref.label+(there?' · 已有':busy?' · 已填写，保留原值':'')
     }
     accept.disabled=!count
     accept.textContent=count?'补入选中内容（'+count+'）':'补入选中内容'
     note.textContent=count?'补入后请再次核对参加条件。':''
   }
   accept.onclick=()=>{
     const patch={}
     refreshExtras()
     for(const {pick,ref,value} of options){
       if(pick.disabled||!pick.checked)continue
       const k=ref.field
       const pos=bounds(ref)
       if(!pos||source.value.slice(pos.start,pos.end)!==value){
         clear();status('原文已变动，请重新提取。');return
       }
       patch[k]=k==='detail'?[patch[k]||$(k).value,value].filter(Boolean).join('\n'):value
     }
     if(!Object.keys(patch).length)return
     apply(patch,'选中原文')
     note.textContent='已补入原句。可在上方撤销，请核对下方活动资料。'
   }
   refreshExtras()
 }
 function questions(rows){
   const box=$('sourceQuestions')
   refreshQuestions=()=>{
     const entries=rows.filter(r=>fields.includes(r.field)&&!$(r.field).value.trim()&&
       (r.field!=='signup'||$('mode').value==='预告'))
     box.hidden=!entries.length
     box.replaceChildren()
     if(!entries.length)return
     const hint=document.createElement('small')
     hint.textContent='还需核实 '+entries.length+' 项，点问题跳到对应栏。'
     box.append(hint)
     for(const r of entries){
       const link=document.createElement('button')
       link.type='button'
       link.textContent=r.question
       link.dataset.missing=r.field
       if(r.conflict)link.className='ambiguous'
       link.onclick=()=>{$(r.field).focus();$(r.field).scrollIntoView({block:'center'})}
       box.append(link)
     }
   }
   refreshQuestions()
 }
 $('mode').addEventListener('change',()=>refreshQuestions())
 function show(data){
   clear()
   target.value='name'
   const refs=data?.proof?.locations||[]
   const parts=data?.proof?.parts||[]
   const extras=data?.proof?.supplements||[]
   const missing=data?.proof?.questions||[]
   const roles=data?.proof?.roles
   const rounds=data?.proof?.rounds||[]
   if(!refs.length&&!parts.length&&!extras.length&&!missing.length&&!rounds.length&&!roles)return
   const conflicts=new Set(refs.filter(a=>a.conflict).map(a=>a.field))
   panel.hidden=false
   panel.open=!!roles||!!rounds.length||!!conflicts.size||!!parts.length||!!extras.length||(!refs.length&&!!missing.length)
   questions(missing)
   $('proofCount').textContent='定位原文 · '+refs.length+' 处'+(conflicts.size?'，'+conflicts.size+' 栏待核对':'')
   $('proofHint').textContent='点行号查看原文。选中的文字可单独填入一栏。'+
        (data.proof.omitted?'另有 '+data.proof.omitted+' 处，请对照材料。':'')
   if(roles){
     const staff=roles.selected==='staff'
     const title=document.createElement('strong'),info=document.createElement('span'),row=document.createElement('div')
     title.textContent=staff?'当前为招募稿':'当前为参加者稿'
     info.textContent='第 '+roles.line+'–'+roles.end+' 行单列招募，切换后请核对岗位与入口。'
     const left=document.createElement('div'),change=document.createElement('button')
     left.append(title,info)
     change.type='button'
     change.textContent=staff?'提取参加者稿':'单独提取招募稿'
     change.onclick=()=>choosePart(null,staff?'visitor':'staff')
     row.append(left,change)
     $('sourcePairs').append(row)
     $('sourcePairs').hidden=false
   }
   if(parts.length){
     const chosen=parts.find(p=>p.line===data.proof.selected)
     if(chosen&&Number.isSafeInteger(chosen.line)&&chosen.line>0&&
        Number.isSafeInteger(chosen.end)&&chosen.end>=chosen.line&&chosen.end<=source.value.split('\n').length){
       scope={text:source.value,part:chosen.line,end:chosen.end}
     }
     $('proofCount').textContent='原文有 '+parts.length+' 项活动，'+(scope.part?'可切换活动':'请选一项')
     $('proofHint').textContent='仅在本机按原文范围提取，保留整份材料。请核对共用信息和文末附件。'
     for(const part of parts){
       const row=document.createElement('div'),info=document.createElement('div')
       const name=document.createElement('strong'),at=document.createElement('span')
       name.textContent=part.title
       at.textContent='第 '+part.line+'–'+part.end+' 行'
       info.append(name,at)
       const use=document.createElement('button')
       use.type='button'
       use.dataset.part=String(part.line)
       use.disabled=scope.part===part.line
       use.textContent=use.disabled?'已选':'提取此项'
       use.setAttribute('aria-label',use.textContent+' '+part.title)
       use.onclick=()=>choosePart(part.line)
       row.append(info,use)
       $('sourcePairs').append(row)
       $('sourcePairs').hidden=false
     }
   }
   if(extras.length){
     supplements(extras)
     $('proofCount').textContent+=' · '+extras.length+' 处可补入'
   }
   for(const pair of data.proof.pairs||[]){
     const a=bounds(pair.date),b=bounds(pair.place)
     if(!a||!b)continue
     const read=pos=>source.value.slice(pos.start,pos.end).replace(/\s*[\r\n]+\s*/g,' ').trim()
     const date=read(a),place=read(b)
     if(!date||!place)continue
     const row=document.createElement('div'),info=document.createElement('div')
     const day=document.createElement('strong'),venue=document.createElement('span')
     day.textContent=date
     venue.textContent=place
     info.append(day,venue)
     const use=document.createElement('button')
     use.type='button'
     use.textContent='填入这组'
     use.setAttribute('aria-label','填入这组时间地点，原文第 '+pair.date.line+' 至 '+pair.place.end+' 行')
     use.onclick=()=>apply({date,place},'时间和地点')
     row.append(info,use)
     $('sourcePairs').append(row)
     $('sourcePairs').hidden=false
   }
   if(rounds.length){
     $('proofHint').textContent+=' 轮次与共用条件仅做定位，未并入所选活动。'
     for(const ref of rounds){
       const b=document.createElement('button'),at=document.createElement('span')
       b.type='button'
       b.dataset.round=String(ref.line)
       at.textContent=ref.line+(ref.end===ref.line?'':'–'+ref.end)+' 行'
       b.append(document.createTextNode(ref.label+' '),at)
       b.onclick=()=>jump({...ref,readonly:true})
       $('sourceLines').append(b)
     }
   }
   for(const ref of refs){
     if(!fields.includes(ref.field))continue
     const b=document.createElement('button')
     b.type='button'
     b.dataset.field=ref.field
     b.dataset.verify=String(!!ref.conflict)
     const item=document.createElement('span')
     item.textContent=ref.line+(ref.end!==ref.line?'–'+ref.end:'')+' 行'
     b.append(document.createTextNode((ref.partial?'结束时刻':labels[ref.field])+(ref.conflict?' 待核':'')+' '),item)
     b.addEventListener('click',()=>jump(ref))
     $('sourceLines').append(b)
   }
 }
 for(const type of ['select','keyup','mouseup','pointerup','selectionchange'])source.addEventListener(type,onSelection)
 source.addEventListener('input',()=>{
   const had=!panel.hidden||!$('intakeNote').hidden
   clear()
   $('intakeNote').hidden=true
   if(had)status('原文已变化。下方信息仍保留上次填写的内容。')
 })
 target.onchange=current
 $('sourceApply').onclick=()=>{
   const key=target.value
   let value=selected()
   if(!value||range?.readonly||!fields.includes(key))return
   if(key!=='detail')value=value.replace(/\s*[\r\n]+\s*/g,' ')
   apply({[key]:value},labels[key])
 }
 function apply(update,title){
   const changes=Object.entries(update).filter(([key,value])=>$(key).value!==value)
           .map(([key,value])=>({key,value,previous:$(key).value}))
   if(!changes.length){status(title+'与原文一致。',!!undo);return}
   undo={changes,title}
   changes.forEach(({key,value})=>$(key).value=value)
   $('confirm').checked=false
   sync()
   current()
   refreshExtras()
   refreshQuestions()
   status('已填入'+title+'，请核对。',true)
 }
 $('sourceUndo').onclick=()=>{
   if(undo&&undo.changes.every(({key,value})=>$(key).value===value)){
     undo.changes.forEach(({key,previous})=>$(key).value=previous)
     $('confirm').checked=false
     sync()
     status('已撤销对'+undo.title+'的修改。')
   }else status('已经手动修改，已保留最新内容。')
   undo=null
   refreshExtras()
   refreshQuestions()
   current()
 }
 for(const field of fields)$(field).addEventListener('input',()=>{
   refreshExtras()
   refreshQuestions()
   if(undo?.changes.some(x=>x.key===field)){undo=null;status('')}
 })
 function readerScope(){
   if(scope.part&&scope.text!==source.value)clear()
   return scope
 }
 return {show,jump,apply,readerScope}
}
