// A small, offline family of paper illustrations. No external files or user-supplied SVG.
const path=require('node:path')
let sharp
try { sharp=require(require.resolve('sharp',{paths:[__dirname,
  path.join(require('node:os').homedir(),'.cache/codex-runtimes/codex-primary-runtime/dependencies/node')]})) }
catch(e) { if(e.code==='MODULE_NOT_FOUND')process.exit(2); throw e }
const scene=process.argv[2]
if(!['print','note','sketch','trail'].includes(scene))throw Error('Unknown paper scene')
const ink='#164d4f', pine='#236960', mint='#83b9a3', cream='#fff9e9', lemon='#fbbd4d',
      coral='#dc563a', rust='#a23829', cloud='#b3dcd1', blue='#447b93'
const shape=(d,c,opacity=1)=>`<path d="${d}" fill="${c}" opacity="${opacity}"/>`
const line=(d,c,w,opacity=1)=>`<path d="${d}" fill="none" stroke="${c}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round" opacity="${opacity}"/>`
const dot=(x,y,r,c)=>`<circle cx="${x}" cy="${y}" r="${r}" fill="${c}"/>`
const stamp=(x,y,rotation,scale,art)=>`<g transform="translate(${x} ${y}) rotate(${rotation}) scale(${scale})">${art}</g>`
const repeat=(count,fn)=>Array.from({length:count},(_,n)=>fn(n)).join('')
const flower=(c,eye)=>repeat(6,j=>stamp(0,0,j*60,1,dot(0,-14,12,c)))+dot(0,0,8,eye)
const glint=c=>shape('M0 -26 Q2 -3 20 0 Q2 2 0 26 Q-2 2 -20 0 Q-2 -3 0 -26Z',c)
const sprig=(leaf,vein)=>line('M34 20Q-15 -74 3 -218',vein,4)+repeat(7,i=>
  stamp(12-i*3,-18-27*i,(i%2?-1:1)*(63-3*i),1-i*.05,
    shape('M0 0 Q-41 -31 -2 -112 Q40 -67 0 0Z',leaf)+line('M0 -2L-3 -96M-2 -35L13 -59M-2 -56L-12 -70',vein,2)))
const pencil=(c,b)=>shape('M22 8H370L450 24L370 40H22Q9 37 9 24T22 8',ink,.16)+
  shape('M362 -17L440 0L362 17Z','#f8c086')+shape('M412 -6L440 0L412 6Z',b)+
  shape('M7 -17H365Q353 -7 365 -5Q355 3 365 7Q353 12 365 17H7Z',c)+
  shape('M5 6H365Q354 13 365 17H5Z',b)+line('M38 -10H336',cream,3,.65)+
  shape('M-13 -17H16V17H-13Q-26 0 -13 -17Z','#fd8978')+shape('M10 -17H35V17H10Z',cream)+
  line('M15 -16V16M29 -16V16',mint,3)
const tape=(c,w=175)=>shape(`M-4 0H${w}l-7 10 8 6-8 8 6 8-8 5 7 9H-7l7-8-7-7 9-8-9-8 7-8Z`,c,.86)+
  repeat(9,i=>line(`M${i*18+7} 39l14 -31`,cream,3,.48))
const tree=(c,t)=>line('M0 -44L3 36',t,4)+shape('M-24 6Q-28 -49 -4 -86Q24 -47 24 3Q16 16 -24 6Z',c)+
  line('M2 7L-4 -57M0 -17L-12 -31M-2 -33L6 -51',t,2)


function journey(){
  const art=shape('M8 1H820V557H8Z','url(#sky)')+
    dot(522,183,86,'#ffb153')+dot(522,183,71,'#ed6a40')+
    shape('M-7 161Q148 96 307 202T599 208Q737 152 845 104V555H-7Z',mint)+
    shape('M-6 183Q75 135 188 221Q349 328 522 252Q705 147 829 187V558H-6Z','#5c9e91')+
    shape('M-4 260C166 285 218 154 422 265C655 382 690 238 824 276V558H-4Z','#8fb55b')+
    shape('M-5 337Q69 292 265 327T584 320Q732 268 828 307V561H-5Z',pine)+
    shape('M-8 423C255 286 274 552 545 412Q723 312 825 363V559H-8Z',ink)+
    shape('M521 238C418 260 569 252 408 286C279 315 482 326 524 344C564 380 179 371 211 488Q215 523 261 569H495Q219 431 486 400C806 338 344 333 442 297C572 261 452 264 521 238Z','#ffdf94')+
    line('M511 242C447 258 553 250 422 292C320 321 547 323 561 357C567 403 99 392 367 570',cream,4,.77)+
    stamp(93,233,-11,1.17,tree(ink,pine))+stamp(139,237,-2,.73,tree(pine,ink))+
    stamp(675,300,8,1.23,tree(ink,mint))+stamp(706,308,5,.88,tree(ink,lemon))+
    stamp(129,372,-10,1.61,tree('#2b7c68',ink))+
    stamp(69,374,-7,1.27,tree('#50854b',ink))+
    repeat(23,i=>stamp(i%2?38+(i*67)%135:528+(i*93)%245,421+i%6*23,(i*33)%55-28,.35+i%3*.1,
      line('M0 46L-3 -6',mint,5)+stamp(-3,-7,0,.65,flower([coral,lemon,cream][i%3],ink))))+
    line('M203 91Q223 89 234 107Q245 87 266 87M272 61Q283 61 291 71Q301 56 315 60',ink,5)+
    line('M301 148H412M122 134H225M165 119H272M638 107H712',cream,7)+
    stamp(352,110,12,.63,glint(cream))+stamp(611,62,0,.57,glint(coral))
  return `<g clip-path="url(#paint)">${art}</g>`
}

