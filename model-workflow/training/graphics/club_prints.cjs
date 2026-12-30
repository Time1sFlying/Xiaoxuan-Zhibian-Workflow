// Original spot-colour compositions for the offline library. Generated once,
// with no model, fonts, stock images, remote calls, or material from a plan.
// node training/graphics/club_prints.cjs themes
const fs=require('node:fs'), path=require('node:path'), {createHash}=require('node:crypto')
const sharp=require(require.resolve('sharp',{paths:[__dirname,path.join(require('node:os').homedir(),
  '.cache/codex-runtimes/codex-primary-runtime/dependencies/node')]}))
const {sin,cos,PI}=Math, end=2*PI
const each=(n,fn)=>Array.from({length:n},(_,i)=>fn(i)).join('')
const pathD=(d,f)=>`<path d="${d}" fill="${f}"/>`
const line=(d,c,w,r='round')=>`<path d="${d}" fill="none" stroke="${c}" stroke-width="${w}" stroke-linecap="${r}" stroke-linejoin="round"/>`
const circle=(x,y,r,c)=>`<circle cx="${x}" cy="${y}" r="${r}" fill="${c}"/>`
const ellipse=(x,y,rx,ry,c)=>`<ellipse cx="${x}" cy="${y}" rx="${rx}" ry="${ry}" fill="${c}"/>`
const ring=(x,y,r,c,w)=>`<circle cx="${x}" cy="${y}" r="${r}" stroke="${c}" stroke-width="${w}" fill="none"/>`
const box=(x,y,w,h,c,r=0)=>`<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${c}" rx="${r}"/>`
const mount=(x,y,angle,inner,s=1)=>`<g transform="translate(${x} ${y}) rotate(${angle}) scale(${s})">${inner}</g>`
const clip=(shape,inner)=>'<defs><clipPath id="cut">'+shape+'</clipPath></defs><g clip-path="url(#cut)">'+inner+'</g>'
const spark=(x,y,r,c)=>mount(x,y,0,pathD("M0 -100 Q6 -7 85 0 Q6 7 0 100 Q-6 7 -85 0 Q-6 -7 0 -100Z",c),r/100)
const burst=(x,y,r,n,c)=>mount(x,y,0,pathD('M'+Array.from({length:n*2},(_,i)=>{
  const t=end*i/(n*2), R=i%2?r*.73:r
  return (R*sin(t)).toFixed(1)+' '+(R*cos(t)).toFixed(1)
}).join(' L')+'Z',c))
const dots='url(#dots)', paperDots='url(#light)', hatch='url(#hatch)'
const field=c=>box(0,0,1200,800,c)
const palette={
  petrol:['#113D45','#A43928','#FFF8DE','#FFA02A','#5FB39B'],
  berry:['#482044','#9B2842','#FFF4E2','#FFB646','#F56559'],
  ocean:['#102C5E','#AC321B','#FFFADD','#FF9B33','#49AACD'],
  clay:['#34224A','#AA3C24','#FFF6DF','#F1AB4D','#82B5AA'],
  track:['#123D38','#A62F1C','#FFFBE1','#FFD543','#76B680'],
  indigo:['#1D2859','#95365E','#FCF4DD','#FFC759','#8E93F0']
}
const rows=[]
function art(key,label,alt,pal,fn){
  const [ink,accent,paper,sun,light]=palette[pal]
  const c={i:ink,a:accent,p:paper,y:sun,b:light,r:'#F14C30',w:'#FFFFF4'}
  const defs=`<defs>
    <pattern id="dots" width="7" height="7" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1.6" fill="${ink}"/></pattern>
    <pattern id="light" width="9" height="9" patternUnits="userSpaceOnUse"><circle cx="4" cy="4" r="1.85" fill="${paper}"/></pattern>
    <pattern id="hatch" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(35)"><rect x="0" width="2" height="7" fill="${ink}"/></pattern>
  </defs>`
  const svg='<svg xmlns="http://www.w3.org/2000/svg" width="1500" height="1000" viewBox="0 0 1200 800">'+defs+field(paper)+fn(c)+'</svg>'
  rows.push({key:'print_'+key,label,alt,colors:palette[pal],svg})
}

// One large object, drawn at a recognisable angle. The 3:2 drawing also
// survives a centred square social thumbnail. No dates or numbers are faked.
art('radio','寻波','从折起的地图上寻找信号源，接收机旁是一圈圈向外展开的波纹。','ocean',({i,b,y,r,p})=>{
  const city=each(17,j=>line(`M-90 ${j*50} l480 -70 280 50 430 -110`,p,4))+
    each(16,j=>line(`M${j*73} 0v330l80 115v430`,p,3))
  const tuner=box(-144,-210,310,450,i,32)+box(-154,-230,310,454,r,32)+
    box(-121,-190,245,143,i,14)+box(-105,-171,213,104,y,8)+
    each(23,j=>box(-96+j*8.7,-155,3,j%5?17:34,i))+
    line('M-22 -76L14 -149',r,6)+circle(-22,-77,9,i)+
    each(13,j=>box(-113,-17+j*16,123,6,i,3))+
    circle(72,40,45,i)+circle(68,34,35,p)+line('M64 29L82 11',i,6)+circle(74,145,16,y)
  return field(b)+city+pathD('M0 640L330 390L587 652L1200 409V810H0Z',i)+
    each(7,j=>ring(812,256,62+57*j,i,6))+circle(812,256,53,r)+circle(812,256,21,p)+
    line('M332 772L572 697L727 633L824 387',y,12)+
    mount(455,476,-16,line('M126 -175L126 -504',i,15)+circle(126,-504,15,i)+tuner)+
    pathD('M850 518L961 471V627L850 684Z',r)+pathD('M850 518L746 472V626L850 684Z',p)+
    pathD('M746 472L850 518L746 626Z',r)+pathD('M850 518L961 471L850 684Z',p)
})
art('circuit','硅片一角','圆形晶圆上的方格、芯片引脚和拐弯的电路线。','indigo',({i,b,y,p,r})=>{
  const traces=each(9,j=>line(`M${-j*35+310} -100V${54+j*26}l-134 134v586`,b,9)+circle(176-j*35,222+j*26,11,y))
  const side=each(8,j=>line(`M${-139+j*39} 146v78`,p,17,'butt'))
  const chip=each(4,j=>mount(0,0,j*90,side))+box(-177,-177,354,354,i,12)+
    box(-148,-148,296,296,y,5)+box(-129,-129,258,258,i,3)+
    each(8,j=>line(`M${-104+j*30} -96v${26+(j%3)*14}l28 28v45`,b,6))+circle(-89,86,19,r)+spark(76,62,51,p)
  return field(i)+traces+mount(1200,810,180,traces)+circle(568,428,345,b)+
    clip(circle(568,428,345,i),mount(568,428,27,each(12,j=>each(12,k=>box(-380+64*j,-380+64*k,60,60,
      [p,y,r,b,p,p,b][(j+2*k+(k%4))%7])))))+ring(568,428,360,p,5)+mount(669,414,-14,chip)+
    spark(175,598,70,y)+spark(996,144,58,p)+spark(1060,194,22,r)
})
art('basket','擦板入网','斜线球场上，一只橙色篮球落向白色篮网。','ocean',({i,b,p,r,y})=>{
  const ball=circle(0,0,201,r)+clip(circle(0,0,201,i),circle(155,88,226,dots)+
    line('M-230 0Q-10 52 220 -28M-88 -208Q-213 9 -65 216M15 -209Q-31 125 70 205M191 -215Q-24 4 215 173',i,13))
  return field(b)+pathD('M0 650L1200 83V800H0Z',i)+
    line('M-30 210L322 27M20 260L232 149M0 802L1240 235',p,8)+
    pathD('M755 89L1298 -30L1223 340L755 402Z',p)+line('M822 388V209L1032 178V355',r,16)+
    mount(621,425,-8,each(10,k=>line(`M${-220+47*k} 0Q${-215+50*k} 72 ${-71+24*k} 260M${-225+47*k} 0 Q${-230+44*k} 65 ${-168+25*k} 260`,p,7))+
    line('M-257 -4H238',r,28))+mount(478,247,-19,ball)+
    spark(208,477,61,y)+spark(286,518,28,y)
})
art('badminton','落在界内','奶白的羽毛球从球拍的细线前掠过，背景是球场边线。','track',({i,b,p,r,y})=>{
  const racquet=box(-25,197,50,410,y)+line('M0 247V642',i,13)+
    clip(ellipse(0,0,219,250,p),ellipse(0,0,219,250,b)+each(19,j=>line(`M${-240+26*j} -275V270M-236 ${-244+28*j}H238`,p,3)))+
    `<ellipse cx="0" rx="219" ry="250" stroke="${i}" stroke-width="36" fill="none"/><ellipse cx="0" rx="219" ry="250" stroke="${y}" stroke-width="15" fill="none"/>`
  const feather=each(7,j=>mount(0,0,-21+j*7,
    pathD('M0 3Q-19 -190 -37 -305Q-34 -370 0 -416Q36 -382 38 -310Z',p)+line('M0 0V-381',b,3)))+
    pathD('M-88 -192Q0 -141 88 -192L81 -173Q0 -126 -81 -173Z',i)+
    pathD('M-76 -134Q0 -89 76 -134L65 -57H-65Z',p)+box(-68,-86,136,47,i)+
    pathD('M-66 -40H66V1A66 66 0 0 1 -66 1Z',r)+line('M-44 -6Q-46 22 -24 31',y,9)
  return field(i)+pathD('M0 0H800L280 800H0Z',b)+line('M0 185H508L103 810M1095 0L560 810',p,13)+
    mount(810,399,39,racquet,1.13)+mount(357,517,48,feather,1.22)+spark(223,578,62,y)+spark(260,656,24,p)
})

art('library','借阅处','错落的书脊围着一本斜放的书，书签从书页间探出来。','petrol',({i,a,y,p,b,r})=>{
  const tome=(x,h,w,c,d,style,angle=0)=>mount(x,674,angle,
    box(8,-h+24,w,h,i,9)+box(-3,-h,w,h,c,8)+box(5,2-h,6,h-12,dots)+
    box(0,-h+26,w-3,10,d)+box(0,-h+45,w-3,3,d)+
    (style?box(19,-h+76,w-42,120,d,5)+each(4,j=>box(33,-h+90+j*23,w-70,5,c)):spark(w/2-1,137-h,29,d))+
    each(3,j=>box(0,-86+j*14,w-3,5,d)))
  return field(b)+circle(925,249,227,y)+box(0,541,1200,200,i)+
    tome(90,482,116,y,i,1)+tome(210,571,130,p,i,0)+tome(340,444,100,r,p,1)+
    tome(441,496,135,i,y,0)+tome(593,562,119,p,r,1,17)+
    each(3,j=>mount(799,593-89*j,j===1?-3:0,
      box(-10,0,363,89,[y,r,i][j],25)+box(11,13,344,61,p,21)+
      line('M42 33H337M46 52H331',a,2)))+
    pathD('M929 443H1003V579L965 551L929 579Z',r)+
    box(0,675,1200,37,p)+box(0,712,1200,88,i)+box(0,712,1200,23,dots)+spark(1020,114,50,p)
})
art('paper','一纸花窗','镂空团花叠在折纸和剪下的小花瓣上。','berry',({i,b,y,p,r,a})=>{
  const petal=pathD('M0 0Q-116 -158 -72 -230Q-37 -292 0 -302Q37 -292 72 -230Q116 -158 0 0Z',p)+
    pathD('M0 -58Q-60 -186 0 -252Q60 -186 0 -58Z',r)+circle(0,-184,15,i)
  const flower=each(8,j=>mount(0,0,45*j,petal))+each(8,j=>mount(0,0,45*j+22.5,
    pathD('M-31 -124L0 -192L31 -124L0 -79Z',p)+circle(0,-211,11,y)))+circle(0,0,85,p)+
    circle(0,0,63,i)+each(8,j=>mount(0,0,j*45,ellipse(0,-35,9,21,y)))+circle(0,0,13,r)
  return field(y)+pathD('M0 0H610L0 610Z',p)+pathD('M639 800L1200 240V800Z',b)+
    mount(603,411,-12,box(-329,-306,672,635,i)+box(-346,-325,676,642,r)+box(-346,-325,344,642,a)+flower)+
    mount(1046,217,25,flower,.36)+mount(123,621,-40,flower,.25)+
    each(7,j=>mount(39+30*j,247-j*20,29+25*j,ellipse(0,0,10,22,[r,i,a][j%3])))
})
art('joinery','木件相扣','三组错开的榫卯木条，像一幅拆解示意画。','clay',({i,p,y,b,r,a})=>{
  const joint=(face,edge,shade)=>pathD('M-85 -78L0 -126L85 -78V85L0 131L-85 85Z',shade)+
    pathD('M-68 -62V-312L0 -351L68 -312V-62L0 -20Z',face)+
    pathD('M0 -272L68 -312V-62L0 -20Z',edge)+pathD('M-68 -312L0 -351L68 -312L0 -272Z',shade)+
    pathD('M-68 -125L-31 -104V-162L0 -144V-22L-68 -61Z',shade)+
    pathD('M-68 62L0 100L68 62V313L0 352L-68 313Z',face)+
    pathD('M0 100L68 62V313L0 352Z',edge)+pathD('M0 100L68 62V160L0 198Z',shade)+
    line('M-46 158V291M-35 -215V-285',shade,3)
  return field(p)+circle(605,410,333,b)+circle(604,410,321,paperDots)+
    mount(603,400,28,joint(y,a,p))+mount(603,400,-32,joint(r,i,y))+mount(603,400,88,joint(p,i,b))+
    pathD('M537 362L603 324L669 362L603 401Z',y)+pathD('M537 362L603 401V480L537 441Z',a)+
    pathD('M603 401L669 362V441L603 480Z',i)+spark(109,370,65,r)+spark(1077,500,38,i)
})
art('course','循迹','等高线之间的虚线路径连接几个圆点和一面双色标记。','track',({i,b,y,p,r})=>{
  const hill=(a,c)=>each(13,k=>mount(0,0,a+k*1.1,line('M-205 190 C-538 -90 -239 -521 20 -312 S615 -188 287 105 S47 421 -205 190Z',c,5),.2+k*.1))
  return field(b)+mount(41,83,22,hill(24,i))+mount(1089,748,15,hill(16,i))+
    pathD('M0 683L386 532L677 791L1205 307V148L695 600L395 391L0 574Z',p)+
    '<path d="M-91 583L314 315L604 561L875 238L1270 557" fill="none" stroke="#143C38" stroke-dasharray="25 15" stroke-width="12"/>'+
    circle(312,315,41,i)+circle(312,315,22,y)+circle(874,239,55,i)+circle(874,239,30,r)+
    mount(594,398,-7,line('M-115 220V-135',i,15)+box(-106,-132,240,211,p)+
      pathD('M-106 79L134 -132V79Z',r)+circle(-115,-145,18,y))+spark(718,73,36,p)
})
art('river','劈开波纹','一道长舟的剪影掠过层叠的波峰，前方有低悬的太阳。','petrol',({i,b,y,p,r})=>{
  const wave=c=>pathD('M-14 0Q65 84 140 0Q215 82 290 0Q365 82 440 0Q515 82 590 0Q665 82 740 0Q815 82 890 0Q965 82 1040 0Q1115 82 1190 0L1240 16V265H-14Z',c)
  return field(p)+circle(813,300,239,y)+circle(813,300,201,r)+
    pathD('M-5 381L240 138L535 349L648 236L790 329L1014 208L1236 335V604H-5Z',b)+
    pathD('M-5 381L240 138L535 349L648 236L790 329L1014 208L1236 335V604H-5Z',dots)+
    mount(0,355,0,wave(i))+mount(0,416,0,wave(p))+
    mount(551,471,-8,pathD('M-493 -105Q-231 38 427 -50L540 -104L454 31Q356 119 -321 91Q-443 53 -493 -105Z',r)+
      line('M-436 -44Q-197 64 427 -1L484 -38',y,17)+each(11,j=>circle(-296+j*60,42-3*j,9,i)))+
    each(4,j=>mount(0,506+j*72,0,wave([i,b,p,i][j])))+spark(137,232,36,y)+spark(965,577,51,p)
})
art('calendar','另约一天','两页无字日历与转向的箭头，表示安排有变。','indigo',({i,b,p,y,r})=>{
  const page=(paper,spiral)=>box(-185,-209,399,475,i,16)+box(-205,-232,400,467,paper,16)+
    box(-205,-232,400,95,spiral,16)+box(-205,-161,400,22,spiral)+
    each(4,j=>line(`M${j*95-149} -266v70`,i,20))+
    each(4,j=>each(5,k=>box(-166+k*70,-99+j*78,43,43,i,6)))
  return field(b)+circle(462,444,420,paperDots)+
    mount(391,362,-15,page(y,p),.94)+mount(818,430,11,page(p,r))+
    line('M114 492C137 684 365 773 580 628L773 506',i,84)+line('M109 483C130 672 357 759 575 614L778 488',r,57)+
    pathD('M654 415L923 386L823 632Z',r)+spark(1090,89,47,y)
})

