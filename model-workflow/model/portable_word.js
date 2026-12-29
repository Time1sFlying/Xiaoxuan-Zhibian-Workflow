/* Export the visible edition as native Word paragraphs, using the same text runs
   as model.word.phone_runs. No template, browser network or remote resources. */
const portableWord=(()=>{
  'use strict'
  const w='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
  const r='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
  const wp='http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing'
  const a='http://schemas.openxmlformats.org/drawingml/2006/main'
  const pic='http://schemas.openxmlformats.org/drawingml/2006/picture'
  const rels='http://schemas.openxmlformats.org/package/2006/relationships'
  const ct='application/vnd.openxmlformats-officedocument.wordprocessingml.'
  const xml=s=>'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'+s
  const txt=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&apos;'})[c])
  const prop=(k,v)=>'<w:'+k+' w:val="'+txt(v)+'"/>'
  const rel=(id,type,target)=>'<Relationship Id="rId'+id+'" Type="'+r+'/'+type+'" Target="'+target+'"/>'
  const relBody=items=>'<Relationships xmlns="'+rels+'">'+items.join('')+'</Relationships>'
  const hex=value=>{
    if(!/^#[a-f0-9]{6}$/i.test(value))throw Error('请核实格式里的颜色值')
    return value.slice(1).toUpperCase()
  }
  const int=v=>{if(!Number.isFinite(v))throw Error('请核实字号或行间距');return Math.round(v)}
  function para(align,before,after,line,inset=0,indent=0,keep=false,whole=false){
    return '<w:pPr>'+(keep?'<w:keepNext/>':'')+(whole?'<w:keepLines/>':'')+'<w:widowControl/><w:snapToGrid w:val="0"/>'+
      '<w:spacing w:before="'+int(before)+'" w:after="'+int(after)+'" w:line="'+int(240*line)+'" w:lineRule="auto"/>'+
      '<w:ind w:left="'+int(15*inset)+'" w:right="'+int(15*inset)+'" w:firstLine="'+int(indent)+'"/>'+
      prop('jc',align==='justify'?'both':align)+'</w:pPr>'
  }
  function textRun(run,format){
    const font=format.font==='serif'?'Songti SC':'PingFang SC'
    const size=int(format.size*1.5)
    const content=run.text.split('\n').map(s=>'<w:t xml:space="preserve">'+txt(s)+'</w:t>').join('<w:br/>')
    return '<w:r><w:rPr><w:rFonts w:ascii="Arial" w:hAnsi="Arial" w:eastAsia="'+font+'"/>'+
      (run.bold?'<w:b/>':'')+prop('color',hex(format.color))+prop('spacing',int(15*format.tracking))+
      prop('sz',size)+prop('szCs',size)+'<w:lang w:val="en-US" w:eastAsia="zh-CN"/></w:rPr>'+content+'</w:r>'
  }
  function paragraph(item,next,v,meta){
    const {kind,role}=item
    if(kind==='rule'||kind==='ornament')return '<w:p>'+para('center',80,40,1,0,0,true)+
      textRun({text:kind==='rule'?'——':'·　·　·'}, {size:13,tracking:0,color:meta.ink,font:v.font})+'</w:p>'
    let {size,tracking,inset,leading,color}=v
    let align=kind==='paragraph'?v.alignment:'left', space=next==='image'?0:15*v.gap
    let before=0,indent=0,keep=false,whole=false
    const runs=item.runs.map(x=>({...x}))
    if(kind==='credit'){
      color=v.creditColor;size=v.creditSize;tracking=v.creditTracking;align=v.creditAlign
      leading=v.creditLeading;inset=v.creditInset;space=0;keep=next==='credit';whole=true
    }else if(kind==='section'||kind==='subheading'){
      size=kind==='section'?v.heading:Math.max(v.size,v.heading-2)
      before=180;space=100;color=meta.ink;leading=1.3;keep=whole=true
      for(const t of runs)t.bold=true
    }else if(kind==='caption'){
      size=v.caption;align='center';leading=1.5;color='#737780';space=15*v.size*v.leading*v.after
    }else if(role==='notice'){
      size=v.caption;color='#786248';leading=1.5;space=next==='image'?0:100;keep=true
    }else if(role==='subject'){
      color=meta.ink;keep=true;align='left'
      for(const t of runs)t.bold=true
    }else if(role==='lead'){
      color=meta.ink;align=meta.letter?'center':'left';space=next==='image'?0:60;whole=true;keep=next==='image'
    }else if(kind==='fact'){
      runs.unshift({text:item.label+'　',bold:true})
      whole=item.whole??(item.length<=120)
      if(next==='fact'){space=60;keep=item.keep??true}
    }else if(kind==='quote'){
      color=meta.ink;inset+=9
    }else if(kind==='paragraph'&&!role){
      indent=15*v.indent*v.size;keep=(next==='image'&&item.length<=22)||(runs.every(x=>x.bold)&&item.length<=24)
    }
    if(align==='justify'&&runs.some(x=>x.text.includes('\n')))align='left'
    return '<w:p>'+para(align,before,space,leading,inset,indent,keep,whole)+
      runs.map((run,i)=>textRun(run,{font:v.font,size,tracking,
        color:kind==='fact'&&!i?meta.accent:run.bold&&!role?meta.ink:color})).join('')+'</w:p>'
  }
  function imageRun(asset,id,num,cx,cy){
    const dim='cx="'+cx+'" cy="'+cy+'"'
    return '<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0">'+
      '<wp:extent '+dim+'/><wp:docPr id="'+num+'" name="Image '+num+'" descr="'+txt(asset.alt)+'"/>'+
      '<wp:cNvGraphicFramePr><a:graphicFrameLocks noChangeAspect="1"/></wp:cNvGraphicFramePr>'+
      '<a:graphic><a:graphicData uri="'+pic+'"><pic:pic><pic:nvPicPr><pic:cNvPr id="'+num+
      '" name="Image '+num+'"/><pic:cNvPicPr/></pic:nvPicPr><pic:blipFill>'+
      '<a:blip r:embed="rId'+id+'"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'+
      '<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext '+dim+'/></a:xfrm>'+
      '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData>'+
      '</a:graphic></wp:inline></w:drawing></w:r>'
  }
  function snapshot(article,meta){
    return [...article.querySelectorAll('[data-kind]')].map(el=>{
      const kind=el.dataset.kind,role=el.dataset.reading||''
      if(kind==='image'){
        const image=el.querySelector('img')
        if(!image)throw Error('正文缺图，请重新打开试读页')
        return {kind,role,src:image.getAttribute('src'),alt:image.alt}
      }
      if(kind==='credit')return {kind,role,runs:[{text:el.textContent}]}
      if(['rule','ornament'].includes(kind))return {kind,role}
      const copy=meta.rows[el.id]
      if(!copy?.runs?.length)throw Error('存在无法导出的正文块，请使用创作中心重排')
      const length=copy.runs.reduce((n,x)=>n+x.text.length,0)
      return {kind,role,length,runs:copy.runs,label:copy.label,keep:copy.keep,whole:copy.whole}
    })
  }
  async function readImage(src){
    if(typeof src!=='string'||src.length>40000000||!/^data:image\/(png|jpeg);base64,/.test(src))
      throw Error('只支持稿件内嵌的 PNG 或 JPEG 插图')
    const image=new Image()
    image.src=src
    await image.decode()
    const width=image.naturalWidth,height=image.naturalHeight
    if(!width||!height||width*height>48000000)throw Error('请缩小过大的插图')
    const encoded=atob(src.slice(src.indexOf(',')+1))
    const bytes=new Uint8Array(encoded.length)
    for(let i=0;i<bytes.length;i++)bytes[i]=encoded.charCodeAt(i)
    const ext=src.startsWith('data:image/png;')?'png':'jpeg'
    return {width,height,ext,blob:new Blob([bytes])}
  }
  async function generate(article,meta,v){
    // Snapshot the current credits and branding before the first async decode.
    const items=snapshot(article,meta)
    const files=new Map(),images=new Map(),body=[]
    function add(path,text){
      if(/[\u0000-\u0008\u000b\u000c\u000e-\u001f\ufffe\uffff]/.test(text))
        throw Error('正文中有 Word 无法保存的控制字符，请核对原稿')
      files.set(path,new Blob([xml(text)]))
    }
    const relations=[rel(1,'styles','styles.xml'),rel(2,'settings','settings.xml')]
    let drawings=0,bytes=0
    for(const [i,item] of items.entries()){
      const next=items[i+1]?.kind
      if(item.kind!=='image'){
        body.push(paragraph(item,next,v,meta));continue
      }
      if(!images.has(item.src)){
        const asset=await readImage(item.src)
        bytes+=asset.blob.size
        if(bytes>60000000)throw Error('图片总量超过 60 MB，请使用创作中心另存')
        const path='media/image'+(images.size+1)+'.'+asset.ext
        asset.id=relations.length+1
        relations.push(rel(asset.id,'image',path))
        files.set('word/'+path,asset.blob)
        images.set(item.src,asset)
      }
      const asset=images.get(item.src),brand=item.role==='brand'
      const scale=Math.min((5.4-(brand?0:v.figureInset/48))/asset.width,7.3/asset.height)
      const cx=int(914400*asset.width*scale),cy=int(914400*asset.height*scale)
      const line=15*v.size*v.leading
      const before=brand?(i?240:0):(i&&items[i-1].kind!=='image'?line*v.before:0)
      const after=brand?(i?0:150):(next==='caption'?60:next?line*v.after:0)
      body.push('<w:p>'+para('center',before,after,1,0,0,next==='caption'||(brand&&!i),true)+
        imageRun(item,asset.id,++drawings,cx,cy)+'</w:p>')
    }
    const margin=meta.compact?720:792
    const section='<w:sectPr><w:pgSz w:w="11909" w:h="16834"/><w:pgMar w:top="'+margin+
      '" w:right="2066" w:bottom="'+margin+'" w:left="2066" w:header="360" w:footer="360" w:gutter="0"/></w:sectPr>'
    add('[Content_Types].xml','<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'+
      '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'+
      '<Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/>'+
      '<Default Extension="jpeg" ContentType="image/jpeg"/>'+
      '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'+
      ['document','styles','settings'].map(k=>'<Override PartName="/word/'+k+'.xml" ContentType="'+ct+
        (k==='document'?'document.main':k)+'+xml"/>').join('')+'</Types>')
    add('_rels/.rels',relBody([rel(1,'officeDocument','word/document.xml'),
      '<Relationship Id="rId2" Type="'+rels+'/metadata/core-properties" Target="docProps/core.xml"/>']))
    add('docProps/core.xml','<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '+
      'xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>'+txt(meta.title)+'</dc:title><dc:subject>'+
      txt(meta.summary)+'</dc:subject><dc:creator>校宣智编</dc:creator>'+
      (meta.archive?'<cp:keywords>历史活动</cp:keywords>':'')+'</cp:coreProperties>')
    add('word/_rels/document.xml.rels',relBody(relations))
    add('word/styles.xml','<w:styles xmlns:w="'+w+'"><w:style w:type="paragraph" w:default="1" w:styleId="Normal">'+
      '<w:name w:val="Normal"/></w:style></w:styles>')
    add('word/settings.xml','<w:settings xmlns:w="'+w+'"><w:compat><w:doNotExpandShiftReturn/></w:compat></w:settings>')
    add('word/document.xml','<w:document xmlns:w="'+w+'" xmlns:r="'+r+'" xmlns:wp="'+wp+'" xmlns:a="'+a+
      '" xmlns:pic="'+pic+'"><w:body>'+body.join('')+section+'</w:body></w:document>')
    return storeZip(files,ct+'document')
  }
  return {generate}
})()
