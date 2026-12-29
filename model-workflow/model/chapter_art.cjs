// Small inline illustrations for the Word importer. The SVGs contain no type,
// external assets, user-provided paths or links. Units are half the output pixels.
const canvas = (height, body) => '<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="'+(height*2)+'" viewBox="0 0 540 '+height+'"><g stroke-linejoin="round" stroke-linecap="round">'+body+'</g></svg>'
const shape = (d, fill, stroke='none', w=1.6) => `<path d="${d}" fill="${fill}" stroke="${stroke}" stroke-width="${w}"/>`
const line = (d, color, w) => shape(d,'none',color,w)
const dot = (x,y,r,fill) => `<circle cx="${x}" cy="${y}" r="${r}" fill="${fill}"/>`
const at = (x,y,body,s=1,angle=0) => `<g transform="translate(${x} ${y}) rotate(${angle}) scale(${s})">${body}</g>`
const sparkle = (x,y,r,color) => at(x,y,shape('M0-10 Q1-1 8 0 Q1 1 0 10 Q-1 1-8 0 Q-1-1 0-10',color),r/10)
const trail = (d,c) => `<path d="${d}" fill="none" stroke="${c}" stroke-width="1.8" stroke-dasharray="2 6"/>`
const white = '#ffffff'

function night(index, thin, end) {
  const ink='#303961', blue='#656DA6', pale='#BCC2E1', gold='#EC9856', light='#FFCE88'
  const star = (x,y,s) => sparkle(x,y,s,gold)
  const moon = (x,y,r,phase) => at(x,y,[
    shape('M6-13 A15 15 0 1 0 13 8 A14 14 0 0 1 6-13', light,ink,1.6),
    dot(0,0,15,ink)+shape('M0-15A15 15 0 0 1 0 15Z',light)+dot(6,-5,2,gold)+dot(4,6,3,gold),
    dot(0,0,15,light)+dot(-6,-5,3,gold)+dot(-8,2,1.5,gold)+dot(4,7,2.5,gold)
  ][phase],r/15)
  if (end) return canvas(28,line('M65 15H229M311 15H475',pale,1.3)+
    line('M245 20L271 12M257 23L272 18',gold,1.5)+sparkle(278,12,11,blue)+dot(293,9,2,gold))
  if (thin) return canvas(38,
    line('M68 23Q130 8 215 19M325 19Q410 8 472 23',pale,1.3)+
    dot(215,19,2.6,blue)+dot(325,19,2.6,blue)+star(232,12,5)+star(306,25,5)+
    at(270,19,moon(0,0,13,index),1,index===1?-20:0)+dot(246,25,1.8,blue)+dot(293,12,1.8,blue))
  const sky = dot(177,28,1.8,blue)+dot(367,18,2,gold)+star(389,37,5)+star(152,45,6)
  const ripple = line('M105 61H193M351 61H429M151 67H228M319 67H386M213 73H260M293 73H334',pale)
  if (index===0) {
    // A side-on refractor: objective at the upper left, finder, focus tube and mounting.
    const telescope = line('M0 2L-16 32M0 2V32M0 2L18 32',ink,3)+
      line('M-11 22H12',blue,2)+
      at(0,0,shape('M-37-11H13V3H-37Z',white,ink,2.2)+
        shape('M-36-3H12V2H-36Z',pale)+shape('M-42-13H-34V5H-42Z',blue,ink,2)+
        shape('M-9-11H-3V3H-9Z',gold,ink)+shape('M13-8H25V0H13Z',blue,ink,2)+
        line('M25-4H30V-10H34M-18-16H-2M-10-16V-11',ink,3),1,24)+
      dot(0,4,6,ink)+dot(0,4,2.6,light)
    return canvas(78,sky+
      trail('M92 57Q171-3 254 21M326 20Q380 17 448 55',pale)+
      moon(222,23,16,0)+star(196,42,6)+star(248,9,4)+sparkle(348,39,9,blue)+
      shape('M130 62Q217 57 267 62T407 60Q344 71 271 68T130 62',pale)+
      line('M203 65Q276 62 351 65',ink,2.3)+at(293,32,telescope)+
      line('M239 62l-5-9m6 8 5-6m78 7 4-11m-3 11 9-5',blue,2))
  }
  if (index===1) {
    const dome=shape('M-21 0V-12A21 21 0 0 1 21-12V0',blue,ink,2)+
      shape('M-17-12C-17-20-10-32 1-32Q-7-24-7-12Z',pale)+
      line('M-2-12L11-32L19-28L8-12',ink,4)+
      shape('M-24-11H24V1H-24Z',ink)+line('M-26-12H26',ink,3)+
      line('M-15-7v4m6-4v4m7-4v4m14-4v4m6-4v4',light,2.8)
    return canvas(78,sky+ripple+dot(292,32,24,light)+
      shape('M118 59Q206 35 255 47T362 43L425 59Z',pale)+
      shape('M143 60L208 48L256 56L320 46L409 60Z',blue)+
      at(237,56,dome)+shape('M159 61Q231 48 276 57T374 60Z',ink)+
      star(206,18,6)+star(321,15,5)+sparkle(345,27,7,blue)+
      line('M272 62H312M282 67H305M287 73H297',gold,2.7))
  }
  const bicycle=dot(-10,0,7,ink)+dot(-10,0,5.5,white)+dot(10,0,7,ink)+dot(10,0,5.5,white)+
    line('M-10 0L-4-9L1 0H-10M1 0L7-9H-4M-5-13L1 0M-9-13H-3M10 0L6-14L10-15',ink,1.8)
  return canvas(78,sky+ripple+star(260,15,5)+sparkle(189,21,6,blue)+
    moon(324,25,15,0)+shape('M112 60Q160 53 195 56Q276 36 342 52L421 60Z',pale)+
    shape('M161 60Q268 29 378 60H317Q269 35 224 60Z',ink)+
    line('M165 53Q269 22 374 53M187 47V55M211 42V50M235 38V47M260 37V43M286 37V45M312 39V48M337 43V51M360 50V55',blue,2)+
    line('M229 42V18M224 18H234',ink,2.6)+dot(229,14,5,light)+
    at(285,31,bicycle,.93,3)+line('M241 60H285M270 65H300M248 70H267',gold,2.4))
}