art('crew','值班证','彩色证件挂绳、星形徽章和整齐的排班色块。','petrol',({i,b,y,p,r})=>{
  const layers=each(6,j=>line(`M-73 ${161+j*48} Q146 ${304+j*48} 284 ${280+j*48}T619 ${210+j*48}T1270 ${162+j*48}`,i,15))
  const tag=line('M-206 -612L-15 -233H25L215 -612',i,67)+line('M-206 -612L-15 -233H25L215 -612',y,46)+
    box(-202,-169,451,454,i,47)+box(-216,-193,447,448,p,42)+box(-69,-160,153,23,b,10)+
    box(-44,-241,97,99,r,17)+burst(-86,-20,87,12,r)+pathD('M-86 -83L-71 -39L-28 -39L-64 -9L-49 35L-86 8L-123 35L-109 -9L-143 -39L-101 -39Z',p)+
    each(4,j=>box(30,-77+j*36,j===1?73:138,13,i,4))+box(-165,104,342,7,i)+
    each(7,j=>box(-161+j*49,138,36,56,[i,b,r,y][j%4],3))
  return field(b)+layers+mount(610,425,17,tag,1.21)+spark(134,153,48,y)+spark(995,580,61,p)+circle(1060,513,9,r)
})
art('wheel','车铃响了','自行车轮辐、车架与一把扳手组成的平面图形。','track',({i,p,r,y,b})=>{
  const wheel=ring(0,0,218,i,32)+ring(0,0,192,p,9)+
    each(18,j=>mount(0,0,j*20,line('M-8 0L15 -194',i,4)))+circle(0,0,24,i)
  const wrench=pathD('M-62 -241Q-149 -163 -48 -71V143A90 90 0 1 0 46 143V-73Q135 -179 57 -241V-154L0 -119L-62 -154Z',p)+
    line('M0 -60V142',i,8)+pathD('M-44 190L0 168L44 190V236L0 260L-44 236Z',i)
  return field(y)+pathD('M0 628L1200 132V800H0Z',b)+
    mount(285,466,0,wheel)+mount(918,466,0,wheel)+
    line('M285 466L493 237L593 470L285 466M493 237L780 210L593 470M776 133L918 466',r,27)+
    line('M469 174L497 247M397 166H521M774 158L734 89H894',i,25)+circle(593,470,41,i)+
    mount(641,410,40,circle(0,0,219,i)+wrench,.94)+spark(1077,145,46,p)
})
art('fair','开摊啦','条纹遮阳棚、两面小旗和三种颜色的摊位。','berry',({i,b,y,p,r,a})=>{
  const booth=(a,c)=>box(-155,0,310,340,c)+box(-133,24,266,207,i)+
    each(4,j=>circle(-86+j*59,207,29,[b,p,r,y][j]))+
    each(7,j=>pathD(`M${-140+j*40} -133h40L${-125+j*50} 0q-25 48 -50 0Z`,j%2?p:a))+
    box(-173,227,346,28,p)+line('M-122 -136V-264',i,7)+pathD('M-118 -265L0 -224L-118 -184Z',a)+
    each(4,j=>box(-116+j*63,282,42,14,i))
  return field(y)+circle(781,342,276,r)+
    line('M-8 0Q598 363 1208 0',i,6)+each(11,j=>mount(47+j*110,28+152*sin(PI*j/10),25-5*j,
      pathD('M-33 0H33L0 66Z',[i,r,p,b][j%4])))+
    box(0,551,1200,249,i)+mount(150,456,0,booth(b,p),.77)+mount(1022,450,0,booth(a,b),.8)+
    mount(566,422,0,booth(r,b),1.26)+spark(297,240,39,p)+spark(865,322,30,p)
})
art('vinyl','留声','唱片转过几道彩色音轨，唱臂从画面右上方落下。','clay',({i,b,y,p,r})=>{
  const sleeve=box(-405,-366,764,756,r)+box(-384,-341,718,708,y)+circle(0,0,340,i)+
    each(12,j=>ring(0,0,177+j*13,b,2))+circle(0,0,142,r)+circle(0,0,109,y)+circle(0,0,26,i)+
    pathD('M-307 0A307 307 0 0 1 -184 -245L-118 -154A193 193 0 0 0 -193 0Z',paperDots)
  return field(b)+mount(479,426,11,sleeve)+box(919,0,281,800,i)+
    circle(1029,157,77,y)+circle(1029,157,50,r)+line('M1029 157L940 518L769 578',p,33)+
    mount(750,586,-20,box(-45,-33,103,67,y,6)+box(-66,-33,41,67,r))+spark(1099,605,51,p)
})
art('talk','话筒递过来','两只对话气泡中间是一支带支架的麦克风。','ocean',({i,b,p,r,y})=>{
  const mic=box(-153,-231,306,426,i,152)+box(-128,-211,256,336,y,122)+
    box(-128,-211,256,336,dots,122)+each(6,j=>box(-112,-134+j*36,223,12,i,5))+
    line('M-194 3V56C-194 309 194 309 194 56V3',i,24)+line('M0 257V474',i,30)+
    box(-47,351,94,39,p,6)
  return field(b)+circle(303,242,204,p)+pathD('M314 420L112 525L166 370Z',p)+
    circle(902,467,232,r)+pathD('M880 654L1118 743L1076 564Z',r)+
    each(3,j=>box(179,147+j*54,j===2?129:205,17,i,8))+
    each(3,j=>circle(822+j*70,453,17,p))+mount(582,362,-18,mic,1.07)+spark(948,151,56,y)
})
const nib=(i,c,p)=>pathD('M-99 -340H99V51L144 172L0 393L-144 172L-99 51Z',i)+
  pathD('M-80 -330H80V38H-80Z',c)+box(-69,-330,11,366,p)+
  pathD('M-89 93H89L122 166L0 353L-122 166Z',p)+circle(0,176,22,i)+line('M0 176V370',i,9)
art('draft','交稿日','铺开的稿纸、大号钢笔尖和一段延伸的墨线。','petrol',({i,b,y,r,p})=>
  field(i)+mount(418,387,-14,box(-251,-303,579,662,r)+box(-275,-325,577,654,p)+
    box(-207,-251,232,42,r)+each(9,j=>box(-215,-135+j*40,j%3===2?292:458,7,b,4)))+
  line('M33 764Q340 685 600 709T850 659Q782 610 508 656',y,16)+mount(792,266,32,nib(i,y,p),1.19)+
  spark(1040,448,75,p)+spark(1020,554,22,r))