function herbarium(){
  const ginkgo=shape('M0 3C-18 -47 -150 -57 -129 -106Q-99 -163 -62 -159Q-9 -174 0 -109Q5 -179 42 -162Q111 -170 139 -106Q160 -72 87 -57Q24 -37 0 3',pine)+
    line('M0 0Q0 53 -28 102',pine,6)+repeat(25,i=>{const t=i-12
      return line(`M0 0Q${t*3} -53 ${t*10} ${-132+Math.abs(t)*3}`,cream,1.5,.56)})
  const bookmarks=repeat(3,i=>stamp(118+i*262,265,[12,-3,-12][i],1,
    shape('M-93 -202H110V248H-93Z',ink,.16)+shape('M-110 -215H100V233H-110Z',[cloud,'#f9da8e','#f3b797'][i])+
    dot(-5,-181,12,cream)+line('M-5 -181Q-31 -244 14 -242Q42 -239 0 -183',rust,5)+
    (i===1?stamp(0,108,-23,1.1,sprig(pine,cream)):stamp(-6,63,i?-22:16,.7,ginkgo))))
  return bookmarks
}
function sketch(notes){
  const petals=stamp(343,459,-21,1.48,sprig(pine,ink))+stamp(449,462,28,1.56,sprig(mint,pine))+
    stamp(337,203,16,2.78,flower(coral,ink))+stamp(510,162,-9,1.97,flower(lemon,ink))+
    stamp(430,326,7,1.65,flower(cream,coral))
  const envelope=shape('M137 208H684V499H137Z','#f2a85d')+shape('M137 208L409 43L684 208Z',lemon)+
    petals+shape('M137 208L407 408L684 208V499H137Z','#f9cc84')+
    shape('M137 499L394 313Q408 302 429 312L684 499Z','#ffe2a2')+stamp(411,336,24,1.47,flower(coral,cream))
  return dot(409,261,239,cloud)+(notes?envelope:petals)+
    stamp(201,132,-11,1.2,glint(lemon))+stamp(684,128,8,.7,glint(coral))+
    stamp(86,301,15,.76,glint(pine))+stamp(730,358,-11,.87,glint(ink))
}

const paper=shape('M-56 -44L867 -48L873 615L-50 610Z',ink,.14)+
  shape('M-64 -60L863 -61L869 608L-59 599Z',cream)+
  (scene==='trail'?journey():scene==='print'?herbarium():sketch(scene==='note'))+
  stamp(70,-100,-7,1,tape(coral))+stamp(616,563,9,1,tape(lemon))
const table=shape('M0 0H1500V1000H0Z','#80b5ae')+
  repeat(9,i=>line(`M${120*i} 0L${120*i+760} 1000`,cream,2,.17))+
  shape('M90 0H930L1500 783V1000H843Z',cream,.21)+
  shape('M1080 0H1272L1500 316V578Z',cream,.18)+
  stamp(792,525,6,1,shape('M-443 -331H461V332H-443Z',pine,.32)+
    shape('M-457 -348H455V320H-457Z','#f5c781')+shape('M-456 258H453V293H-456Z',coral))+
  stamp(310,249,-5,1,paper)+
  stamp(74,320,-4,1.65,sprig(ink,pine))+stamp(44,292,52,1.52,sprig(pine,mint))+
  stamp(1420,946,-43,1.13,sprig(pine,mint))+
  stamp(1432,97,115,1.27,pencil(lemon,rust))+stamp(1518,177,119,1.12,pencil(coral,ink))+
  stamp(199,560,14,1.7,flower(cream,lemon))+stamp(154,451,-9,1.13,flower(lemon,ink))+
  stamp(245,492,-12,1,glint(cream))+stamp(1051,122,-13,.82,glint(cream))+
  stamp(30,965,-18,.98,pencil(blue,ink))+
  stamp(1172,726,-14,1.35,dot(0,5,50,ink)+dot(0,0,50,cream)+dot(0,0,44,coral)+
    shape('M1 28C-60 -15 -14 -35 0 -15C18 -46 56 -7 1 28',cream))
const svg=`<svg xmlns="http://www.w3.org/2000/svg" width="1500" height="1000" viewBox="0 0 1500 1000">
<defs><clipPath id="paint"><path d="M0 9L326 4L812 7L818 326L815 547L6 551Z"/></clipPath>
<linearGradient id="sky" x2="0" y2="1"><stop stop-color="#c6e6dc"/><stop offset=".45" stop-color="#ffe6ac"/></linearGradient></defs>
${table}</svg>`
sharp(Buffer.from(svg)).png().toBuffer().then(data=>process.stdout.write(data))