function paper(index, thin, end, ink, accent) {
  const blue='#7B9CBE', pale='#CEDFEC', gold='#FFBF57'
  const plane = shape('M-32-3L33-15L-9 4Z',white,ink,2)+shape('M-9 4L33-15L-7 17Z',blue,ink,2)+
    shape('M-7 17L-1 6L18 13L33-15L-1 6Z',gold,ink,2)+shape('M-1 6L18 13L33-15Z',white,ink,2)
  const pencil = shape('M-49-7H26L47 0L26 7H-49Z',gold,ink,2)+line('M-36 0H24',white,2)+
    shape('M26-7L47 0L26 7L22 0Z','#FFE6C8',ink)+shape('M38-3L47 0L38 3Z',ink)+
    shape('M-51-7H-39V7H-51Z',accent,ink)+shape('M-39-7H-33V7H-39Z',white,ink)
  const book = shape('M-35-15L-6-11L-1-16L33-20V18L-1 23L-35 19Z',blue,ink,2.5)+
    shape('M-31-20Q-11-22 0-15Q14-25 31-24V13Q18 12 0 18Q-14 12-31 13Z',white,ink,2)+
    line('M0-15V18M-24-11L-8-9M-24-4L-12-3M-24 3L-18 4',ink,1.5)+
    dot(19,-11,4,gold)+shape('M5 8L12-3L16 0L24-6L26 4Z',accent)
  if(end) return canvas(28,trail('M88 14H220Q244 16 254 8M297 14H452',blue)+at(273,11,plane,.5,-8))
  if(thin) return canvas(38,line('M95 21H226M314 21H445',blue,1.5)+
    at(270,18,[pencil,plane,book][index],[.52,.71,.57][index],[-23,-7,-8][index])+
    dot(235,21,2.5,accent)+dot(305,21,2.5,accent))
  const decoration=sparkle(198,22,7,accent)+dot(216,45,3,gold)+sparkle(351,38,8,ink)+
    shape('M163 39l-8 3-3-9 8-3Z',blue)+at(383,21,line('M-4-6L4 6M-4 6L4-6',gold,3))
  const background = shape('M135 55Q207 34 241 46T405 51Q309 77 243 65T135 55Z',pale)
  if(index===0)return canvas(78,background+decoration+
    line('M142 59Q181 47 225 58T306 57C347 50 341 67 326 69Q267 79 233 65',accent,2.4)+
    at(274,35,pencil,1.14,24)+line('M322 46l14-4M320 51l10 3',ink,2))
  if(index===1)return canvas(78,decoration+
    trail('M74 49Q132 27 177 54C261 97 231 2 209 40C187 80 294 42 309 33',ink)+
    at(328,30,plane,1.22,-11)+sparkle(430,39,5,accent))
  return canvas(78,background+decoration+at(265,37,book,1.22,-10)+at(314,43,pencil,.58,-53))
}