art('quiz','翻开题册','一摞标着空方框的答题纸，铅笔指向待选的一行。','indigo',({i,b,y,r,p})=>{
  const sheet=box(-273,-298,544,616,i,18)+box(-278,-326,528,622,p,18)+
    box(-196,-264,178,45,i)+each(4,j=>box(-201,-163+j*107,68,68,i,6)+box(-194,-156+j*107,54,54,p,4)+
      box(-78,-147+j*107,j===2?193:254,13,i)+box(-78,-123+j*107,j===1?82:172,8,b))
  const pencil=box(-42,-303,84,508,y)+box(13,-303,29,508,r)+box(-42,-348,84,46,i)+
     pathD('M-42 205H42L0 334Z',p)+pathD('M-13 290H13L0 334Z',i)
  return field(b)+circle(348,352,314,y)+mount(594,394,13,box(-257,-329,540,657,r,12))+
    mount(530,403,-12,sheet)+mount(880,394,35,pencil)+spark(1015,643,60,p)+spark(179,544,42,r)
})
art('binding','翻过一页','四眼线装书摊开，卷起的书页上有一轮红日、山峦和飞鸟。','ocean',({i,b,y,r,p})=>{
  const board=box(-33,-263,409,584,i)+box(-37,-278,412,588,p)+
    each(3,j=>line(`M-36 ${291+j*6}H374`,b,2))+box(-49,-293,426,582,i)+
    box(52,-247,104,321,p)+line('M59 -240H149V67H59Z',b,3)+box(79,5,48,45,r)+
    each(5,j=>mount(103,28,72*j,ellipse(0,-10,4,7,p)))+circle(103,28,3,p)+
    each(4,j=>mount(317,-245+162*j,0,circle(0,0,14,b)+circle(0,0,10,i)+line('M2 0H59V18',p,7)))+
    line('M317 -292V288',p,7)+line('M275 -293V287',b,3)
  const sheet='M-444 -267 Q-322 -163 -211 -226 T29 -259 V262 Q-86 225 -204 275 T-444 254Z'
  const leaf=pathD(sheet,p)+clip(pathD(sheet,p),circle(-250,-38,100,r)+
    pathD('M-490 63L-343 -42L-223 93L-68 -63L53 43V340H-490Z',b)+
    pathD('M-492 198L-305 72L-176 184L-44 28L78 143V331H-492Z',i)+
    pathD('M-492 198L-305 72L-176 184L-44 28L78 143V331H-492Z',paperDots)+
    each(3,j=>mount(-191+46*j,-161+27*j,-16,pathD('M-35 -8Q-12 -11 0 3Q19 -11 34 -8Q13 -3 0 13Q-16 -4 -35 -8Z',i),1-j*.16)))+
    line('M-422 -232 Q-312 -145 -205 -209 T9 -243V231 Q-86 198 -204 253 T-422 239Z',i,4)+
    pathD('M-444 -267Q-390 -216 -357 -211V290Q-400 286 -444 254Z',dots)
  return field(b)+circle(312,374,356,y)+each(5,j=>ring(312,374,385+j*24,p,2))+
    mount(598,388,-10,box(-450,-200,485,523,i)+box(-446,-177,490,484,p)+
      each(3,j=>line(`M-445 ${288+j*7}H-11`,b,2))+board+mount(0,0,-4,pathD(sheet,i))+leaf+
      line('M317 241C403 256 413 400 484 342S498 189 426 295S218 457 125 395',r,10)+circle(317,241,10,r),.93)
})
art('rubbing','一刷双鱼','纸从木版上揭起，朱红与青色的两尾鱼相对，棕刷停在版边。','petrol',({i,b,y,p,r,a})=>{
  const fish=(c,d)=>pathD('M-49 -127Q-5 -235 48 -191C118 -132 109 -48 61 34Q27 99 -15 143L-48 126C-45 49 -103 6 -49 -127Z',c)+
    pathD('M-39 101C-40 153 -98 113 -134 120Q-119 166 -68 178Q-97 214 -86 251Q-14 231 -10 133Z',c)+
    pathD('M-33 -115Q-108 -110 -120 -15Q-64 -32 -30 -48ZM77 -89Q143 -53 105 48Q87 5 55 -2Z',c)+
    line('M-57 -123Q32 -154 99 -87M-43 -85Q18 -120 71 -54M84 -65Q103 -34 103 6M78 -47Q91 -28 92 -9M-19 65L-31 116M-40 155Q-76 165 -102 141M-36 168Q-66 194 -69 220',d,6)+
    each(4,j=>mount(-35+j*2,-68+32*j,0,line('M0 0q4 28 23 8q5 27 24 6q6 25 24 8',d,6),1.32-j*.21))+
    each(3,j=>line(`M-52 ${-94+15*j}Q-80 ${-89+17*j} ${-101+16*j} ${-46+2*j}`,d,4))+
    circle(14,-162,17,d)+circle(10,-165,7,c)+line('M-47 -131Q-117 -156 -80 -198M-42 -139Q-66 -189 -36 -216',c,6)
  const block=box(-364,-298,775,617,a,7)+box(-372,-313,765,604,y,6)+
    each(8,j=>line(`M-313 ${-294+j*80}q224 21 368 7t321 2`,a,3))+
    box(-341,-283,704,537,i)+line('M-319 -262H342V233H-319Z',b,4)+
    mount(193,-32,9,fish(b,i),.96)+each(3,j=>circle(134-j*24,-159-j*26,7+j*2,b))
  const peel=pathD('M-490 -271Q-151 -341 61 -315Q-50 -216 11 -46T35 263Q-122 208 -452 316Q-524 202 -470 14T-490 -271Z',p)+
    line('M-413 -230Q-204 -284 -28 -271M-404 242Q-169 179 -14 212',r,5)+
    mount(-221,-42,-10,'<g transform="scale(-1 1)">'+fish(r,p)+'</g>',.96)+each(3,j=>circle(-162+j*24,-169-j*26,7+j*2,r))
  const brush=box(-75,-60,150,371,y,9)+each(16,j=>line(`M${-68+j*9} -59V294`,a,3))+
    box(-83,-96,166,58,i)+each(12,j=>box(-83+j*14,-103-(j*7%11),11,51,i))+
    box(-88,1,176,123,r,6)+each(5,j=>line(`M-85 ${16+j*22}l170 10`,p,5))
  const grain=each(14,j=>line(`M-55 ${-182+j*28}Q54 ${-95+j*18} 168 ${-125+j*20}T534 ${-169+j*26} T940 ${-112+j*22} T1530 ${-124+j*28}`,i,4))
  return field(b)+mount(-48,669,13,grain)+mount(1289,87,193,grain)+
    mount(609,398,10,block+peel)+mount(955,445,-32,brush)
})
art('seal','月下肖形印','玉色印石系着一绺红穗，纸上的朱印里，白兔从月下跃过。','clay',({i,b,p,r,y,a})=>{
  const hare=pathD('M-161 -17Q-134 -64 -90 -58Q-43 -114 54 -136Q15 -77 -42 -50Q16 -75 92 -65Q18 -27 -26 -27Q-7 -12 23 -24Q109 -63 132 1Q148 45 93 73Q113 87 153 73Q165 84 147 100Q81 133 28 78Q25 69 23 51Q-21 74 -75 37L-149 79Q-171 81 -163 60L-103 8Q-139 9 -161 -17Z',p)+
    circle(133,-20,20,p)+circle(-115,-26,8,r)+
    line('M45 72Q15 37 59 12Q102 -5 106 36M-100 7Q-77 1 -71 -15',r,9)
  const moon=circle(-118,-128,44,p)
  const imprint=box(-217,-216,434,434,r,18)+line('M-194 -192H193V195H-194Z',p,8)+
    moon+hare+line('M-163 155H-72Q-40 155 -40 131Q-40 111 -65 111H-85Q-107 111 -107 132H-75M-25 155H128Q162 161 162 132M81 -160H124Q162 -160 162 -123Q162 -95 134 -95Q109 -95 109 -121H130',p,13)+
    each(4,k=>mount(0,0,k*90,each(17,j=>mount((j*99+41*k)%368-185,-215,(j*23)%90-40,ellipse(0,0,2+j%3,3+(j*5+k)%11,p)))))
  const stone=pathD('M-150 -102L48 -160L149 -105V239L-50 307L-150 241Z',i)+
    pathD('M-150 -102L-50 -42V307L-150 241Z',b)+pathD('M-150 -102L48 -160L149 -105L-50 -40Z',y)+
    pathD('M-149 192L-50 257L149 190V240L-50 308L-149 242Z',r)+
    pathD('M-149 192L-50 257V308L-149 242Z',a)+
    line('M-130 178V-65M-107 193V-47M-29 220L125 169V-69',p,5)+
    pathD('M-111 -94Q-114 -247 -8 -261L34 -269Q110 -255 110 -104L-41 -64Z',i)+
    pathD('M-111 -94Q-117 -242 -11 -265Q-73 -211 -41 -64Z',b)+
    ellipse(29,-170,42,54,y)+ellipse(38,-166,31,47,i)
  const fringe=pathD('M-10 0Q-19 92 -65 159Q-44 181 48 169Q19 98 10 0Z',r)+
    each(7,j=>line(`M${-9+3*j} 28Q${-12+4*j} 101 ${-57+16*j} ${162+j%2*10}`,a,4))+
    circle(0,0,24,r)+box(-21,13,42,22,y)
  return field(p)+pathD('M-60 322Q303 -67 876 -62Q313 -29 -54 413Z',i)+
    each(5,j=>line(`M-25 ${418+j*13}Q325 11 849 -19`,i,j+2))+
    pathD('M360 827Q1048 620 1240 31V849Z',b)+
    mount(464,475,-10,imprint)+mount(857,332,17,stone)+
    line('M930 180C818 6 714 54 733 114S845 83 758 61Q657 36 526 78',r,15)+mount(526,78,44,fringe,.92)
})
art('seeds','盲盒发芽了','两对香草叶从盒口探出来，透过圆窗能看见种子和细根。','track',({i,p,y,b,r,a})=>{
  const leaf=(c,d)=>pathD('M0 0Q-6 -45 27 -85L29 -69Q49 -109 94 -118L93 -102Q127 -129 176 -121L170 -111Q213 -116 253 -94Q209 -27 165 -18L174 -37Q148 0 94 3L108 -13Q65 15 0 0Z',c)+
    line('M-4 3Q92 -68 218 -89M49 -31L68 -81M49 -31L100 -34M104 -56L130 -96M104 -56L151 -58M155 -75L177 -95',d,5)
  const bloom=each(5,j=>mount(0,0,72*j,ellipse(0,-25,14,22,p)))+circle(0,0,16,r)
  const herbs=line('M535 439C455 310 585 193 658 118M584 196Q665 225 745 176',i,16)+
    line('M535 439Q501 382 513 327',b,17)+mount(513,327,215,leaf(b,i),1.14)+mount(539,258,29,leaf(i,b),1.25)+
    mount(584,196,241,leaf(i,b),.69)+mount(658,118,7,leaf(b,i),.81)+
    mount(745,176,-21,bloom,.75)+mount(680,201,21,bloom,.57)
  const seed=(c,d)=>pathD('M-36 13Q-60 -33 53 -27Q48 8 14 26Q-20 37 -36 13Z',c)+
    line('M-23 10Q9 7 33 -13',d,5)
  const roots=line('M535 439Q493 501 504 545Q527 568 489 603L475 698',p,8)+
    pathD('M493 595Q562 596 549 670Q552 604 493 603ZM488 610Q432 610 448 679Q440 618 488 618ZM509 569Q565 571 577 620Q556 578 509 577ZM483 634Q500 645 505 669L482 644ZM456 622Q436 618 415 641Q435 626 454 630Z',p)
  const opening=pathD('M345 383L556 309L861 377L635 466Z',i)+
    each(12,j=>ellipse(545+19*j,382+23*sin(j*29),5,3,b))+
    pathD('M345 383L241 306L464 238L556 309Z',r)+pathD('M556 309L685 230L984 302L861 377Z',p)
  const carton=pathD('M345 383L635 465L861 377V652L635 746L345 667Z',a)+
    pathD('M345 383L635 465V746L345 667Z',r)+
    clip(ellipse(490,581,100,100,p),ellipse(490,581,100,100,i)+roots+mount(485,550,-10,seed(y,a),1.14))+
    pathD('M345 383L635 465L539 495L242 413Z',p)+pathD('M635 465L861 377L976 417L746 505Z',y)+
    mount(751,593,-29,seed(p,a),.89)+each(9,j=>mount(751,593,j*40,line('M0 -60V-76',y,6)))
  return field(i)+circle(533,373,345,y)+pathD('M0 579L1200 478V800H0Z',b)+
    opening+herbs+carton+mount(242,643,35,seed(p,i))+mount(137,708,-21,seed(i,b),.76)+
    mount(898,699,-22,leaf(i,b),.73)+mount(911,693,17,seed(y,a))
})
art('classical','弓弦之间','琴弓擦过四根弦，琴身两边的音孔和一层层弧线相互呼应。','berry',({i,a,b,y,p,r})=>{
  const edge='M0 -375C-164 -382 -266 -288 -230 -168Q-197 -116 -220 -90C-134 -111 -130 92 -225 85Q-204 115 -253 171C-349 299 -222 482 0 470'
  const other=s=>'<g transform="scale(-1 1)">'+s+'</g>'
  const rib=c=>pathD(edge+'Z',c)+mount(0,0,0,line(edge,i,7),.945)+mount(0,0,0,line(edge,y,4),.967)
  const sound=pathD('M-79 -45C-110 -64 -128 -11 -128 32C-128 111 -145 165 -188 140Q-141 187 -114 109C-98 63 -118 -26 -79 -45Z',i)+
    circle(-83,-32,17,i)+circle(-177,134,17,i)+pathD('M-146 47L-101 59L-103 69L-145 56Z',i)
  const bridge=pathD('M-93 46Q0 25 93 46L83 81Q0 70 -83 81Z',p)+
    line('M-86 70Q0 56 86 70',a,5)
  const fittings=pathD('M-54 -631H54L81 -78Q0 -92 -81 -78Z',i)+line('M-54 -631L-74 -113',a,5)+
    pathD('M-81 212Q0 181 81 212Q37 367 30 458H-30Q-37 367 -81 212Z',i)+bridge+
    each(4,j=>line(`M${-55+36*j} 32V84`,a,7)+line(`M${-33+22*j} -663L${-54+36*j} 57V236`,p,5)+circle(j*36-54,235,8,y))
  const bow=pathD('M-667 -57Q-80 -20 604 -58L640 -16H582L574 -32Q0 -6 -667 -37Z',y)+
    box(-613,-18,1253,12,p)+box(-613,-54,129,54,a)+box(-498,-50,21,47,p)+circle(-562,-26,13,p)
  const chords=each(7,j=>line(`M-60 ${150+j*40}C308 ${-45+j*43} 605 ${798+j*33} 1266 ${203+j*44}`,p,5))
  return field(i)+chords+mount(608,396,29,box(-4,-294,8,615,r)+rib(b)+other(rib(r))+sound+other(sound)+fittings+mount(0,-56,0,bow,.87))+
    spark(995,148,52,p)+spark(1068,109,22,y)+spark(134,580,51,y)
})
art('board','跃马','蓝色棋盘上，白马隔着斜格与朱红色的车对峙。','ocean',({i,b,p,r,y,a})=>{
  const square=(u,v)=>[647+144*u-150*v,120+54*u+61*v]
  const board=each(8,u=>each(8,v=>{
    const [x,z]=square(u,v)
    return pathD(`M${x} ${z}l144 54 -150 61 -144 -54Z`,(u+v)%2?b:i)
  }))
  const foot=(c,h,edge)=>ellipse(-44,10,209,46,i)+box(-157,-42,314,47,i,8)+ellipse(0,0,157,39,i)+
    pathD('M-153 -40 Q-143 -77 -113 -85 L113 -85 Q143 -77 153 -40V-16 C143 32 -143 32 -153 -16Z',c)+
    pathD('M-153 -40Q-143 -77 -113 -85H-32Q-89 -71 -84 15Q-149 4 -153 -16Z',h)+
    line('M-149 -36C-137 9 137 9 149 -36',i,7)+line('M-123 -78C-110 -39 110 -39 123 -78',i,8)+
    line('M20 -13Q92 -17 116 -30',edge,5)
  const steed=pathD('M-164 -65Q-154 -160 -199 -196L-163 -200Q-184 -253 -227 -262L-157 -281Q-176 -324 -214 -337L-137 -349L-187 -405L-99 -401L-136 -464L-44 -443L-58 -510L29 -467L72 -546L90 -460L207 -326Q227 -297 195 -272L167 -247Q136 -232 115 -278Q68 -273 50 -297C39 -216 136 -215 131 -62Z',i)+
    pathD('M-124 -80 C-145 -263 -156 -445 32 -453L64 -516L78 -448L194 -320 Q211 -300 185 -280L160 -260Q145 -253 122 -292Q67 -279 41 -326C5 -199 125 -219 114 -77Z',p)+
    pathD('M-124 -80C-145 -263 -156 -445 32 -453C-48 -410 -91 -354 -67 -253Q-43 -171 50 -81Z',b)+
    pathD('M-124 -80C-145 -263 -156 -445 32 -453C-48 -410 -91 -354 -67 -253Q-43 -171 50 -81Z',dots)+
    pathD('M-10 -85Q-86 -181 -35 -247Q-43 -188 91 -84Z',i)+
    pathD('M26 -423L68 -410L101 -375L65 -378Z',i)+circle(70,-389,8,y)+
    line('M-1 -323Q11 -288 44 -295M163 -298L171 -306',i,10)+
    pathD('M118 -386L44 -289L30 -304L102 -405Z',r)+
    line('M-152 -319L-179 -329M-128 -369L-149 -381M-94 -413L-103 -434',y,5)+
    foot(p,b,r)
  const rook=pathD('M-113 -63L-77 -222L-129 -264V-365H-70V-319H-30V-365H30V-319H70V-365H129V-264L77 -222L113 -63Z',i)+
    pathD('M-100 -66L-64 -227L-117 -269V-352H-82V-307H-18V-352H18V-307H82V-352H117V-269L64 -227L100 -66Z',r)+
    pathD('M-100 -66L-64 -227L-117 -269V-352H-82V-307H-34L-24 -234L-29 -78Z',a)+
    line('M-115 -274Q0 -240 115 -274M-78 -228Q0 -208 78 -228',i,9)+
    pathD('M-9 -92V-163A17 17 0 0 1 25 -163V-92Z',i)+line('M50 -188L65 -119',y,7)+foot(r,a,y)
  const pawn=(c,h,e)=>pathD('M-113 -55Q-52 -126 -53 -244H53Q52 -126 113 -55Z',i)+
    pathD('M-92 -72Q-42 -142 -41 -240H41Q42 -142 92 -72Z',c)+
    pathD('M-92 -72Q-42 -142 -41 -240H4L-9 -74Z',h)+circle(0,-315,98,i)+circle(0,-315,84,c)+
    pathD('M-12 -398A84 84 0 0 0 47 -245Q-76 -273 -12 -398Z',h)+line('M20 -373Q48 -365 56 -335',e,11)+
    box(-80,-246,160,34,i,17)+box(-71,-238,142,13,c,7)+foot(c,h,e)
  return field(y)+pathD('M0 0H564L0 381Z',r)+pathD('M0 0H388L0 260Z',dots)+
    each(4,j=>line(`M${870+j*51} -5l-109 110h253l-117 117`,p,6))+
    pathD('M647 120L1217 334V810H-1V384Z',i)+board+
    mount(153,481,0,pawn(i,b,p),.5)+mount(951,518,0,rook,.92)+
    mount(...square(3.5,4.5),0,steed)+mount(725,705,0,pawn(p,b,r),.62)
})
art('taichi','扇随身转','练习者弓步推掌，朱红折扇在身后铺开，远山间横着一缕云。','petrol',({i,a,b,p,y,r})=>{
  const point=(n,d)=>[+(sin((n*7.5-99)*PI/180)*d).toFixed(1),+(-cos((n*7.5-99)*PI/180)*d).toFixed(1)]
  const silk=(k,d,e)=>'M'+[point(k,d),point(k+1,d),point(k+1,e),point(k,e)].join('L')+'Z'
  const fan=each(19,k=>pathD(silk(k,358,117),k%2?a:r)+pathD(silk(k,348,342),p)+
    pathD(silk(k,146,139),y)+line('M0 0L'+point(k,163),i,8))+
    line('M0 0L'+point(19,163),i,8)+each(2,k=>line('M0 0L'+point(k*19,358),i,14))+
    each(19,k=>pathD(silk(k,310-6*k,288-5*k),p))+
    each(19,k=>pathD(silk(k,283-5*k,279-5*k),p))+
    each(10,k=>circle(...point(2*k,320-4*k),5,y))+circle(0,0,18,y)+circle(0,0,7,i)
  const legs=pathD('M542 448Q447 484 409 571L269 671L216 662Q190 667 219 698L262 733L316 716L319 701Q427 677 504 614L628 574Q694 580 807 557L824 684L858 691L853 724L1022 724Q1034 694 985 692L937 677L942 532Q924 450 699 430Z',i)+
    pathD('M566 483Q470 504 441 581L284 673L310 693Q467 620 492 578Z',b)+
    pathD('M652 512L837 529L851 668L908 671L899 515Q838 475 665 459Z',b)+
    pathD('M774 499L865 523L884 639L889 514ZM516 547L372 661L496 603Z',p)+
    line('M286 678L308 699M860 673H930M860 710H1010M230 696L266 720L296 710',p,7)
  const face=circle(609,144,37,i)+pathD('M618 277L643 230C544 147 682 87 722 172L727 209L741 229L727 232Q724 265 688 253L684 289Z',i)+
    pathD('M628 272L651 227Q626 190 661 202L689 169L713 182L720 214L731 224L720 226Q716 253 684 244L676 281Z',y)+
    pathD('M631 267L662 216L686 246L667 284Z',r)+
    pathD('M594 170Q622 113 680 133Q736 149 719 190Q686 186 666 208Q640 188 650 231L619 224Z',i)+
    line('M591 161Q602 139 629 126',r,10)+line('M586 134Q598 114 617 120',b,5)+line('M695 205L709 208M711 235L722 234',i,5)
  const palm=pathD('M919 294L961 273Q977 252 986 191Q991 178 999 190L998 218L1009 166Q1016 150 1026 168L1038 172Q1046 176 1040 197L1034 231Q1034 271 997 298L950 345Z',i)+
    pathD('M936 300L967 278Q985 249 989 208L992 236L1003 232L1018 171L1024 176L1032 181L1024 232Q1023 267 992 291L952 334Z',y)+
    pathD('M979 272Q987 244 1017 241Q980 278 995 290L959 324L952 304Z',r)+line('M1026 174L1017 212',i,4)
  const tunic=pathD('M610 249L680 271C755 275 803 318 841 324L940 260L1008 350Q907 430 827 413L729 382L737 425L804 480Q708 537 634 518L607 554Q513 553 418 512C478 486 517 451 544 423L554 390L452 453L405 331Z',i)+
    pathD('M618 270L674 286C756 283 788 336 846 336L939 278L990 347Q857 445 705 356L725 429L786 478Q690 529 631 504L603 539Q532 540 445 509Q534 469 554 423L576 361L458 436L422 340Z',p)+
    pathD('M449 416L602 311L583 386L544 465L566 379L456 437ZM695 332Q803 398 917 357L974 331L989 347Q866 443 705 356L735 423L691 396Z',b)+
    pathD('M454 507Q530 509 580 440L597 439L552 510Q623 453 631 443L609 523L585 536Q508 530 454 507Z',b)+
    pathD('M703 350Q790 396 876 384Q790 415 709 377Z',dots)+
    line('M614 261Q633 293 682 293L634 429M928 289L973 357M442 335L477 428',i,7)+
    each(3,k=>mount(670-k*12,318+k*37,17,line('M-17 0H20',i,5)+circle(5,0,6,r)))+
    pathD('M546 409L724 414L729 440L537 439L475 471L390 458L330 482Q374 417 472 438Z',r)+
    pathD('M541 427Q475 518 341 535L406 487L463 480Z',a)+
    pathD('M542 429L592 481L563 483L531 441Z',y)
  return field(p)+pathD('M746 -8H1098L413 788L165 735Z',y)+
    pathD('M-10 436L217 390L403 586L760 450L903 480L1114 305L1210 382V820H-10Z',b)+
    pathD('M-5 431L243 505L297 604L-3 671ZM863 570L1128 376L1031 506L1216 426L1203 788Z',dots)+
    pathD('M-20 650Q339 588 578 647T1220 572V810H-20Z',b)+
    pathD('M-16 687Q432 681 733 707L1135 721L754 759L-45 763Z',dots)+
    each(3,k=>mount(k*21-20,482+k*19,0,line('M-48 0H235Q261 0 261 21T235 41H102',p,5)))+
    line('M1199 102H953A22 22 0 0 1 953 58H1094M844 119H1203M1114 145H1185',i,6)+
    legs+face+mount(950,300,-17,mount(-950,-300,0,palm))+tunic+mount(434,337,-15,fan,.875)+
    pathD('M417 318Q435 315 451 328L462 361Q422 375 401 346L393 320Q403 310 417 318Z',i)+
    pathD('M413 325Q436 322 446 338L452 355Q419 362 408 340L402 324Z',y)+
    line('M47 711H174M745 743H1197M578 735H691',p,6)
})
art('charity','把零钱投进来','系着吊牌的布熊坐在旧书上，一只手将义卖所得投入透明的钱箱。','clay',({i,b,y,r,p,a})=>{
  const ear=x=>circle(x,-190,60,i)+circle(x,-190,51,y)+circle(x,-190,31,a)
  const paw=(x,z,t)=>mount(x,z,t,ellipse(0,0,73,88,i)+ellipse(0,0,64,80,y)+ellipse(0,12,43,52,p)+
    line('M-25 1L-17 -10M-6 -5L-3 -18M11 -6L16 -17',a,6))
  const bear=ear(-124)+ear(124)+
    pathD('M-122 -30Q-233 6 -196 86Q-167 134 -108 77H110Q211 110 210 46Q213 1 117 -35Z',i)+
    pathD('M-116 -22Q-216 14 -189 81Q-160 121 -105 64H110Q205 100 201 46Q203 9 114 -24Z',y)+
    ellipse(0,45,130,121,i)+ellipse(0,42,120,112,y)+ellipse(0,64,85,79,p)+
    paw(-125,101,-16)+paw(125,101,16)+ellipse(0,-114,160,136,i)+ellipse(0,-114,152,127,y)+
    pathD('M-146 -153Q-104 1 88 -9Q-43 57 -125 -42Q-166 -93 -146 -153Z',a)+
    pathD('M-146 -153Q-104 1 88 -9Q-43 57 -125 -42Q-166 -93 -146 -153Z',dots)+
    each(2,k=>mount((k?1:-1)*82,-121,0,circle(0,0,17,i)+circle(-4,-5,4,p)+ellipse(10,30,19,10,r)))+
    ellipse(6,-67,70,52,p)+pathD('M-21 -94Q7 -103 33 -94Q45 -81 6 -60Q-35 -82 -21 -94Z',i)+
    line('M6 -67V-54Q-12 -34 -27 -53M6 -54Q24 -34 39 -53',i,6)+
    each(5,k=>line(`M${-21+k*13} -215l5 -12`,a,4))+
    pathD('M-12 31Q-117 -48 -85 62L-26 43L-68 107L-34 99L-15 118L4 48L27 99L42 84L76 95L28 38Q123 88 75 2L11 19Z',i)+
    pathD('M0 33Q-105 -30 -79 52L-9 34L-51 96L-30 88L-20 99L3 37L30 87L41 76L57 83L16 31Q107 76 70 12Z',r)+
    circle(1,33,23,i)+circle(1,33,15,r)
  const tag=line('M0 -3Q-104 -25 -137 -106M0 -3Q-33 -88 -106 -113',i,5)+
    pathD('M-54 24L0 -19L54 24V153H-54Z',i)+pathD('M-46 28L0 -9L46 28V145H-46Z',p)+
    circle(0,11,8,i)+each(7,k=>mount(0,82,k*360/7,ellipse(0,-19,8,18,r)))+circle(0,82,12,y)
  const book=(c,w)=>box(0,0,w,73,i,14)+box(6,6,w-10,61,c,11)+box(102,12,w-104,49,p,7)+
    box(52,9,13,55,i)+line(`M144 33H${w-15}M391 48H${w-54}`,a,3)
  const coin=circle(0,0,57,i)+circle(0,0,49,y)+ring(0,0,39,a,4)+
    pathD('M0 -30L8 -10L30 -7L14 7L19 28L0 17L-19 28L-14 7L-30 -7L-8 -10Z',p)
  const tin=pathD('M626 413L698 360H1023L1079 413V700H626Z',i)+
    pathD('M643 410L702 369H1021L1060 410Z',r)+box(637,421,432,267,r)+
    box(661,447,384,217,i,8)+box(669,455,368,201,p,4)+
    pathD('M845 455H999L853 656H702Z',b)+pathD('M1020 455H1037V473L909 656H877Z',b)+
    box(751,382,170,13,i,7)+
    each(4,k=>mount(742+k*77,617-(k%2)*9,20*k,coin,.61))+
    each(3,k=>mount(805+k*67,579+12*k,22*k,coin,.63))+
    each(6,k=>mount(972,632-17*k,0,box(-48,-10,96,22,i,8)+box(-43,-6,86,13,y,7)+box(-21,-6,7,13,a)))+
    mount(750,592,-6,coin,.99)+mount(900,613,14,coin,.72)+
    line('M686 496V470H723M736 470H751M1020 592V616',i,5)+
    each(2,k=>box(660+k*333,695,58,18,i,4))
  const hand=pathD('M957 -12L797 78L737 194Q719 239 772 253L850 294L916 252Q957 287 978 247L1067 151L1207 87V-10Z',i)+
    pathD('M969 -7L807 87L747 201Q735 232 774 243L857 275L922 241Q947 278 974 237L1062 139L1204 71V-9Z',p)+
    pathD('M794 231L849 144L946 111L912 164L985 211L950 258L918 246L862 282Z',i)+
    pathD('M806 225L855 155L902 140L849 229Z',b)+
    pathD('M967 -9L1065 163L1214 90V-9Z',i)+pathD('M1005 -9L1091 143L1208 81V-9Z',r)+
    line('M1034 -8L1104 116M1057 -8L1114 92',p,6)+
    mount(841,274,13,coin,1.28)+
    pathD('M977 193L913 308Q881 343 850 310Q837 298 854 252L898 176L922 131L966 135Z',i)+
    pathD('M990 153L907 302Q882 330 858 303Q849 291 864 256L903 182L943 109Z',p)+
    pathD('M863 290L879 257Q898 254 909 275L892 302Q869 312 863 290Z',y)
  return field(b)+pathD('M-5 521L703 0H762L43 532Z',paperDots)+
    line('M-6 107Q402 202 747 -24',i,6)+
    each(7,k=>{
      const t=(k+.5)/8
      return mount(-6+816*t-63*t*t,107+190*t-321*t*t,Math.atan2(190-642*t,816-126*t)*180/PI,
        pathD('M-37 0H37L0 51Z',[r,p,y][k%3]))
    })+
    box(0,553,1200,247,p)+each(14,k=>box(k*92,553,44,247,b))+
    each(3,k=>box(0,576+k*90,1200,42,paperDots))+pathD('M-28 724L232 663L1137 693L884 747H-10Z',i)+
    mount(57,656,-1,book(y,489))+mount(86,581,1,book(r,479))+
    mount(324,421,-5,bear,.96)+tin+hand+mount(539,352,18,tag,.95)+
    line('M681 260L646 247M685 314L645 328M718 207L695 179',i,9)
})
art('choir','同一口气','三位合唱者捧着翻开的谱夹，抬头唱向同一侧。','indigo',({i,p,b,y,r,a})=>{
  const styles=[
    pathD('M-146 -136Q-134 -252 -54 -249Q-36 -292 31 -265Q134 -275 129 -220C128 -167 38 -152 -15 -160L-51 -87L-82 -94L-63 3Q-185 37 -156 -74Z',i)+
      line('M-97 -207Q-60 -187 -11 -222T104 -225M-111 -183Q-57 -161 -1 -199',b,7),
    pathD('M-142 -154Q-120 -253 -22 -265Q38 -275 113 -224Q133 -207 147 -213Q135 -153 18 -186Q-5 -155 -60 -140L-70 -51L-121 -68Z',i)+
      each(8,k=>circle(-133+14*k,-123-41*sin(PI*k/7)-75*k/7,40+k%3*6,i))+
      line('M-109 -164Q-53 -170 -30 -222M-82 -157Q-35 -169 -10 -215',b,5),
    pathD('M-106 -194C-172 -246 -228 -209 -197 -151C-181 -113 -188 -80 -219 -62Q-165 -40 -145 -85L-97 -116Z',i)+
      line('M-136 -189L-165 -140',y,18)+
      pathD('M-125 -8C-203 -174 -93 -269 21 -248Q110 -241 114 -165L43 -183L33 -158L-18 -166Q-35 -144 -27 -87L-89 -80L-64 4Z',i)+
      line('M-115 -161Q-72 -235 20 -224',r,11)
  ]
  const singer=(k,skin,coat,cover)=> {
    const band=k===1?r:k===0?i:y
    const collar=pathD('M-63 -8L31 7L42 18L-1 76L-76 26Z',skin)+
      pathD('M-66 -15L-4 78L40 2L103 28L42 124L-4 79L-52 131L-124 29Z',k===0?y:p)+
      pathD('M-6 78L28 96L17 129H-10L-26 93Z',band)
    const head=pathD('M-72 18L-73 -47Q-144 -105 -94 -192Q-8 -276 93 -173L111 -123L147 -80L121 -76L112 -16Q100 19 37 4L37 42L-16 67Z',i)+
      pathD('M-63 16L-66 -60Q-130 -125 -78 -186Q-5 -255 85 -169L104 -118L132 -86L113 -82L103 -23Q98 15 29 -6L28 48L-18 62Z',skin)+
      pathD('M-66 -98Q-52 -15 29 -6L27 28Q-46 9 -66 -39Z',k===0?b:r)+
      styles[k]+circle(-64,-94,29,skin)+line('M-78 -96Q-70 -112 -56 -98L-60 -84',i,6)+
      (k!==1?circle(-66,-62,13,k===0?y:p)+circle(-65,-64,5,k===0?p:r):'')+
      line('M38 -119Q59 -103 81 -126M33 -147Q51 -162 68 -153',i,7)+
      ellipse(84,-47,20,25,i)+pathD('M69 -36Q78 -54 99 -38Q88 -15 69 -36Z',r)+
      ellipse(7,-78,21,10,k===2?y:r)+
      (k===1?ring(63,-117,39,i,6)+line('M24 -121L-42 -110M102 -118L118 -118',i,5):'')
    const album=pathD('M-143 68Q-29 55 61 135Q139 52 254 65L234 340L54 373L-135 326Z',i)+
      pathD('M-129 77Q-11 81 61 147Q151 70 240 77L227 177L60 194L-113 153Z',p)+
      line('M-94 95Q-14 105 48 151M78 150Q152 94 219 91',b,5)+
      pathD('M-166 82L60 155L266 76L240 359L53 414L-148 354Z',i)+
      pathD('M-155 96L53 162L51 398L-138 345ZM64 162L254 92L231 348L63 398Z',cover)+
      pathD('M64 162L254 92L231 348L63 398Z',dots)+
      line('M-130 126L26 176M86 176L228 121',p,5)+
      pathD('M-165 290Q-193 201 -159 200L-101 224L-54 229Q-29 235 -48 258L-60 304Q-92 338 -165 290Z',i)+
      pathD('M-158 283Q-179 209 -158 210L-106 233L-59 240Q-43 245 -61 260L-69 298Q-98 322 -158 283Z',skin)+
      line('M-103 256L-58 265M-111 275L-64 286',i,5)
    return pathD('M-245 494L-222 155Q-210 50 -89 11H53Q178 49 186 152L232 505Z',i)+
      pathD('M-234 494L-212 154Q-201 61 -89 22H53Q166 57 176 155L218 505Z',coat)+
      pathD('M-229 426L-179 151L-176 400Z',dots)+head+collar+mount(-11,42,6,album,.96)
  }
  return field(r)+pathD('M-8 684L371 -9H645L194 814H0ZM708 811L1032 -6H1200V403L957 810Z',y)+
    pathD('M0 502L495 -14H618L85 806H0Z',paperDots)+
    each(5,k=>line(`M-15 ${94+k*22}C383 ${282+k*22} 865 ${-180+k*22} 1233 ${101+k*22}`,p,6))+
    pathD('M0 511L1200 308V804H0Z',a)+
    mount(218,466,-10,singer(0,p,r,b),.94)+mount(934,499,-11,singer(2,y,i,b),.95)+
    mount(564,397,-7,singer(1,y,b,a),1.16)+
    line('M742 182L788 129M758 212L827 185M777 249L838 247',i,9)
})
art('immersive','伸手入境','戴着头显的体验者举起环形手柄，几枚彩色方块悬在透视网格上方。','indigo',({i,b,p,y,r,a})=>{
  const voxel=(top,left,right)=>pathD('M0 -88L78 -43V44L0 88L-78 44V-43Z',i)+
    pathD('M0 -79L69 -40L0 -1L-69 -40Z',top)+pathD('M-71 -34L-4 5V79L-71 39Z',left)+
    pathD('M4 5L71 -34V39L4 79Z',right)+pathD('M4 5L71 -34V39L4 79Z',dots)
  const head=pathD('M275 660L281 477C124 369 176 112 395 109Q612 84 660 329L732 421L686 447L705 536Q702 579 557 584L551 697L367 775Z',i)+
    pathD('M287 654L301 452C172 374 209 148 400 124Q593 104 647 342L714 418L672 442L690 527Q683 568 540 568L537 680L381 756Z',y)+
    pathD('M333 381Q381 571 540 568L537 676L302 602Z',r)+pathD('M373 508L537 630L537 663L333 528Z',dots)+
    pathD('M282 503L203 461L225 449Q145 396 179 262L146 273Q150 177 260 137L218 116Q301 48 435 98L462 59L541 125L614 116L622 225L401 353L338 352L322 456Z',i)+
    pathD('M231 451Q116 331 225 192L179 215Q227 160 308 143L268 121Q345 83 440 122L444 135L538 157L599 141L616 198L433 320L344 303Z',r)+
    pathD('M206 359Q214 293 302 201L298 240L466 144L440 233L573 159L409 339L316 433L303 394L265 467Z',a)+
    pathD('M311 143L289 130L376 136L236 218Z',y)+
    pathD('M589 382L657 390L679 437L641 450Z',r)+
    line('M620 491Q660 496 672 465',i,9)+line('M616 514L645 514',r,6)
  const hood=pathD('M89 804Q88 715 206 638L148 527Q122 463 209 474Q287 477 459 571L564 602L573 668L830 810Z',i)+
    pathD('M104 808Q95 741 224 643L164 517Q146 478 214 488Q299 493 454 587L554 611L553 682L800 807Z',b)+
    pathD('M160 501Q259 518 425 602L234 654Z',a)+
    pathD('M198 556L387 603L228 631ZM275 704L555 662L550 632Z',i)+
    pathD('M501 679L704 810H455L330 742Z',r)+
    line('M214 678Q403 615 536 622',p,11)+line('M183 742L227 711L342 681M468 672L508 800',i,8)+
    circle(467,671,12,i)+line('M470 674L509 801',p,6)
  const visor=pathD('M-136 -92L-384 -136L-417 -54L-115 28Z',i)+
    pathD('M-149 -81L-376 -123L-402 -61L-123 10Z',p)+line('M-380 -76L-163 -27',b,9)+
    pathD('M-125 -72L-175 -254L-116 -244Q-58 -220 -8 -86Z',i)+
    pathD('M-112 -84L-158 -239Q-96 -242 -22 -88Z',p)+
    pathD('M-215 -20Q-226 -141 -140 -151L103 -144Q157 -142 167 -79L170 65Q166 124 107 126L-142 110Q-204 105 -215 -20Z',i)+
    pathD('M-201 -22Q-214 -131 -134 -138L104 -131L109 108L-136 96Q-194 91 -201 -22Z',b)+
    pathD('M-202 -13Q-210 -115 -148 -133L63 -129L66 20L-154 -2Z',p)+
    pathD('M-83 -8Q-90 -142 -3 -145L111 -140Q164 -138 169 -69L170 62Q164 129 110 127L-6 121Q-80 119 -83 -8Z',p)+
    pathD('M-58 -8Q-67 -118 6 -119L105 -113Q144 -114 147 -63L148 58Q142 105 103 102L-4 96Q-55 96 -58 -8Z',i)+
    pathD('M-47 18L63 -109L98 -107L-25 71Q-40 61 -47 18ZM-13 79L112 -95L122 -79L13 84Z',b)+
    each(2,k=>each(2,n=>circle(-15+k*126,-79+n*144,15,i)+circle(-15+k*126,-79+n*144,8,r)))+
    box(-177,-97,65,14,i,7)+each(6,k=>box(-167+11*k,38,5,23,i,2))
  const ear=ellipse(328,389,67,82,i)+ellipse(333,384,59,72,y)+
    pathD('M305 390Q286 324 348 346Q369 358 361 385L335 403L349 420Q315 447 315 410L337 379Q324 363 305 390Z',r)+
    line('M295 381Q292 330 339 344Q363 351 357 379L333 398L341 416',i,8)+circle(328,445,13,p)
  const wand=pathD('M-202 341L-116 118L-61 87L40 122L5 215L-47 323L-53 379Z',i)+
    pathD('M-185 338L-94 100L21 132L-71 352Z',r)+
    box(-41,-17,98,337,i,42)+box(-32,-28,79,335,p,38)+box(18,41,25,247,b,12)+
    '<ellipse cy="-28" rx="138" ry="108" fill="none" stroke="'+i+'" stroke-width="54"/>'+
    '<ellipse cy="-33" rx="138" ry="108" fill="none" stroke="'+b+'" stroke-width="34"/>'+
    line('M-136 -34C-148 -161 115 -197 137 -57',p,32)+
    ellipse(0,21,91,67,i)+ellipse(1,11,79,58,p)+ellipse(1,3,66,46,i)+ellipse(-18,7,23,13,b)+
    box(-30,-24,24,34,b,8)+ellipse(-18,-26,29,14,p)+circle(29,-9,10,y)+circle(34,16,9,r)+
    pathD('M-130 170L-127 68L-89 27Q-57 2 -42 37L-72 93L31 79Q104 81 84 121L68 218Q56 250 -5 248L-87 223Z',i)+
    pathD('M-118 177L-115 75L-83 36Q-63 16 -55 40L-87 104L33 89Q86 88 73 123L57 215Q55 238 -8 236L-78 221Z',y)+
    pathD('M-116 116L-59 129L-35 220L5 235L-78 221L-118 177Z',r)+
    each(3,k=>line(`M${-45-k*3} ${130+33*k}l${115-k*5} -6`,i,8))+
    pathD('M-211 371L-155 185L-17 254L-55 397Z',i)+pathD('M-202 378L-148 202L-31 260L-67 396Z',b)+
    line('M-151 229L-47 276',p,9)
  return field(i)+
    each(5,k=>line(`M-61 ${60+k*47}L541 389L1244 ${-173+k*94}`,b,3))+
    each(16,k=>line(`M577 452L${-1159+k*231} 815`,b,4))+
    each(6,k=>line(`M0 ${464+11*k*k}H1200`,b,4))+
    mount(991,163,15,voxel(p,r,y),1.24)+mount(1104,357,-10,voxel(y,b,r),.56)+
    mount(816,94,-23,voxel(r,y,p),.39)+mount(123,635,-15,voxel(r,p,y),.78)+
    head+hood+mount(585,276,-17,visor)+ear+mount(956,510,14,wand,.97)+
    spark(783,410,38,y)+spark(1070,78,35,p)+spark(107,403,40,p)
})
// Activities where the subject and the invitation are different: listening,
// borrowing, studying the books in an exhibition, or trying a print process.
art('broadcast','调到这一台','黄昏里的半导体收音机，频率指针停在长长的刻度中间。','berry',({i,b,y,p,a,r})=>{
  const dial=box(-333,-200,666,97,i,9)+each(64,n=>box(-314+n*10,-183,3,n%5?19:29,p))+
    line('M-304 -133H306',p,4)+box(72,-196,9,87,r)+box(64,-133,25,9,r)
  const knob=circle(9,11,57,a)+circle(0,0,58,i)+circle(0,0,40,p)+box(-5,-41,10,30,r,3)
  const receiver=box(-350,-212,760,492,i,54)+box(-379,-250,760,495,p,54)+
    box(-378,-242,747,480,y,52)+dial+box(-333,-75,420,270,i,25)+
    each(13,n=>box(-313,-60+n*19,380,8,n%3?p:b,4))+
    each(4,n=>box(146+n*49,-61,38,66,[r,i,p,b][n],6))+
    mount(189,117,-32,knob,.94)+mount(302,117,43,knob,.66)
  return field(i)+pathD('M0 445Q354 347 778 557T1250 673V900H0Z',a)+
    circle(787,190,348,r)+clip(circle(787,190,348,i),box(400,270,774,338,dots))+
    each(6,j=>line('M-30 '+(340-j*46)+'Q84 '+(212-j*39)+' 176 '+(291-j*44)+'T391 '+(240-j*31),[b,y,p][j%3],6))+
    mount(590,469,-8,line('M220 -218L-118 -512',p,10)+line('M220 -218L45 -371',y,18)+circle(-118,-512,15,r)+
      line('M-247 -206V-318H247V-206',i,34)+box(-216,-338,421,39,p,15)+receiver)+
    spark(1105,448,73,p)+spark(1030,362,25,y)+spark(120,583,31,b)
})
art('bookshow','翻到山水那页','打开的书页上，河道绕过层山，窄窄的红书签从装订线间垂下。','petrol',({i,b,y,p,r,a,w})=>{
  const leaf='M0 -239 Q173 -350 450 -246 L450 234 Q149 136 0 248Z'
  const stack=pathD('M0 -195L470 -226V294L0 287Z',a)+
    each(4,n=>mount(0,42-11*n,0,pathD(leaf,[i,b,i,p][n])))+
    pathD(leaf,p)
  const partlyCloud=(ux,uy,c)=>mount(ux,uy,0,line('M-92 0H-28C-47 -38 24 -57 44 -16Q90 -23 102 0H-92',c,7))
  const spread=mount(0,0,0,stack)+'<g transform="scale(-1 1)">'+stack+'</g>'+
    clip(pathD('M0 -239 Q173 -350 450 -246 L450 234 Q149 136 0 248 Q-149 136 -450 234 L-450 -246 Q-173 -350 0 -239Z',i),
      circle(204,-109,105,r)+partlyCloud(-255,-112,b)+partlyCloud(-55,-164,b)+partlyCloud(158,-106,p)+
      pathD('M-468 -43Q-341 29 -297 -17T-126 -38Q-39 10 39 -15Q129 -70 255 -23T474 -47V278H-470Z',b)+
      pathD('M-490 -76Q-401 -71 -317 43Q-231 150 -29 31Q80 -12 168 57Q295 98 470 -27V276H-490Z',i)+
      pathD('M-457 -61Q-360 2 -311 93Q-190 164 -45 67T246 124Q356 65 474 23V245H-478Z',dots)+
      pathD('M-47 50Q160 42 170 68Q165 91 53 89Q-293 87 -255 132Q-228 158 102 144Q228 147 334 248H132Q87 191 -71 190Q-430 180 -308 113Q-236 81 59 81Q194 71 -47 50',p)+
      each(8,n=>mount(-390+34*n,-6+50*sin(n*.4),0,pathD('M0 -52L-18 -13H-10L-24 14H-8V36H8V14H24L10 -13H18Z',i),.5+sin(n)*.17))+
      line('M0 -242V238',a,4))+
    pathD('M13 -244L54 -261V337L33 305L13 337Z',r)
  return field(b)+line('M0 52L920 800M827 -3L1220 298',p,4)+mount(595,396,-10,spread)+
      spark(1086,119,46,y)+spark(1018,84,18,p)+spark(96,604,72,p)
})
art('dyebath','蓝布晾起来','绳上晾着两块靛蓝布，露出折染的菱形纹和一圈圈花纹。','ocean',({i,b,y,p,r,w})=>{
  const pin=(x,y0)=>mount(x,y0,-8,box(-8,-40,18,83,r,4)+line('M-8 -3H10',i,6))
  const bloom=each(10,n=>mount(0,0,n*36,pathD('M0 -18 Q-15 -27 -7 -57 L0 -99 Q28 -50 0 -18Z',w)+
    circle(0,-117,6,b)+line('M-23 -93L-26 -110',b,4)))+circle(0,0,12,p)
  const rhombus=each(4,j=>mount(0,0,45+j*90,line('M-51 -48L46 -44L59 -55',p,13)+
    line('M-40 -28L28 -27',b,6)+circle(-51,-49,11,b)))+circle(0,0,17,p)
  const towel=box(0,0,560,517,i)+box(12,11,536,495,dots)+each(2,j=>each(2,h=>mount(144+272*h,133+j*246,j*31+h*8,bloom)))+
    each(4,h=>mount(11+h*179,262,0,spark(0,0,37,b)))+
    line('M0 494H560M0 22H560',b,5)+pin(54,0)+pin(507,0)
  const back=box(0,0,500,524,p)+box(12,14,476,494,i)+each(3,j=>each(3,h=>mount(92+160*h,96+j*164,0,rhombus)))+
    pin(35,6)+pin(461,5)
  return field(y)+circle(242,119,249,p)+pathD('M0 545Q279 501 681 649T1220 597V827H-8Z',b)+
    line('M-78 28Q532 247 1290 1',i,8)+mount(544,146,-8,back)+mount(154,78,6,towel)+
    spark(1162,312,55,p)+spark(107,611,36,w)+spark(844,676,51,r)
})

