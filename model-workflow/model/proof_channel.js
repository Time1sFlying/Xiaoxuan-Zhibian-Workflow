/* Runs only inside the sandboxed local proof. Receive a private reply port and
   the bytes of a generated Word file. No file handles, credentials or navigation. */
window.addEventListener('message',function attach(e){
  if(e.source!==parent||e.data!=='sqtp-offline-proof'||!e.ports[0])return
  window.removeEventListener('message',attach)
  const port=e.ports[0]
  // Text-only drafts can finish loading before the browser grants the iframe
  // a viewport. A list of five zero-height measurements proves nothing.
  function layoutReady(){
    const visible=()=>innerWidth>0&&innerHeight>0&&document.documentElement.clientWidth>0
    if(visible())return Promise.resolve()
    return new Promise((resolve,reject)=>{
      const done=ok=>{
        clearTimeout(timeout);observer.disconnect();window.removeEventListener('resize',check)
        if(ok)resolve();else reject(Error('没有可用的阅读宽度'))
      }
      const check=()=>{if(visible())done(true)}
      const observer=new ResizeObserver(check)
      const timeout=setTimeout(()=>done(false),3500)
      observer.observe(document.documentElement)
      window.addEventListener('resize',check)
      check()
    })
  }
  port.onmessage=async event=>{
    try{
      const {file,design,trial}=event.data
      if(!(file instanceof Blob)||file.size>50*1024*1024)throw Error()
      const target=document.getElementById('designPayload').content
      const copy=new DOMParser().parseFromString(design,'text/html').querySelector('article')
      if(!copy||copy.querySelector('script,iframe,svg,object,link,style,form,input,template'))throw Error()
      for(const node of [copy,...copy.querySelectorAll('*')]){
        if(!/^(ARTICLE|DIV|SPAN|FIGURE|H[123]|IMG|B|STRONG|P|BR|EM)$/.test(node.tagName))throw Error()
        for(const key of node.getAttributeNames()){
          if(!['class','id','alt'].includes(key)&&!key.startsWith('data-')&&
            !(key==='style'&&node===copy))node.removeAttribute(key)
        }
      }
      target.replaceChildren(copy)
      await layoutReady()
      sample=new File([file],"秀米可编辑稿.docx",{type:file.type})
      if(!await loadFile(sample))throw Error()
      await document.fonts.ready
      const measured=measureWidths()
      if(!article.getBoundingClientRect().width||measured.length!==5||
         !measured.every(row=>row.w>0&&row.height>0))throw Error('未完成五档测量')
      const warnings=measured.flatMap(row=>row.issues.map(({kind,i})=>({kind,block:i+1,width:row.w})))
      const changes=trial&&warnings.length?trialInReader():[]
      port.postMessage({ok:true,warnings,changes,images:article.querySelectorAll('img').length})
    }catch{port.postMessage({ok:false})}
  }
})