// A path turning twice through the same hills as the built-in folio illustration.
function footpath(index, thin, end, ink, accent) {
  const blue='#254FA1', green='#177F75', golden='#FFBD38', paper='#FFF3D5'
  const flower = (x,y,scale,angle) => at(x,y,
    shape('M-2-6C-14-19 7-23 5-8C16-21 21-1 8-1C23 3 10 17 4 6C10 21-10 21-5 6C-18 17-21-2-8-1C-21-8-7-17-2-6Z',golden)+
    dot(0,0,3.4,accent),scale,angle)
  if (end) return canvas(42,flower(270,21,.94,9)+flower(240,23,.45,-18)+flower(301,19,.54,25))
  if (thin) return canvas(40,trail('M123 21C182 20 183 10 237 20M302 23C348 30 361 13 417 19',ink)+
    flower(270,20,.92,0))
  const hills = dot(301,24,20,golden)+
    shape('M106 62Q148 60 189 35C240 3 284 46 326 43Q366 35 402 60C302 68 195 66 106 62Z',blue)+
    shape('M85 63C166 23 211 70 275 50Q357 17 454 62Q321 74 85 63Z',green)+
    shape('M201 69C166 50 355 54 267 42Q242 37 260 35Q256 37 270 39C400 57 233 54 244 70Z',paper)+
    line('M355 64q0-12 6-25M382 64q-4-6-1-16',ink,2.1)+flower(362,39,.65,21)+flower(382,48,.42,-6)
  return canvas(78,at(270,0,at(-270,0,hills),index===1?.86:1)+sparkle(156,29,6,accent)+sparkle(397,18,5,ink))
}

// Warm contact prints for photography societies. The frames are abstract
// drawings, never miniature reproductions of somebody else's photograph.
function photography(index, thin, end, ink, accent) {
  const teal='#24645E',blue='#123E50',brick='#B94427',ivory='#FFF4D6',pale='#B3D0C0',honey='#EAA84E'
  const frame=(x,y,w,h,r,fill,stroke='none',width=1.6)=>
    '<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="'+r+'" fill="'+fill+'" stroke="'+stroke+'" stroke-width="'+width+'"/>'
  const view=(x,y,scale,angle)=>at(x,y,
    frame(-26,-21,52,45,1.3,white,blue,1.8)+frame(-22,-17,44,32,0,pale)+dot(10,-8,5,honey)+
    shape('M-22 6L-9-8L12 15H-22Z',teal)+shape('M-8 15L7 0L22 11V15Z',brick)+line('M-20 19H-13',blue,1.3),scale,angle)
  const cam=frame(-31,-16,62,36,4,ivory,blue,2)+shape('M-29-15H29V7H-29Z',teal)+
    shape('M-12-16L-8-23H9L13-16Z',blue)+frame(-24,-21,9,4,1,brick,blue)+frame(18,-11,8,5,1,white)+
    dot(0,1,16,blue)+dot(0,1,13,ivory)+dot(0,1,10,teal)+dot(0,1,7,blue)+dot(-3,-3,2.3,white)
  if(end)return canvas(28,
    line('M69 14H237M303 14H471',pale,1.7)+line('M251 5H246V11M246 18V23H251M289 5H294V11M294 18V23H289',ink,1.7)+
    dot(270,14,8,ink)+dot(270,14,5.3,white)+dot(270,14,3.5,accent))
  if(thin)return canvas(38,line('M60 20H232M308 20H480',pale,1.6)+
    dot(236,20,2,brick)+dot(304,20,2,brick)+
    (index===1?view(270,18,.62,-7):index===0?at(270,19,cam,.58):view(262,17,.45,-10)+view(277,19,.51,9)))
  const frameMarks=line('M150 57V66H166M374 14H390V24M150 24V14H166M374 66H390V57',teal,2)
  if(index===0)return canvas(78,frameMarks+trail('M158 48Q200 60 221 43M320 39Q350 18 381 28',teal)+
    view(223,38,.79,-10)+view(315,42,.8,10)+at(270,42,cam,1.2)+sparkle(297,11,6,brick)+dot(206,12,2.2,honey))
  if(index===1)return canvas(78,frameMarks+
    shape('M177 61Q211 25 240 43T347 29L369 61Z',pale)+dot(331,23,13,honey)+
    line('M188 62H352',blue,2)+shape('M225 61V33H310V61Z',brick,blue)+
    shape('M218 33L268 12L317 33Z',ivory,blue)+line('M232 33H302M223 65H311',blue,2)+
    shape('M257 61V48A10 10 0 0 1 277 48V61Z',ivory,blue)+
    frame(234,40,11,17,1,teal,blue)+frame(291,40,11,17,1,teal,blue)+
    dot(337,42,11,teal)+line('M337 42V61',blue,2.4)+dot(201,43,14,teal)+line('M201 40V61',blue,2.4))
  return canvas(78,frameMarks+line('M165 23Q263 35 375 23',blue,1.8)+
    view(218,43,.75,6)+view(270,45,.8,-3)+view(321,42,.75,-7)+
    [218,270,321].map((x,i)=>frame(x-2,i===1?24:21,4,11,1,honey,blue,1.1)).join(''))
}

function makeChapterArt(topic, style, stage, ink, accent) {
  if (!['moon','paper','trail','film'].includes(topic) || !['scene','slim'].includes(style) ||
      !['0','1','2','end'].includes(stage)) throw new Error('未知章节图案')
  const paint = topic==='moon' ? night : topic==='trail' ? footpath : topic==='film' ? photography : paper
  return paint(Number(stage),style==='slim',stage==='end',ink,accent)
}
module.exports=makeChapterArt