// A move on an intersection, a sound walk and a planisphere lesson.
art('go','下一手','斜放的木棋盘上，黑子沿对角线连成一排，两端各有一枚白子。','clay',({i,a,p,y,b,r,w})=>{
  const stone=dark=>circle(3,5,41,a)+circle(0,0,40,i)+circle(0,-2,36,dark?i:w)+
    pathD('M-34 6A36 36 0 0 0 35 -7Q11 32 -34 6Z',b)+
    (dark?pathD('M-34 6A36 36 0 0 0 35 -7Q11 32 -34 6Z',hatch):'')+
    line('M-26 -13Q-19 -27 -3 -28',dark?b:p,6)+circle(7,-27,3,dark?b:p)
  const bowl=dark=>circle(10,19,163,i)+circle(0,0,160,i)+circle(0,0,151,r)+ring(0,0,140,y,4)+
    circle(0,0,131,i)+circle(0,0,124,a)+
    each(8,k=>mount(86*sin(k*PI/4),86*cos(k*PI/4),k*13-50,stone(dark),.92))+
    mount(-7,-40,-16,stone(dark))+mount(-39,26,12,stone(dark))+mount(28,17,-9,stone(dark))
  const grid=each(9,k=>line(`M${87*k-348} -348V348M-348 ${87*k-348}H348`,i,k===0||k===8?6:3))+
    each(4,k=>mount(0,0,90*k,circle(174,174,8,i)))
  const black=[[0,0],[-2,2],[-1,1],[1,-1],[2,0],[-1,-2],[-2,-1],[1,2]]
  const white=[[-1,-1],[0,-1],[2,-2],[1,0],[0,1],[-2,0],[-3,3],[2,2]]
  const play=(pts,dark)=>pts.map(([x,z])=>mount(87*x,87*z,0,stone(dark))).join('')
  const board=box(-382,-363,792,794,i,8)+box(-392,-392,784,804,a,6)+box(-392,-392,784,784,i,6)+
    box(-383,-383,766,766,y,4)+
    each(7,k=>mount(0,102*k-320,0,pathD('M-383 0Q-284 -12 -145 -4T147 -6L383 -11Q212 2 37 3T-383 0Z',paperDots)))+
    grid+play(black,true)+play(white,false)+ring(-261,261,14,r,7)+
    line('M-302 219L-319 202M-265 201L-268 176M-320 254L-335 253',i,6)
  return field(b)+pathD('M0 253L342 0H532L0 402ZM1200 429L715 800H949L1200 617Z',dots)+
    mount(600,400,-13,board)+mount(124,605,0,bowl(false))+mount(1075,181,0,bowl(true))
})
art('fieldrec','收进一声鸟鸣','树下，一只手把双麦克风录音机举向枝头的小鸟，屏幕上跳着声波。','track',({i,b,y,r,p,a})=>{
  const leaf=pathD('M0 0Q-18 -65 53 -86Q72 -16 0 0Z',i)+line('M3 -5L38 -62',b,4)
  const bird=pathD('M-53 27L-131 57L-105 64L-124 86L-30 48Q15 73 47 23L49 -21L82 -28L50 -40Q17 -98 -31 -29Z',i)+
    pathD('M-13 43Q-4 0 41 -31Q59 45 -13 43Z',r)+
    pathD('M-11 -18Q-37 -1 -82 33Q-5 40 10 -9Z',b)+line('M-38 15L-18 1',p,5)+
    circle(24,-33,10,p)+circle(26,-34,5,i)+line('M-15 44L-21 68M15 42L21 63',i,6)
  const capsule=box(-30,-128,60,156,i,12)+box(-20,-128,40,128,b,9)+
    box(-54,-241,108,152,i,31)+box(-45,-232,90,134,p,25)+
    box(-38,-223,76,92,b,18)+box(-38,-223,76,92,dots,18)+
    box(-54,-146,108,15,i,6)+box(-49,-125,98,15,r,5)+line('M-23 -207V-163',p,8)
  const display=box(-119,-110,238,133,i,16)+box(-107,-98,214,109,y,9)+
    each(39,k=>{
      const h=4+Math.abs(33*sin(k*.39)*cos(k*.74)*sin(k*.17))
      return line(`M${-95+5*k} ${-45-h}v${h*2}`,i,3.5)
    })+circle(-91,-82,7,r)+each(5,k=>box(48+9*k,-87,6,8,i))
  const recorder=mount(-73,-116,44,capsule)+mount(73,-116,-44,capsule)+
    box(-172,-112,37,99,i,9)+each(7,k=>box(-167,-104+k*13,20,5,p,2))+
    box(-151,-145,313,414,i,34)+box(-140,-134,282,383,p,24)+
    box(-135,37,272,206,b,16)+display+
    circle(0,113,59,i)+circle(0,113,49,p)+circle(0,113,40,r)+
    line('M-23 103Q-17 91 -5 88',p,6)+
    each(3,k=>box(-64+49*k,189,34,28,i,7))+box(-55,195,15,15,p)+pathD('M-5 194L9 203L-5 212Z',p)+
    line('M46 196V209M55 196V209',p,4)
  const grip=pathD('M-171 147Q-177 284 -54 314L-37 442L250 436L221 225L146 32L-86 32Z',i)+
    pathD('M-161 147Q-167 276 -46 305L-27 442L239 427L204 210L134 43L-86 44Z',y)+
    recorder+
    each(4,k=>mount(-147+2*k+2*k*k,39+59*k,-12+k*6,
      box(-53,-38,125-5*k,76,i,37)+box(-44,-29,107-5*k,58,y,29)+
      box(12-5*k,-17,38,29,p,12)+line('M-23 -14L-26 5',r,4),.91-.02*k))+
    pathD('M139 294Q71 220 80 145L120 4Q147 -49 184 -4L225 128Q263 221 208 317Z',i)+
    pathD('M149 292Q83 214 90 146L128 9Q147 -32 175 1L215 128Q246 220 201 318Z',y)+
    pathD('M122 59L134 12Q144 -10 161 3L156 50Q148 75 122 59Z',p)+
    line('M117 114L145 121M113 127L134 133',r,5)+
    pathD('M-85 343L222 258L327 521H-19Z',i)+pathD('M-72 351L216 270L318 531H-8Z',r)+
    line('M-58 382L224 303M-48 400L230 320',p,7)
  const hall=box(795,399,450,190,r)+box(785,380,430,24,i)+
    each(6,k=>box(830+k*66,425,38,123,p,16)+box(838+k*66,434,22,114,i,11))+
    box(764,531,436,37,p)
  return field(p)+circle(240,190,152,y)+
    pathD('M0 436Q170 337 339 418T774 398T1200 363V800H0Z',b)+hall+
    pathD('M-5 554Q348 486 627 571T1208 523V802H-5Z',i)+
    pathD('M-5 665Q238 550 525 640T1207 586V816H-5Z',b)+
    pathD('M99 810Q122 504 24 347L-22 299V-4H25L58 256Q199 310 377 237Q311 297 85 316Q191 460 204 802Z',i)+
    line('M75 319Q146 503 144 709M140 479Q163 557 165 630',b,6)+
    mount(136,276,-96,leaf,.66)+mount(160,292,104,leaf,.92)+mount(307,270,59,leaf,.63)+
    mount(295,195,-4,bird,1.04)+
    each(3,k=>mount(385+24*k,155,0,line(`M0 ${-16-12*k}q${15+5*k} ${16+12*k} 0 ${32+24*k}`,r,8)))+
    each(9,k=>circle(900+49*k,20+104*sin(k*.31),87+17*cos(k*1.5),b))+
    pathD('M1200 69Q1144 172 893 156Q1053 194 1127 155Q1079 281 928 332Q1095 300 1166 188L1204 161Z',i)+
    mount(950,166,-112,leaf)+mount(1094,156,82,leaf,.77)+mount(1045,272,-45,leaf,.72)+
    mount(617,415,-12,grip)
})
art('starchart','转动星盘','桌上摊着一张活动星图，椭圆窗口里标出星座连线，旁边放着铅笔和练习本。','indigo',({i,b,p,y,r,a})=>{
  const constellation=(pts,c,closed=-1)=>line('M'+pts.map(v=>v.slice(0,2).join(' ')).join('L')+
    (closed<0?'':'L'+pts[closed].slice(0,2).join(' ')),c,5)+
    pts.map(([x,z,d])=>circle(x,z,d+4,i)+circle(x,z,d,c)+(d>10?spark(x,z,d*2.5,c):'')).join('')
  const dipper=[[-220,-53,11],[-178,-92,8],[-142,-102,9],[-99,-89,9],[-79,-28,8],[3,-40,10],[18,-121,12]]
  const crown=[[40,89,9],[78,166,12],[110,94,9],[171,101,9],[186,25,12]]
  const map=ellipse(0,-22,273,235,i)+
    clip(ellipse(0,-22,267,230,i),
      '<g opacity=".45">'+each(5,j=>ring(0,14,43+53*j,b,2))+
      each(12,j=>mount(0,14,j*30,line('M0 30V306',b,2)))+'</g>'+
      each(117,k=>circle(272*sin(k*.86),229*cos(k*2.9)-22,k%4===0?3:1.9,k%3?b:p))+
      constellation(dipper,y,3)+constellation(crown,p)+
      constellation([[-208,31,7],[-135,76,6],[-136,136,9],[-79,133,6],[-39,171,7]],p,1)+
      constellation([[72,-128,7],[131,-185,9],[132,-90,7],[214,-52,9],[175,-17,6]],b,2))+
    ring(0,14,21,y,4)+circle(0,14,14,r)+circle(0,14,6,p)
  const disc=circle(0,0,351,i)+circle(0,0,341,p)+
    each(120,j=>mount(0,0,j*3,box(-1.5,-336,3,j%5?11:23,j%10?i:r)))+
    each(12,j=>mount(0,0,j*30,pathD('M-10 -331H10L0 -308Z',r)))+
    circle(0,0,306,i)+circle(0,0,298,y)+
    each(2,j=>mount(0,0,j*180,box(-25,-365,50,83,i,9)+box(-18,-356,36,64,r,6)+
      each(3,k=>box(-10,-345+9*k,20,4,p))))+
    map+line('M-113 231Q-13 278 102 236',i,8)+pathD('M87 219L139 222L105 260Z',i)
  const sheet=box(-164,-232,340,483,i,6)+box(-175,-242,340,483,r,6)+box(-170,-234,330,458,p,7)+
    each(10,k=>line(`M-146 ${-173+39*k}H137`,b,2))+
    each(8,k=>box(-142+39*k,-259,14,53,i,7)+circle(-135+39*k,-205,7,i))+
    line('M-133 -54L-103 -115L-43 -84L11 -140L50 -97L117 -137',i,4)+
    each(6,k=>circle([-133,-103,-43,11,50,117][k],[-54,-115,-84,-140,-97,-137][k],8,r))+
    ring(-21,90,89,i,3)+ring(-21,90,64,b,2)+line('M-87 146L-30 63L41 120Z',i,4)+
    spark(-87,146,23,r)+spark(-30,63,23,r)+spark(41,120,23,r)
  const pencil=pathD('M-31 -291Q-31 -311 -5 -311H5Q31 -311 31 -291V223L0 313L-31 223Z',i)+
    box(-23,-303,46,87,p,12)+box(-23,-253,46,477,r)+box(-12,-253,13,477,y)+
    box(-23,-263,46,40,i)+line('M-15 -249H15M-15 -237H15',y,4)+
    pathD('M-23 221L-13 213L0 221L12 213L23 221L8 263H-8Z',p)+
    pathD('M-15 260H15L0 313Z',r)
  return field(b)+pathD('M0 643L1200 102V424L291 800H0Z',dots)+
    mount(152,379,-12,sheet)+
    circle(590,416,353,a)+mount(565,395,24,disc)+
    mount(957,266,44,pencil,.96)
})


