/* Local DOCX proof. The app ships its own reader in an isolated document.
   Never fetch a URL or trust a replacement paragraph supplied by the reader. */
const portableCheck=(()=>{
  let current,revision=0
  function clear(){
    revision++
    if(current){
      if(current.wrap.classList.contains('visible')){
        document.body.classList.remove('review-open')
        for(const id of ['bar','canvas'])document.getElementById(id).inert=false
      }
      current.cancel()
      current.port.close()
      current.wrap.remove()
      current=null
    }
  }
  function inspector(){
    const wrap=document.createElement('section')
    // Hidden subframes may suspend image decoding in a desktop browser.
    // Keep this one laid out and transparent but outside keyboard navigation.
    wrap.inert=true
    wrap.className='offline-inspector'
    wrap.setAttribute('role','dialog');wrap.setAttribute('aria-modal','true')
    wrap.setAttribute('aria-label','Word 导入预估')
    const top=document.createElement('div')
    const back=document.createElement('button')
    back.textContent='← 返回手机试读'
    const caption=document.createElement('span')
    caption.textContent='本机预估 · 未上传秀米'
    top.append(back,caption)
    const view=document.createElement('iframe')
    view.title='当前导出件的导入估计'
    view.setAttribute('sandbox','allow-scripts allow-downloads')
    const channel=new MessageChannel()
    const port=channel.port1
    // A fast load event is not a layout event. Force layout in the parent
    // before posting to the sandbox, even when it has no images to decode.
    let cancel
    const stopped=new Promise((resolve,reject)=>{cancel=()=>reject(Error('稿件已变更'))})
    const ready=new Promise((resolve,reject)=>{
      view.onload=()=>{
        view.onload=null
        if(!view.clientWidth||!view.clientHeight)return reject(Error('无可用的校对区域'))
        view.contentWindow.postMessage('sqtp-offline-proof','*',[channel.port2])
        resolve()
      }
    })
    view.srcdoc=JSON.parse(document.getElementById('proofSource').textContent)
    wrap.append(top,view)
    document.body.append(wrap)
    const print=document.getElementById('printed')
    function open(enabled){
      wrap.inert=!enabled
      wrap.classList.toggle('visible',enabled)
      for(const id of ['bar','canvas'])document.getElementById(id).inert=enabled
      document.body.classList.toggle('review-open',enabled)
      if(enabled)back.focus()
      else print.querySelector('button')?.focus()
    }
    back.onclick=()=>open(false)
    wrap.onkeydown=e=>{if(e.key==='Escape')open(false)}
    async function measure(file,design,trial=false){
      let timer
      try{
        return await Promise.race([stopped,new Promise((resolve,reject)=>{
          timer=setTimeout(()=>reject(Error('校对超时')),14000)
        }),ready.then(()=>new Promise((resolve,reject)=>{
          port.onmessage=e=>e.data?.ok?resolve(e.data):reject(Error('校对未完成'))
          port.postMessage({file,design,trial})
        }))])
      }finally{clearTimeout(timer)}
    }
    current={port,wrap,measure,cancel,show:()=>open(true)}
    return current
  }
  function revised(article,meta,changes){
    // Bind candidates by original block and exact text. Restore all run boundaries.
    const blocks=article.querySelectorAll('[data-kind]')
    const rows={...meta.rows}
    let applied=0
    for(const {block,original,pieces} of changes){
      const el=blocks[block-1]
      if(!el||!['paragraph','quote','section','subheading','fact'].includes(el.dataset.kind))continue
      const entry=rows[el.id]
      if(!entry)continue
      const fact=el.dataset.kind==='fact'
      if(fact&&!['地点','报名','对象'].includes(entry.label))continue
      const prefix=fact?entry.label+'　':''
      if(prefix+entry.runs.map(t=>t.text).join('')!==original||pieces.length!==1||
         pieces[0].replaceAll('\n','')!==original||!pieces[0].includes('\n')||
         /[\n\t]/.test(original)||pieces[0].split('\n').some(x=>!x.trim()))continue
      // Fact labels are drawn separately. Never move a break into one
      // or start a display line with just the label and no content.
      if(!pieces[0].startsWith(prefix))continue
      const revised=pieces[0].slice(prefix.length)
      if(fact&&revised.split('\n').some(s=>(s.match(/[\p{Letter}\p{Number}]/gu)||[]).length<3))continue
      const cuts=new Set()
      let pos=0
      for(const char of revised){if(char==='\n')cuts.add(pos);else pos++}
      pos=0
      const runs=entry.runs.map(run=>{
        let text=''
        for(const char of run.text)text+=(cuts.has(pos++)?'\n':'')+char
        return {...run,text}
      })
      if(runs.map(r=>r.text).join('')!==revised)continue
      rows[el.id]={...entry,runs};applied++
    }
    return {meta:{...meta,rows},applied}
  }
  function improved(a,b){
    return a.images===b.images&&b.warnings.length<a.warnings.length&&b.warnings.every(row=>
      a.warnings.some(prev=>row.block===prev.block&&row.width===prev.width&&row.kind===prev.kind))
  }
  async function exportFile(source,meta,profile){
    clear()
    const request=revision
    const article=source.cloneNode(true)
    const data=await portableWord.generate(article,meta,profile)
    if(request!==revision)return null
    let report,applied=0,file=data,proof
    try{
      const design=article.cloneNode(true)
      for(const h of design.querySelectorAll('h2[data-band]')){
        h.textContent=h.dataset.band;h.removeAttribute('data-band')
      }
      for(const img of design.querySelectorAll('img'))img.removeAttribute('src')
      for(const line of design.querySelectorAll('[data-kind=rule],[data-kind=ornament]')){
        line.classList.add('textMark')
        line.textContent=line.dataset.kind==='rule'?'——':'·　·　·'
      }
      const markup=design.outerHTML
      proof=inspector()
      report=await proof.measure(data,markup,true)
      if(request!==revision)return null
      if(report.images!==article.querySelectorAll('[data-kind=image] img').length)throw Error('图片读取不全')
      if(report.changes.length){
        const edit=revised(article,meta,report.changes)
        if(edit.applied){
          const candidate=await portableWord.generate(article,edit.meta,profile)
          const next=await proof.measure(candidate,markup)
          if(improved(report,next)){
            report=next;applied=edit.applied;file=candidate
          }else report=await proof.measure(data,markup)
        }
      }
    }catch{
      if(request!==revision)return null
      clear()
      return {file:data,message:'已生成 Word，本机未完成五档检查。请用离线校对工具核实。'}
    }
    if(request!==revision)return null
    const issues=report.warnings
    const note=issues.length?'请复核 '+issues[0].width+' px 下第 '+issues[0].block+' 块的'+issues[0].kind+
      (issues.length>1?'等 '+issues.length+' 项提示。':'。'):'五档未检出单字落行、长段或溢出。'
    return {file,open:proof.show,message:'已导出 Word。'+(applied?'已调整 '+applied+' 段换行。':'')+note}
  }
  return {exportFile,clear}
})()