// Shared kitchen. No lettering or invented menu labels.
art('noodles','拌开热面','双筷挑起一小束面条，青葱落在面碗里，旁边的油碟映着一轮暖光。','berry',({i,b,p,y,r,a,w})=>{
  const onion=(x,z,t,s)=>mount(x,z,t,ellipse(4,4,26,14,i)+ellipse(-2,-3,26,14,'#2D8863')+
    ellipse(-2,-3,13,6,'#9EB949'),s)
  const bowl=ellipse(637,715,417,45,a)+box(496,605,289,137,i,40)+box(482,601,289,123,p,36)+
    pathD('M245 400C258 586 415 714 633 714S995 579 1018 400Z',i)+
    pathD('M245 397C260 557 391 686 627 686S977 565 1001 397Z',p)+
    line('M268 477C350 624 895 661 974 481',a,14)+line('M274 514C368 667 864 678 964 522',a,5)+
    ellipse(626,394,389,145,i)+ellipse(622,388,379,141,p)+ellipse(622,390,352,119,r)+ellipse(622,402,347,106,i)
  const bundle=each(13,j=>mount(623,403,j%2?3:-3,
    line(`M${-306+Math.abs(j-6)*10} ${19-j*6}C-250 ${-102+j*5} 113 ${144-j*15} ${293-Math.abs(j-6)*15} ${-72+j*9}`,j%4===2?p:y,7)))+
    each(7,j=>line(`M${390+j*14} 467C${336+j*23} 336 ${806+j*14} 329 ${755+j*14} 447`,j%3?y:p,8))
  const sticks=line('M565 164L1159 25',i,26)+line('M565 157L1159 18',a,14)+
    line('M576 201L1178 105',i,27)+line('M576 194L1178 98',a,14)
  const lift=each(9,j=>{
    const x=598+12*j
    const d=`M${x-115+j*8} ${421+j%4*9}C${x+78} 322 ${x-83} 240 ${x-12} ${163-2*j}Q${x+12} ${124-2*j} ${x+28} ${169-2*j}`
    return line(d,i,14)+line(d,j%3?p:y,9)
  })
  const side=ellipse(126,318,154,67,a)+ellipse(107,300,154,67,p)+ellipse(105,297,130,49,i)+ellipse(105,304,117,40,r)+
    ellipse(150,290,27,6,y)+ellipse(76,321,35,8,y)
  return field(y)+circle(260,38,335,r)+pathD('M-5 532L1220 377V810H-5Z',b)+
    each(12,j=>line(`M${j*120-365} 810l540 -375`,a,3))+side+bowl+bundle+sticks+lift+
    [[412,362,-35,.8],[702,452,21,.8],[797,369,40,.7],[490,429,-8,.66],[759,268,-32,1],[476,200,30,.7],[396,271,38,1]].map(v=>onion(...v)).join('')+
    spark(331,158,32,p)+spark(948,213,44,w)
})
art('volley','网上方','一只黄蓝排球划过球网的白边，两只手在网前伸向球的落点。','ocean',({i,a,p,y,b,r,w})=>{
  const wings=each(3,j=>mount(0,0,j*120,
    pathD('M0 0Q-105 -45 -110 -151A187 187 0 0 1 99 -159Q-68 -135 0 0Z',b)+
    line('M0 0Q-105 -45 -110 -151M0 0Q-68 -135 99 -159',i,7)))
  const ball=circle(8,11,190,i)+circle(0,0,187,y)+wings+ring(0,0,187,i,8)
  const hand=pathD('M-75 419L-52 179C-55 147 -123 64 -109 45Q-93 29 -66 73L-52 83L-55 -32Q-52 -60 -33 -46L-18 44L-14 -80Q-10 -104 11 -90L17 41L31 -53Q37 -73 55 -60L48 60L73 -14Q84 -31 96 -13L73 134Q79 161 67 183L89 421Z',i)+
    pathD('M-61 419L-40 177C-46 145 -112 58 -99 54Q-91 48 -42 110L-45 -35Q-40 -48 -20 93L-6 -80Q5 -94 9 83L40 -53Q47 -56 35 91L83 -11Q66 114 57 180L75 422Z',r)+
    line('M-35 110Q1 112 17 165M-40 206L58 209',i,7)+box(-48,213,116,56,p,6)+box(-49,229,117,14,b)
  const mesh=mount(0,381,-4,each(13,k=>line('M-10 '+k*46+'H1250',p,4))+
     each(28,k=>line('M'+k*48+' 0v500',p,4))+box(-2,-19,1231,32,p))
  return field(b)+pathD('M0 73L1218 690V820H0Z',i)+circle(1024,66,379,y)+
    pathD('M0 6L496 166L467 322L0 184Z',dots)+
    each(4,k=>line(`M${-34+k*45} ${13+k*62}Q270 ${24+k*44} 411 ${98+k*54}`,p,k===0?18:6))+
    mesh+mount(566,229,-14,ball)+mount(426,518,23,'<g transform="scale(-1 1)">'+hand+'</g>',.97)+
    mount(744,468,-17,hand,1.11)+spark(838,220,53,p)+spark(293,300,38,y)
})


// The ticket and the microphone stay inside a centred square thumbnail.
art('stamps','又盖上一枚','游园会的彩旗下，圆章刚刚抬起，打卡券上的小熊、小猫和兔子排成一列。','track',({i,b,y,r,p,a})=>{
  const muzzle=(c,eyes=c)=>ellipse(-26,6,6,10,eyes)+ellipse(26,6,6,10,eyes)+
    pathD('M-10 12Q0 7 10 12Q11 18 0 22Q-11 18 -10 12Z',c)+
    line('M0 19V23Q-5 34 -15 26M0 23Q5 34 15 26',c,5)
  const bear=circle(-45,-41,23,i)+circle(45,-41,23,i)+
    circle(-45,-41,12,p)+circle(45,-41,12,p)+ellipse(0,6,63,55,i)+
    ellipse(0,22,28,22,p)+muzzle(i,p)
  const cat=pathD('M-59 -57L-23 -38Q0 -45 23 -38L59 -57L58 -2Q77 53 0 56Q-77 53 -58 -2Z',a)+
    pathD('M-47 -38L-32 -30L-46 -19ZM47 -38L32 -30L46 -19Z',p)+
    line('M-17 -42L-14 -25M0 -44V-21M17 -42L14 -25',p,7)+muzzle(p)+
    line('M-40 14L-73 9M-37 25L-69 31M40 14L73 9M37 25L69 31',a,5)
  const bunny=mount(-24,-29,-14,ellipse(0,0,18,45,r)+ellipse(0,-4,7,29,p))+
    mount(24,-29,14,ellipse(0,0,18,45,r)+ellipse(0,-4,7,29,p))+
    ellipse(0,18,57,45,r)+mount(0,9,0,muzzle(p))+ellipse(38,31,8,5,p)+ellipse(-38,31,8,5,p)
  const mark=(x,t,c,face)=>mount(x,0,t,
    ring(0,0,91,c,8)+ring(0,0,81,c,3)+face+
    each(24,j=>mount(0,0,15*j,box(-2,-104,5,7,c,2))))
  const edge='M-438 -157H-355A24 24 0 0 0 -307 -157H379Q402 -157 402 -134V-33A33 33 0 0 0 402 33V134Q402 157 379 157H-307A24 24 0 0 0 -355 157H-438Q-461 157 -461 134V33A33 33 0 0 0 -461 -33V-134Q-461 -157 -438 -157Z'
  const paw=pathD('M-26 14Q-30 5 -15 -6Q-4 -23 12 -9Q38 15 21 22Q14 26 0 20Q-23 29 -26 14Z',r)+
    each(4,j=>mount(0,8,j*37-55,ellipse(0,-36,7,11,r)))
  const ticket=mount(13,20,0,pathD(edge,i))+pathD(edge,p)+line(edge,i,9)+
    each(10,j=>box(-335,-123+26*j,7,14,i,3))+
    each(3,j=>mount(-388,-88+j*88,[15,-20,12][j],paw,.8))+
    line('M-277 -129H349M-277 129H349',b,6)+
    mark(-199,-9,i,bear)+mark(23,11,a,cat)+mark(245,-8,r,mount(0,2,0,bunny,.94))
  const knob='M-89 -57C-29 -166 -114 -168 -108 -258C-105 -367 105 -367 108 -258C114 -168 29 -166 89 -57Z'
  const stamp=box(-132,23,264,39,i,14)+box(-123,22,246,31,r,10)+
    box(-155,-57,310,95,i,22)+box(-145,-52,290,65,r,13)+box(74,-47,56,60,a,5)+
    box(-124,-44,29,57,y,4)+ellipse(0,-49,154,38,i)+ellipse(0,-52,144,30,y)+
    pathD(knob,i)+mount(0,-10,0,pathD(knob,r),.916)+
    pathD('M48 -309Q127 -263 72 -185Q28 -133 69 -61H20Q-7 -134 53 -201Q96 -254 48 -309Z',a)+
    line('M-73 -246Q-73 -282 -31 -294',p,15)+circle(-68,-213,8,y)+
    line('M-41 -109L-49 -79',y,9)+ellipse(0,-57,97,20,i)+ellipse(0,-63,85,12,r)
  const flags=line('M-30 0Q290 204 651 -45',i,6)+each(7,j=>{
    const t=(j+.5)/7
    return mount(-30+640*t+41*t*t,408*t-453*t*t,Math.atan2(408-906*t,640+82*t)*180/PI,
      pathD('M-36 0H36L0 73Z',[i,r,p,b,r,i,p][j]))
  })
  const tent=box(-128,-6,256,175,p)+box(-102,-3,204,175,i)+
    pathD('M-128 0L-57 0L-109 142H-128ZM128 0L57 0L109 142H128Z',r)+
    each(7,j=>pathD('M0 -127L'+(j*44-154)+' 0q22 46 44 0Z',j%2?r:p))+
    line('M0 -128V-201',i,6)+pathD('M2 -201L84 -183L2 -160Z',r)
  return field(y)+pathD('M0 465Q365 556 707 453T1204 422V802H-2Z',b)+
    pathD('M0 626Q572 906 1213 553V810H0Z',dots)+flags+
    mount(53,445,0,tent,.85)+mount(320,411,0,tent)+
    mount(574,539,-11,ticket,.966)+
    line('M610 251L642 283M584 313L626 323M971 346L1029 327M965 379L990 388',i,10)+
    mount(801,319,16,stamp,.9)+
    line('M664 112L641 194M702 76L682 144M1025 145L993 254',r,9)+
    spark(514,223,58,p)+spark(467,279,25,i)+spark(1088,579,67,p)+spark(1025,645,23,y)
})

art('singer','开唱前一秒','追光灯扫过空舞台，银色麦克风的网罩上闪着一束亮光，话筒线在台前绕出弧线。','indigo',({i,b,y,p,a,r,w})=>{
  const weave=each(33,j=>{
    const x=12*j-192
    return line('M'+(x*.48)+' -182C'+(x*1.17)+' -90 '+(x*1.17)+' 90 '+(x*.48)+' 182',i,4)
  })
  const ball=circle(0,0,176,i)+circle(0,0,164,b)+
    clip(circle(0,0,164,i),
      circle(-70,-36,172,p)+circle(18,-119,81,w)+
      mount(0,0,9,weave)+mount(0,0,69,weave))+
    line('M-156 -5Q-148 -114 -40 -151',p,8)+
    line('M155 -31Q172 66 88 127',b,8)+
    line('M-168 -6Q0 51 168 -6',i,41)+
    line('M-172 -8Q0 46 172 -8',b,23)+
    line('M-170 -15Q-69 17 60 7',p,10)+
    line('M-169 -4L-169 -8M169 -4L169 -8',i,12)
  const collar=box(-113,120,226,67,i,13)+box(-103,124,206,52,b,8)+
    box(-92,128,35,48,p)+box(43,124,43,52,a)+
    box(-110,175,220,11,y,6)+box(-95,195,190,18,i,6)+box(-76,197,140,9,r)
  const body=pathD('M-107 129L-61 510Q-60 538 -37 538H37Q60 538 61 510L107 129Z',i)+
    pathD('M-88 192L-50 515H-28L-46 192Z',b)+
    pathD('M-88 192L-51 515H-41L-74 192Z',p)+
    pathD('M44 192L28 515H50L88 192Z',a)+pathD('M76 192L46 513H50L88 192Z',r)+
    box(-25,245,50,97,b,24)+box(-18,252,36,83,i,18)+box(-13,256,26,43,p,13)+
    each(3,j=>box(-9,267+j*7,18,3,i))+
    box(-65,485,130,23,i,6)+box(-57,488,114,13,y,6)+
    box(-38,526,76,46,i,7)+box(-30,532,60,31,b)+box(-21,532,17,31,p)+
    box(-26,565,52,43,i,7)+each(3,j=>box(-17,571+j*10,34,5,b,2))
  const cable='M848 713C967 856 1102 629 976 641C904 648 996 804 1231 750'
  const stage=pathD('M-28 528Q600 410 1228 528V835H-28Z',i)+
    each(3,j=>line('M-28 '+(545+j*17)+'Q600 '+(427+j*17)+' 1228 '+(545+j*17),b,j?3:7))+
    each(21,j=>circle(18+j*58,557+56*((j-10)/10)**2,12,y))+
    ellipse(600,728,766,87,a)+ellipse(600,746,749,83,i)
  const lamps=(c,d)=>box(-51,-198,102,162,i,12)+
    box(-41,-198,82,159,c,8)+box(-27,-191,13,150,p,6)+
    box(-65,-103,130,105,i,16)+box(-56,-95,112,88,d,14)+
    each(4,j=>box(-48,-87+j*11,96,5,i))+
    ellipse(0,2,69,34,i)+ellipse(0,4,58,25,c)+ellipse(0,6,44,16,p)
  return field(i)+circle(879,461,276,a)+
    pathD('M0 419Q567 252 1200 413V693H0Z',a)+
    pathD('M0 419Q567 252 1200 413V693H0Z',dots)+
    pathD('M209 95L274 51L1200 580V752L665 711Z',b)+
    pathD('M209 95L220 84L712 714H664ZM249 58L264 54L1200 592V638Z',paperDots)+
    pathD('M900 45L969 95L737 686L-23 729V621Z',y)+
    pathD('M938 73L969 95L737 686L380 706Z',paperDots)+
    stage+ellipse(387,668,417,63,b)+ellipse(381,659,371,42,y)+ellipse(362,654,258,22,p)+
    mount(240,70,-42,lamps(b,b),.89)+mount(936,72,40,lamps(y,r),.89)+
    line(cable,y,34)+line(cable,i,20)+
    mount(470,247,-39,body+collar+ball)+
    spark(387,166,89,w)+spark(302,231,34,p)+
    spark(737,77,48,y)+spark(793,42,18,p)+spark(1028,401,46,p)+
    [[512,29,3],[650,98,5],[688,138,4],[843,56,3],[657,34,4],
      [1090,315,6],[1010,187,3],[1150,231,5],[122,164,6],[266,289,3],[201,325,4]]
      .map(([x,z,t])=>circle(x,z,t,t>4?b:p)).join('')
})


art('paperdoor','拉开小门','卡纸拱门向左打开，小猫把两只前爪搭在门槛上。右侧露出一截拉条，旁边搁着剪刀。','indigo',({i,a,b,p,y,r,w})=>{
  const flap='M-204 199V-45C-210 -312 -374 -385 -382 -118V268Z'
  const door=mount(9,13,0,pathD(flap,i))+pathD(flap,r)+line(flap,i,7)+
    pathD('M-377 -123Q-370 -274 -290 -276L-368 255L-377 259Z',a)+
    pathD('M-359 -104C-361 -311 -227 -256 -228 -56V28L-359 23Z',a)+
    pathD('M-350 -96C-353 -282 -231 -250 -228 -55V18L-350 13Z',y)+
    pathD('M-350 -96C-353 -282 -231 -250 -228 -55V18Z',paperDots)+
    line('M-291 -208V12M-353 -110L-229 -85',r,11)+
    pathD('M-356 80L-228 66V179L-356 224Z',a)+
    pathD('M-345 88L-228 75V176L-345 215Z',r)+
    ellipse(-344,54,23,31,i)+ellipse(-354,47,18,25,y)+ellipse(-358,37,5,8,p)+
    each(12,j=>box(-209,-37+j*20,5,11,p,2))
  const eye=ellipse(0,0,50,55,y)+ellipse(10,-3,26,43,i)+circle(21,-23,10,w)
  const head=pathD('M-160 -33L-169 -178Q-171 -191 -155 -183L-66 -118Q-3 -137 66 -118L155 -193Q166 -201 165 -185L157 -42C195 24 168 111 69 126Q-13 155 -103 119C-176 95 -193 29 -160 -33Z',i)+
    pathD('M-145 -147L-92 -104Q-118 -94 -138 -67ZM139 -152L92 -104Q115 -95 137 -66Z',r)+
    pathD('M-38 -124L-19 -126L-10 -91Q-28 -97 -38 -124ZM-7 -127H10L3 -80ZM20 -126L41 -123Q33 -101 14 -94Z',b)+
    mount(-73,-15,-6,eye)+mount(70,-19,4,eye)+
    pathD('M-60 80Q-63 33 0 40Q67 33 60 80Q57 107 0 116Q-55 108 -60 80Z',p)+
    pathD('M-21 43Q-25 36 -13 35Q0 31 14 35Q25 36 21 43L5 59Q1 63 -5 59Z',r)+
    line('M0 61V68Q-16 90 -32 72M0 68Q16 90 32 72',i,6)+
    [-1,1].map(k=>'<g transform="scale('+k+' 1)">'+
      pathD('M111 48L155 35L149 52L111 58ZM115 72L146 69L134 83L113 81Z',b)+
      line('M81 51L196 17M87 69L210 73M77 83L183 121',p,5)+'</g>').join('')
  const paw=pathD('M-50 6C-54 -78 42 -77 50 -8Q61 46 13 51Q-43 57 -50 6Z',i)+
    pathD('M-39 -5C-34 -48 31 -54 39 -9Q55 45 -7 42Q-50 38 -39 -5Z',p)+
    line('M-16 36Q-19 24 -14 12M11 39Q9 27 15 13',i,6)
  const arch='M-205 200V-40A205 205 0 0 1 205 -40V200Z'
  const slit='M251 -8V123'
  const tab='M251 4H360Q411 4 411 57Q411 111 360 111H251Z'
  const card=box(-265,-279,562,599,i,9)+box(-274,-292,560,598,b,7)+
    box(-280,-302,560,598,p,5)+line('M-280 298H280V-302H-280Z',i,7)+
    pathD('M-278 43L-86 296H-278Z',dots)+
    mount(0,0,0,pathD(arch,b),1.12)+pathD(arch,y)+
    clip(pathD(arch,i),each(17,j=>mount(2,23,360*j/17,pathD('M0 0L-25 -332H25Z',paperDots)))+
      pathD('M-217 -146Q0 -343 222 -72V-273H-229Z',r))+
    line(arch,i,9)+line(slit,i,11)+mount(5,8,0,pathD(tab,i))+pathD(tab,r)+line(tab,i,7)+
    each(3,j=>box(276+13*j,26,6,63,p,3))+circle(360,57,28,y)+circle(360,57,18,i)+
    door+pathD('M-137 202C-150 80 -53 50 0 50Q149 49 145 202Z',i)+
    pathD('M-64 198Q-58 112 -22 88L28 91Q70 131 55 198Z',p)+
    mount(9,-21,10,head)+
    box(-217,191,440,36,i,6)+box(-217,190,440,23,r,5)+box(-217,190,440,8,y,3)+
    mount(-104,189,-9,paw)+mount(109,193,6,paw)+
    spark(194,-226,33,r)+spark(231,-256,15,i)+spark(-178,-198,27,y)
  const upper='M-234 -67Q-215 -25 -153 -16L87 17L98 -9Z'
  const lower='M-237 52Q-207 68 -146 53L86 -12L72 -35Z'
  const shears=line(upper,i,12)+pathD(upper,p)+line(lower,i,12)+pathD(lower,b)+
    line('M-202 52L52 -18',p,5)+
    [-1,1].map(k=>'<g transform="scale(1 '+k+')">'+
      line('M24 -10L112 32',i,28)+line('M24 -10L112 32',y,16)+
      mount(142,45,21,ellipse(0,0,79,54,i)+ellipse(0,0,70,46,y)+ellipse(0,0,43,24,i)+
        line('M-56 -12Q-40 -36 0 -35',p,6))+'</g>').join('')+
    circle(0,0,21,i)+circle(0,0,13,y)+line('M-5 -6L6 6',i,4)
  const scraps=[[89,313,17,r],[241,81,38,y],[1068,133,-15,p],[149,582,-26,r],[268,737,60,y],[824,752,22,r]]
    .map(([x,z,t,c])=>mount(x,z,t,pathD('M-19 -21L33 -29L7 28Z',c))).join('')
  return field(i)+mount(510,374,11,box(-690,-534,1117,1096,b)+
    each(23,j=>line('M'+(j*50-676)+' -536V590M-682 '+(j*50-532)+'H425',i,1.4)))+
    pathD('M0 451L234 800H0Z',y)+pathD('M0 575L171 800H0Z',dots)+
    pathD('M885 0H1200V268Z',r)+pathD('M981 0H1200V185Z',paperDots)+
    mount(596,395,-7,card,.975)+
    line('M1009 365L1042 349M1017 395L1075 392M1012 425L1047 439',y,9)+
    mount(1013,687,14,shears,.76)+scraps+
    spark(171,181,42,p)+spark(161,408,37,y)+spark(916,140,43,p)+spark(1106,498,33,b)
})

art('dialect','买把小葱','条纹菜棚下，一只手举起画着整把小葱的卡片。番茄和青菜之间浮着两个无字对话泡泡。','track',({i,a,b,p,y,r,w})=>{
  const draw=(d,c,n=7)=>pathD(d,c)+line(d,i,n)
  const tomato=draw('M-7 -65C-88 -97 -123 54 -25 73C50 95 125 14 71 -47Q52 -76 -7 -65Z',r)+
    pathD('M-54 49Q22 71 65 -27Q80 31 33 56Q-18 83 -54 49Z',a)+
    pathD('M-47 41Q43 85 76 -18Q66 36 44 54Q7 77 -47 41Z',dots)+
    pathD('M-10 -63L-40 -85L-12 -78L2 -104L8 -72L56 -62L20 -54L29 -35L-5 -50L-40 -31L-31 -56L-66 -56Z',i)+
    line('M-56 -9Q-53 -24 -43 -28',p,9)+circle(-58,7,4,p)
  const greens=draw('M-25 5Q-26 -59 -61 -92C-105 -122 -105 -188 -59 -191C-80 -244 -13 -271 14 -239C53 -260 92 -225 77 -185C114 -165 92 -115 53 -102Q15 -71 25 1Z',b)+
    pathD('M2 -81Q-49 -144 -26 -227Q-90 -213 -60 -180Q-106 -153 -66 -111Z',dots)+
    draw('M-25 7Q-54 -14 -33 -80Q-17 -123 -13 -179Q7 -154 2 -76Q17 -127 52 -144Q43 -110 27 -70Q50 -15 24 6Q0 19 -25 7Z',p,5)+
    line('M-9 -159L-30 -213M-22 -119L-60 -152M15 -105Q15 -182 46 -206',i,5)
  const awning=each(12,k=>{
    const j=k-1,x=120*j
    const d='M'+(x*.88+72)+' -18H'+((x+120)*.88+72)+'L'+(x+120)+' 85Q'+(x+59)+' 171 '+x+' 85Z'
    return draw(d,j%2?r:p,5)+pathD('M'+x+' 84h120Q'+(x+59)+' 168 '+x+' 84Z',j%2?dots:p)
  })+line('M-8 84H1210',i,5)
  const booth=pathD('M0 310L1200 130V810H0Z',dots)+
    each(2,j=>box(54+1062*j,55,30,520,i)+box(61+1062*j,55,12,519,y))+
    '<g transform="scale(1 .79)">'+
    mount(0,14,0,each(10,j=>pathD('M'+(120*j)+' 42h120v46q-60 89 -120 0Z',i)))+awning+'</g>'
  const side=box(-270,10,539,239,i)+
    each(2,k=>box(-263,25+k*90,525,76,y,7)+box(-263,25+k*90,525,14,p)+
      box(-247,41+k*90,493,18,dots)+circle(-227,71+k*90,8,i)+circle(223,71+k*90,8,i))+
    box(-270,-3,539,33,i,7)+box(-264,2,527,17,p,4)
  const market=box(0,542,1200,258,i)+
    [[6,504,-8,1.05],[164,507,17,1.14],[331,519,-16,.94],[79,615,-16,1.14],[251,609,11,1.1],[408,606,-4,1]]
      .map(([x,z,t,s])=>mount(x,z,t,tomato,s)).join('')+
    [[887,629,-21,.87],[998,662,-19,1.04],[1075,614,4,.99],[1164,620,16,1.06],[992,695,15,.83]]
      .map(([x,z,t,s])=>mount(x,z,t,greens,s)).join('')+
    mount(160,633,6,side)+mount(1032,633,-6,side)
  const bubble=(c,flip,inside)=>{
    const d='M-48 74Q-150 47 -126 -36Q-110 -108 -6 -108Q117 -108 132 -27Q150 64 33 77L-95 132Z'
    const body='<g transform="scale('+flip+' 1)">'+
      mount(7*flip,13,0,pathD(d,i))+draw(d,c,9)+
      pathD('M-96 40Q21 108 120 -26Q115 54 26 69L-71 116L-29 67Z',dots)+'</g>'
    return body+inside
  }
  const root=each(6,j=>line('M'+(j*5-13)+' 0q'+(j*3-10)+' 14 '+(j*6-15)+' 18t'+(j*2-7)+' '+(17-j%3*4),i,3.5))
  const stem=(rot,s,x)=>mount(x,69,rot,draw('M-15 -36Q-13 18 -26 90Q-29 130 0 130Q32 129 25 88Q13 28 17 -36Z',w,6)+
    pathD('M-12 -32L13 -32Q8 29 22 86Q-2 51 -12 -32Z',b)+
    line('M-9 92L-6 68M6 117L15 109',b,4)+mount(0,130,0,root),s)
  const leaf=(d,c,v,k)=>draw(d,c,6)+line(v,k,5)
  const scallions=
    leaf('M-53 60Q-75 -102 -135 -188Q-81 -200 -28 51Z',b,'M-110 -168Q-86 -122 -77 -85',p)+
    leaf('M-37 49Q-68 -132 -75 -251Q-23 -263 -6 60Z',i,'M-62 -218Q-42 -161 -39 -87',b)+
    leaf('M-25 30Q-28 -87 3 -223Q43 -231 7 44Z',b,'M-10 -73L5 -188',p)+
    leaf('M3 40Q5 -143 75 -255Q103 -214 35 72Z',i,'M24 -56Q28 -114 66 -217',b)+
    leaf('M23 61Q78 -190 141 -209Q135 -148 50 53Z',b,'M75 -68Q99 -145 125 -180',p)+
    leaf('M31 55Q107 -99 163 -117Q167 -86 57 65Z',i,'M85 -5L144 -94',b)+
    leaf('M-18 61Q-84 -78 -164 -100Q-129 -32 -46 64Z',i,'M-141 -85L-66 -13',b)+
    stem(8,.92,-36)+stem(-9,.88,37)+stem(-1,1.04,1)+
    draw('M-63 22Q-5 36 67 17L62 59Q-11 74 -63 61Z',r,6)+
    line('M-58 45Q-8 57 59 40',a,6)+line('M-43 34L-26 36',p,5)+
    draw('M45 37C76 -28 142 -7 108 27Q99 40 45 37Z',r,5)+
    draw('M53 36Q109 32 135 68L97 61L85 81Z',r,5)+
    draw('M50 40Q101 79 64 110L59 87L38 92Z',r,5)+
    circle(50,38,16,i)+circle(51,36,11,r)
  const card='M-190 -273L184 -278Q208 -279 209 -256L208 253Q205 275 186 274L-193 272Q-209 270 -208 248L-210 -251Q-210 -272 -190 -273Z'
  const sketch=mount(13,15,0,pathD(card,i))+draw(card,p,9)+
    line('M-189 -210L-191 -255L-148 -254M135 -256L188 -257L186 -219M-188 203L-189 250L-144 248M135 250L185 249L185 211',r,5)+
    ellipse(7,-1,156,164,y)+ellipse(7,-1,156,164,paperDots)+
    mount(-3,-7,7,scallions,.97)+line('M-124 116L-156 141M-114 132L-128 163M116 47L148 59M112 68L137 88',r,7)
  const fingers=draw('M712 517C765 468 793 472 808 504Q845 495 850 536Q881 540 886 572Q907 590 900 630L895 671L909 700L795 755L716 669Z',y,8)+
    line('M808 504L803 533M850 536L841 565M886 572L877 595',i,6)
  const hold=pathD('M758 647L826 648L886 667L913 708L792 758L748 700Z',y)+
    pathD('M763 615L757 662L813 710L780 654Z',dots)+
    pathD('M798 761Q708 717 689 649L655 582C634 536 677 510 707 545L757 608Q792 618 817 655L833 733Z',y)+
    line('M798 761Q708 717 689 649L655 582C634 536 677 510 707 545L757 608Q792 618 817 655',i,8)+
    draw('M676 585Q651 547 678 544Q688 543 706 564Z',p,4)+
    draw('M765 735L914 658L1061 840H824Z',r,8)+line('M790 756L928 685',p,12)
  return field(b)+booth+market+
    mount(0,19,0,fingers)+mount(528,441,-6,draw(card,y,9)+line(card,dots,4),.91)+
    mount(584,425,9,sketch,.985)+mount(0,19,0,hold)+
    mount(321,259,-7,bubble(p,1,mount(-3,-6,9,tomato,.82)),.81)+
    mount(891,264,5,bubble(y,-1,each(3,j=>circle(j*56-56,-17,16,i))),.785)+
    spark(147,339,32,p)+spark(867,146,19,p)+spark(1066,191,24,p)
})

art('foley','指尖下的雨','手指轻敲红黄相间的伞面，悬在一旁的录音话筒收下雨点般的声响。','petrol',({i,b,p,y,a,r,w})=>{
  const edged=(d,c,n=12)=>line(d,i,n)+pathD(d,c)
  const drop=(x,z,s,c)=>mount(x,z,21,
    pathD('M0 -45C-2 -28 -20 -7 -20 7A20 20 0 0 0 20 7C20 -7 2 -28 0 -45Z',c)+
    line('M-10 4Q-12 10 -6 15',c===p?b:p,4),s)
  const drizzle=each(18,j=>each(5,k=>{
    const x=74*j-29*k+13*(j%3),z=191*k-(51*j)%153
    return line('M'+x+' '+z+'l-39 96',j%4?b:p,j%4?3:5)
  }))
  const hand=edged('M159 82L304 103L346 181L297 255Q283 275 261 261L213 216L137 194Z',p)+
    edged('M214 130L299 114L352 168L369 257C375 289 338 302 324 274L296 211L258 191L192 185Z',p)+
    edged('M225 98L337 88L409 152L439 258C448 294 403 307 390 277L356 195L296 163L251 185L191 177Z',p)+
    edged('M167 63C240 78 293 24 355 34Q392 35 426 63L499 119Q511 129 514 147L529 263C534 302 482 309 474 269L451 171L389 133Q339 158 289 157Q252 189 224 198L151 194Z',p)+
    pathD('M169 146Q259 153 314 115Q275 175 224 198L151 194Z',dots)+
    line('M272 235L280 249M485 253L489 272Q493 285 509 278L507 252Q495 246 485 253ZM399 248L409 272M336 250L344 269M468 192L483 189M423 94Q437 88 443 93',a,4)+
    edged('M-25 -48L240 48L197 226L-34 187Z',r)+pathD('M-23 86L213 179L197 226L-24 188Z',a)+
    mount(209,135,14,box(-39,-106,82,212,i,8)+box(-33,-100,70,200,y,5)+
      each(8,j=>box(-33,-89+24*j,68,6,r))+box(12,-100,10,200,p))
  const mic=box(-27,-267,54,70,i,8)+box(-18,-258,36,58,b,3)+
    each(3,j=>box(-21,-248+11*j,42,6,i))+
    box(-62,-209,124,218,i,18)+box(-54,-201,108,205,b,11)+
    box(-42,-197,17,184,p,7)+box(23,-200,26,192,dots,8)+
    box(-65,-48,130,148,i,59)+box(-57,-41,114,133,p,53)+
    clip(box(-57,-41,114,133,p,53),
      ellipse(52,10,49,93,b)+each(22,j=>line('M-70 '+(j*11-92)+'l144 87M70 '+(j*11-92)+'l-144 87',i,3)))+
    line('M-47 54Q-41 70 -24 79',w,6)+
    box(-63,-61,126,32,i,5)+box(-55,-53,110,15,y,3)+
    line('M-84 -153V-75H84V-153M-84 -149H84',i,19)+
    line('M-80 -151L22 -77L80 -151M-80 -77L-22 -151L80 -77',p,5)+
    box(-92,-161,184,15,y,5)+box(-92,-82,184,15,y,5)+
    circle(87,-113,27,i)+circle(87,-113,17,r)+circle(87,-113,6,p)
  const rib='M219 562C239 398 392 296 605 288C813 294 980 406 1001 562Q915 499 831 576Q721 503 606 590Q484 509 375 576Q298 504 219 562Z'
  const canopy=line('M606 368V688C606 770 488 772 488 691',i,48)+
    line('M606 368V688C606 770 488 772 488 691',y,31)+
    line('M611 625V688Q611 718 587 737',p,6)+
    line('M606 611V682',p,10)+line('M605 258V303',i,32)+line('M605 258V302',y,17)+
    edged(rib,r,17)+pathD('M219 562C239 398 392 296 605 288Q405 340 375 576Q298 504 219 562Z',y)+
    pathD('M605 288Q808 340 831 576Q721 503 606 590Z',y)+
    pathD('M605 288C813 294 980 406 1001 562Q915 499 831 576Q961 412 605 288Z',dots)+
    pathD('M375 576Q406 341 605 288Q473 344 468 551Q420 550 375 576Z',a)+
    pathD('M606 590L605 288Q632 491 693 551Q650 556 606 590Z',dots)+
    line('M375 576Q405 340 605 288Q808 340 831 576M605 288L606 590',i,6)+
    line('M248 486Q292 379 426 334M654 315Q743 350 789 459',p,7)+
    [[219,562],[375,576],[606,590],[831,576],[1001,562]].map(([x,z])=>circle(x,z,10,p)).join('')
  const ripples=(x,z,s)=>mount(x,z,0,each(3,j=>'<ellipse rx="'+(43+j*62)+'" ry="'+(7+11*j)+'" stroke="'+(j===0?p:b)+'" stroke-width="4" fill="none"/>'),s)
  return field(i)+circle(604,375,360,b)+circle(604,375,360,dots)+drizzle+
    pathD('M-18 637Q607 585 1223 641V850H-18Z',i)+
    ripples(156,697,1.28)+ripples(881,670,.78)+ripples(1095,757,1.15)+ripples(359,788,.68)+
    drop(139,634,.96,p)+drop(866,622,.65,b)+drop(1067,694,1.1,p)+
    drop(96,405,.88,b)+drop(179,312,.47,p)+drop(1121,348,1.12,b)+drop(1043,483,.58,p)+
    line('M920 153L1220 281',i,35)+line('M920 153L1220 281',p,15)+
    line('M913 6Q1039 -54 1064 64Q1094 187 1221 133',b,9)+
    canopy+hand+mount(786,176,39,mic)+
    each(3,j=>mount(545,235,-27,line('M'+(29+j*25)+' -'+(15+j*12)+'q'+(13+j*9)+' '+(15+j*12)+' 0 '+(30+j*24),p,7)))+
    line('M538 265L550 246M522 313L546 338M477 315L452 341M500 319L499 357',p,7)+
    spark(753,172,32,w)+spark(1032,288,43,y)+spark(144,514,31,p)
})

art('shadow','影子碰面了','黄昏的回廊里，人影的指尖与树影的叶尖在地砖上相接，取景框和相机背屏把这一刻框了起来。','berry',({i,b,p,y,a,r})=>{
  const arcade='M-15 -24H1215V81Q1104 -52 1019 92V261H911V143C894 -23 527 -14 503 143V216H427V149C420 54 239 55 226 149V191H173V143Q90 39 -15 138Z'
  const ledge='M0 167L1200 264V287L0 178Z'
  const sunset=field(b)+circle(739,161,166,r)+circle(739,161,149,y)+circle(739,161,120,p)+
    pathD('M-30 157L249 129L359 153L573 98L787 190L1077 113L1218 159V298H-30Z',r)+
    pathD('M-30 157L249 129L359 153L573 98L787 190L1077 113L1218 159V298H-30Z',dots)+
    pathD('M0 144L149 117L189 148L384 128L631 192L854 146L1042 207L1207 168V285H-13Z',a)+
    pathD('M0 151L1200 244V281L0 171Z',i)+
    pathD('M0 159L1200 252V265L0 168Z',y)+pathD(ledge,a)+
    line('M548 92H611M581 79H668M801 128H905M769 141H838',p,5)+
    mount(19,2,0,pathD(arcade,a))+pathD(arcade,i)+
    pathD('M427 201H503V219H427ZM911 230H1019V265H911ZM173 176H226V193H173Z',a)+
    pathD('M427 201L503 205V212L427 208ZM911 230L1019 238V248L911 240ZM173 177L226 179V185L173 183Z',b)
  const floor=pathD('M0 178L1200 287V830H-4Z',y)+
    pathD('M0 178L174 193L-10 340ZM227 198L427 217L0 697V421ZM1021 270L1182 287L1218 631V845H1133Z',b)+
    pathD('M0 178L174 193L-10 340ZM227 198L427 217L0 697V421ZM1021 270L1182 287L1218 631V845H1133Z',dots)+
    pathD('M427 212L503 215L-40 740V635ZM911 249L1019 255L1296 825H1162ZM174 186L227 191L-7 435V334Z',a)+
    pathD('M503 215L912 249L1080 841H7Z',y)+
    each(7,j=>line('M'+(j*198-10)+' '+(178+j*18)+'L'+(j*411-671)+' 840',r,2))+
    line('M-21 210L1220 322M-21 251L1220 368M-21 344L1220 479M-21 453L1220 603M-21 625L1220 790',r,3)
  const person=pathD('M178 823L318 554L344 449L322 474L318 514Q335 532 332 542Q326 545 319 535L320 554Q316 563 312 551Q309 566 304 554Q298 562 295 548L287 529L287 511L284 453L356 379Q371 367 408 382L422 356Q402 346 404 311C409 259 480 241 506 290Q517 305 508 323L512 343L503 344L491 363Q485 373 465 369L454 395L485 405L530 428L580 385L586 368L599 351Q606 350 603 360L600 370L622 354Q632 351 627 362L604 386L592 397L555 451Q541 472 516 463L464 445L424 555L424 587L410 831H349L368 635L263 831Z',i)+
    pathD('M373 372Q346 361 322 389L276 450Q268 466 286 474L316 476L359 430L384 382Z',i)+
    pathD('M403 326Q372 295 412 267Q447 234 481 261L530 305L479 294Q435 308 403 326Z',i)
  const leaf=(x,z,t,s)=>mount(x,z,t,pathD('M0 0Q-43 -61 0 -125Q51 -59 0 0Z',i),s)
  const branches=pathD('M1218 657Q1070 509 901 453Q850 435 816 412Q756 392 697 399L664 402L690 391L759 383Q724 359 696 337Q747 362 782 378L841 391Q788 324 747 312L688 290L753 303Q812 325 872 398Q998 447 1094 487L1022 396L941 338L1031 380L1090 434L1215 506Z',i)+
    pathD('M952 458Q874 460 840 483L801 531L830 482L879 447L852 422ZM1101 504L1128 405L1090 334L1142 390L1156 469Z',i)+
    [[709,393,-69,.77],[726,387,-27,.45],[726,394,-127,.71],[783,391,-151,.73],
     [752,306,-69,.6],[790,334,-32,.8],[814,358,21,.65],[840,383,53,.93],
     [845,474,-87,.52],[843,476,-123,.67],[863,470,-174,.51],[920,451,155,.82],
     [1030,383,-69,.92],[1048,412,-37,1.08],[1113,393,-18,.88],[1130,411,24,1.08],
     [1152,460,54,.79],[1062,506,-167,.98],[1170,557,165,1.25]]
      .map(v=>leaf(...v)).join('')
  const corners=(x,z,w,h,l,c,d)=>mount(x,z,0,
    line('M0 '+l+'V0H'+l+'M'+(w-l)+' 0H'+w+'V'+l+'M0 '+(h-l)+'V'+h+'H'+l+
      'M'+(w-l)+' '+h+'H'+w+'V'+(h-l),c,d,'square'))
  const focus=corners(558,301,129,109,24,p,7)
  const scene=sunset+floor+person+branches+focus
  const dial=box(-43,-48,86,53,i,9)+box(-35,-41,70,41,b,4)+
    each(7,j=>box(-31+j*9,-38,5,29,i,1))
  const camera=mount(57,7,0,dial,.76)+mount(391,6,0,dial)+
    pathD('M82 19L114 -65H263L292 19Z',i)+pathD('M96 13L122 -54H249L274 13Z',p)+
    box(-8,-11,489,283,i,28)+box(3,1,466,252,p,17)+box(3,26,468,221,b,19)+
    box(121,-42,133,69,i,12)+box(133,-31,108,47,a,8)+box(146,-25,82,34,i,6)+
    line('M153 0L172 -19H207L189 0Z',b,3)+
    box(12,31,334,231,i,14)+box(19,37,320,220,a,9)+
    mount(25,44,0,clip(box(0,0,1200,800,i),scene+corners(102,83,994,630,109,p,18)),.255)+
    box(359,36,95,32,i,15)+circle(379,52,8,p)+circle(430,52,9,r)+
    circle(406,134,51,i)+ring(406,134,40,p,5)+circle(406,134,21,y)+
    each(4,j=>mount(406,134,90*j,circle(0,31,4,p)))+
    box(364,197,81,17,i,8)
  return scene+corners(249,79,699,627,68,p,10)+
    line('M594 67H606M594 717H606M232 385V397M965 385V397',p,7)+
    line('M888 729C976 831 1030 620 1140 671Q1203 701 1212 769',i,24)+
    mount(571,548,7,camera,.97)
})

art('busgame','下一站换乘','公交线路在桌游地图上交会，红色小巴停在两枚棋子之间，桌边叠着两张打孔车票。','ocean',({i,b,p,r,a,y,w})=>{
  const board='M-90 348L820 30L1290 220V528L393 841L-90 644Z'
  const stop=(x,z,hub=false)=>ellipse(x,z,hub?44:25,hub?23:14,i)+ellipse(x,z,hub?35:16,hub?17:8,p)+
    (hub?ellipse(x,z,16,8,i):'')
  const map=pathD(board,i)+mount(0,-17,0,pathD(board,y))+mount(0,-25,0,pathD(board,i))+
    mount(0,-35,0,pathD(board,p))+
    clip(pathD('M-90 313L820 -5L1290 185V493L393 806L-90 609Z',p),
      each(11,k=>line('M-170 '+(123+k*79)+'l1580 -550M-90 '+(-313+k*98)+'l1510 610','#E9DCB9',5))+
      pathD('M-36 394Q225 535 394 470T752 458Q853 513 1270 384V461Q929 584 714 516T376 530Q210 601 -36 479Z',b)+
      line('M-40 388L276 278L533 382L1034 208L1288 310M625 785L431 707L932 532L1265 668',y,19)+
      line('M-30 516L210 432L350 488V598L562 684L772 611V578L1028 448L1258 362',r,19)+
      line('M-20 687L377 532L546 562L1028 448V326L1290 235M514 10L974 196L1256 98',i,17)+
      line('M148 785V674L476 560L503 460M1188 46L861 160V271L1139 383L1288 332',b,18)+
      [[115,334],[218,299],[86,475],[210,432],[127,635],[148,674],[350,598],[455,641],[562,684],[625,662],
        [675,531],[772,509],[902,478],[865,531],[772,578],[1028,448],[1028,326],[1145,285],[1144,252],[974,196],[861,160],[767,112]]
        .map(([x,z])=>stop(x,z)).join('')+stop(148,627,true)+stop(1028,442,true)+stop(1139,383,true))
  const pawn=(c,d,h)=>ellipse(-17,9,82,29,i)+ellipse(0,0,72,29,i)+
    pathD('M-71 0Q-75 -32 -51 -54Q-25 -98 -27 -124H27Q25 -98 51 -54Q75 -32 71 0Z',i)+
    pathD('M-62 -6Q-64 -32 -43 -50Q-14 -93 -20 -126H20Q14 -93 43 -50Q64 -32 62 -6C52 19 -52 19 -62 -6Z',c)+
    pathD('M-62 -6Q-64 -32 -43 -50Q-14 -93 -20 -126H6Q-20 -55 -8 12Q-53 12 -62 -6Z',d)+
    line('M-52 -34Q-6 -8 52 -34',i,6)+line('M26 -82L37 -58',h,8)+
    circle(0,-153,57,i)+circle(0,-153,48,c)+pathD('M-32 -188A48 48 0 0 0 30 -116Q-34 -125 -32 -188Z',d)+
    ellipse(18,-172,10,14,h)
  const tire=ellipse(-9,5,51,53,i)+ellipse(0,0,47,53,i)+ellipse(0,0,34,38,p)+ellipse(0,0,24,28,b)+
    ellipse(0,0,14,17,i)+ellipse(4,-5,4,5,p)+each(6,k=>ellipse(29*cos(k*PI/3),33*sin(k*PI/3),2.5,3,i))
  const side=box(0,0,316,234,i,15)+box(8,7,300,217,r,10)+box(9,48,298,101,p,3)+
    box(9,155,298,9,y)+box(9,171,298,47,a)+box(9,171,298,47,dots)+
    each(3,k=>mount(18+72*k,57,0,box(0,0,66,81,i,7)+box(8,8,50,65,b,3)+
      pathD('M8 63L41 8H57L18 73H8Z',p)+line('M4 28H61',i,4)))+
    box(234,53,65,160,i,7)+each(2,k=>box(241+29*k,61,22,123,b,3)+box(241+29*k,137,22,47,y,2))+
    each(4,k=>box(111,183+8*k,53,4,i,2))+box(13,176,16,24,y,4)+box(18,20,89,8,p,4)+
    mount(70,224,0,tire)+mount(204,224,0,tire)+box(258,200,43,5,p,2)
  const face=box(0,0,249,236,i,16)+box(8,7,233,218,r,12)+box(42,11,166,38,i,11)+
    box(58,21,134,17,y,6)+box(10,52,229,99,p,9)+box(17,58,215,86,i,7)+
    box(25,65,199,71,b,3)+pathD('M48 136L94 65H128L82 136ZM92 136L138 65H148L102 136ZM158 136L204 65H219L174 136Z',p)+
    line('M125 62V139M47 136L90 111M149 136L194 111',i,7)+
    box(9,153,231,10,y)+box(84,173,83,34,i,9)+each(3,k=>box(93,179+k*9,65,4,b,2))+
    each(2,k=>mount(45+160*k,185,0,circle(0,0,24,i)+circle(0,0,17,y)+circle(4,-4,10,w)))+
    box(-3,211,254,23,i,10)+box(6,214,236,9,p,4)+box(101,211,48,18,y,3)
  const bus=pathD('M291 426L513 350L858 499L601 604L317 512Z',i)+
    ellipse(780,487,51,52,i)+
    pathD('M285 245Q282 224 300 217L516 141Q531 135 553 143L825 253Q847 262 849 282L602 378Z',i)+
    pathD('M299 229L523 150Q531 148 545 153L831 268L600 351Z',p)+
    pathD('M299 229L523 150Q531 148 545 153L313 235Z',y)+
    pathD('M639 334L831 268L745 232Z',dots)+
    pathD('M427 219L541 179L705 245L589 286Z',i)+pathD('M427 211L541 171L705 237L589 278Z',b)+
    each(7,k=>line('M'+(462+k*18)+' '+(211+k*7.3)+'l78 -27',i,5))+
    '<g transform="matrix(1 .404 0 1 285 224)">'+side+'</g>'+
    '<g transform="matrix(1 -.349 0 1 598 350)">'+face+'</g>'+
    line('M838 327L860 319L870 332M612 402L585 387L575 395',i,7)+
    box(861,326,21,45,i,8)+box(871,331,7,30,y,4)+box(564,391,23,45,i,8)+box(568,395,10,31,y,6)
  const ticket=(c,d)=>{
    const cut='M-157 -65H157V-16A16 16 0 0 0 157 16V65H-157V16A16 16 0 0 0 -157 -16Z'
    return mount(3,12,0,pathD(cut,i))+pathD(cut,c)+line(cut,i,6)+
      each(9,j=>box(68,-59+14*j,4,8,i,1))+
      box(-129,-45,72,86,i,11)+box(-122,-31,58,32,c,4)+line('M-95 -29V0',i,4)+
      circle(-115,20,7,c)+circle(-72,20,7,c)+box(-119,33,11,17,i,5)+box(-78,33,11,17,i,5)+
      line('M-29 28V6L4 -12H35V-36',d,9)+circle(-29,28,11,i)+circle(35,-36,11,i)+
      each(3,k=>circle(111,-33+k*33,10,i))
  }
  return field(i)+pathD('M0 0H493L0 175ZM1200 570V800H560Z',b)+
    pathD('M0 0H493L0 175ZM1200 570V800H560Z',dots)+
    map+mount(932,233,0,pawn(y,r,p),.86)+bus+mount(280,700,0,pawn(r,a,y),.91)+
    mount(892,649,-20,ticket(r,p),.91)+mount(818,689,-5,ticket(y,r),.97)+
    line('M339 161L326 112M365 148L381 106M309 177L272 160',y,9)
})

art('steambun','压出一朵花','竹蒸屉里的花卷层层翻开，一双筷子压在面卷中央，葱花点在褶里。','petrol',({i,b,p,y,r,a,w})=>{
  const dough='#FFD887', leaf='#388047', lime='#AACA50', cane='#DA671E'
  const onion=(x,z,t,s=1)=>mount(x,z,t,pathD('M-19 -3V6C-19 21 19 21 19 6V-3Z',i)+ellipse(0,-3,19,12,leaf)+
    ellipse(0,-4,15,9,lime)+ellipse(0,-4,9,5,leaf),s)
  const chop=(x,z,t,s=1)=>mount(x,z,t,pathD('M-12 -9L13 -7L9 10L-14 7Z',leaf)+pathD('M-12 -9L13 -7L10 0L-13 -2Z',lime),s)
  const cloud=pathD('M10 18C139 -67 -109 -68 38 -188C-43 -95 158 -69 10 18Z',p)+
    pathD('M-27 -7C24 -73 -122 -67 -43 -142C-65 -76 51 -76 -27 -7Z',b)
  const cloth=pathD('M-30 605L1220 237V835H-30Z',b)+
    each(9,k=>line('M-20 '+(650+k*39)+'l1280 -378',i,k%3?3:12))+
    each(13,k=>line('M'+(k*110-125)+' '+(635-k*32.5)+'l250 801',i,k%3?3:11))
  const wall='M187 404H985V542C985 820 187 820 187 542Z'
  const basket=ellipse(615,647,456,119,i)+pathD(wall,i)+
    pathD('M198 410H974V539C974 805 198 805 198 539Z',y)+
    pathD('M198 420H390L389 709Q198 661 198 539Z',cane)+
    pathD('M198 420H390L389 709Q198 661 198 539Z',dots)+
    pathD('M867 408L974 409V540Q976 621 867 677Z',cane)+
    each(3,k=>line('M198 '+(427+[14,82,96][k])+'c0 266 776 266 776 0',a,k===1?8:4))+
    each(5,k=>{
      const x=[275,408,574,753,908][k], z=[554,602,624,607,562][k]
      return mount(x,z,0,box(-11,-4,22,90,a,9)+box(-6,-1,11,86,dough,5)+
        each(3,j=>box(-9,11+22*j,18,8,a,4)))
    })+
    ellipse(586,414,399,208,i)+ellipse(586,398,399,208,i)+ellipse(586,398,389,198,y)+
    ellipse(586,398,375,186,p)+ellipse(586,398,366,178,a)+
    ellipse(586,412,355,161,i)+
    clip(ellipse(586,412,355,161,p),each(14,k=>mount(206+58*k,314,26,box(-24,-240,46,644,cane)+
      line('M-14 -225V380M-5 -210V390',y,4)+box(7,-190,12,560,dots))))
  const shell='M-3 -52C23 -134 101 -152 154 -115Q205 -95 209 -43Q258 4 220 58Q208 106 164 112Q93 149 36 106Q9 100 -5 62Z'
  const petal=pathD(shell,dough)+line(shell,a,8)+
    pathD('M18 -45C56 -156 161 -144 195 -65C211 15 137 56 30 35Q151 23 150 -46Q148 -81 108 -76Q74 -76 47 -37Z',p)+
    pathD('M16 15C45 -93 144 -110 150 -51Q162 9 34 39C108 39 184 12 182 -52C179 -137 55 -135 16 15Z',y)+
    pathD('M16 15C62 -93 146 -89 143 -43C138 -2 55 16 33 23Q102 -9 101 -32Q94 -60 16 15Z',p)+
    pathD('M27 27Q72 -27 95 -27C101 -13 63 6 27 27Z',leaf)+
    pathD('M16 51C133 88 233 15 204 -60Q252 -1 212 48Q169 121 16 51Z',p)+
    pathD('M23 71C111 124 191 92 213 59Q167 171 23 71Z',p)+
    pathD('M20 55Q158 105 215 26Q157 119 20 55Z',cane)+
    pathD('M28 46Q188 47 202 -47Q204 53 28 46Z',leaf)+
    line('M34 -64Q85 -141 152 -102',w,12)+line('M107 -61Q139 -60 130 -35',w,8)+
    line('M40 27Q173 -1 143 -66',cane,5)+line('M91 110Q131 122 168 101',w,6)+
    onion(183,18,-23,.84)+chop(53,-49,26,.67)+chop(128,85,-22,.74)+onion(157,-90,39,.61)
  const roll=ellipse(0,45,222,93,a)+ellipse(0,50,224,92,dots)+
    pathD('M-218 32Q-184 151 -64 120Q12 134 48 118Q215 138 221 29Z',dough)+
    line('M-218 32Q-184 151 -64 120Q12 134 48 118Q215 138 221 29',a,6)+
    '<g transform="scale(-1 1)">'+mount(0,9,12,petal,.93)+'</g>'+mount(-2,-2,-11,petal)+
    pathD('M-29 -57Q0 -15 27 -61Q15 12 36 75Q13 115 -27 99Q-8 39 -29 -57Z',dough)+
    pathD('M-18 -19Q-5 21 -13 85Q11 95 14 69Q6 31 21 -28Q-4 12 -18 -19Z',y)+
    onion(-56,75,31,.96)+chop(33,68,16,.83)+onion(73,-24,-28,.74)
  const stick=pathD('M-11 70L-22 -729H22L11 70Q0 90 -11 70Z',i)+
    pathD('M-6 67L-15 -721H15L6 67Q0 78 -6 67Z',r)+
    pathD('M-6 67L-15 -721H-3L-3 70Z',a)+
    pathD('M-6 68L-8 -106H8L6 68Q0 79 -6 68Z',y)+
    line('M2 62L3 -94M6 -126L10 -683',dough,4)+
    each(3,k=>box(-15,-408+k*24,30,k===1?12:5,p,2))
  return field(i)+circle(277,163,232,r)+pathD('M54 221Q282 163 382 -47L557 -29L77 491Z',dots)+
    cloth+mount(265,281,-8,cloud,1.38)+mount(450,154,22,cloud,.95)+mount(974,274,9,cloud,.81)+
    basket+mount(358,350,-28,roll,.57)+mount(812,330,20,roll,.57)+
    mount(578,384,22,roll,1.01)+
    mount(612,343,41,mount(-14,0,-3,stick)+mount(14,0,3,stick))+
    onion(635,119,28,1.12)+chop(569,181,-22,.9)+chop(592,82,30,.73)+
    onion(1062,200,-18,.88)+chop(1048,252,69)+
    onion(1054,581,32,1.14)+onion(1096,618,-35,.73)+chop(1021,617,-24,.96)+chop(126,568,-24)+
    onion(151,599,-26,.9)+chop(119,624,18,.68)
})

async function build(){
  const out=process.argv[2]
  if(!out)throw Error('请指定输出图形素材的目录')
  fs.mkdirSync(out,{recursive:true})
  const known={}
  for(const {key,svg,...meta} of rows){
    const bytes=await sharp(Buffer.from(svg)).png({palette:true,colours:96,dither:0,effort:7}).toBuffer()
    fs.writeFileSync(path.join(out,key+'.png'),bytes)
    known[key]={...meta,sha256:createHash('sha256').update(bytes).digest('hex')}
  }
  fs.writeFileSync(path.join(out,'社团版画.json'),JSON.stringify(known,null,2)+'\n')
  console.log('已写入 '+rows.length+' 张活动版画。')
}
build().catch(e=>{console.error(e.message);process.exitCode=1})
