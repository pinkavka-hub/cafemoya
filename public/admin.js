const $=i=>document.getElementById(i),NS='http://www.w3.org/2000/svg';
const el=(t,a={},...d)=>{const e=document.createElement(t);for(const k in a)k==='style'?e.style.cssText=a[k]:e.setAttribute(k,a[k]);e.append(...d);return e};
const sv=(t,a={},...d)=>{const e=document.createElementNS(NS,t);for(const k in a)e.setAttribute(k,a[k]);e.append(...d);return e};
const cis=n=>(n||0).toLocaleString('cs-CZ'),tvar=(n,a,b,c)=>cis(n)+' '+(n===1?a:n>1&&n<5?b:c),velke=t=>t[0].toUpperCase()+t.slice(1);
const nazev=(typ,k)=>{try{return velke(new Intl.DisplayNames('cs',{type:typ}).of(k))}catch{return k}};
let popisky={predmety:{},ukoly:{}},posledni=null;

function ukaz(co){for(const i of['vstup','prehled'])$(i).hidden=i!==(co==='prehled'?'prehled':'vstup');for(const i of['prihlas','bezhesla','potiz'])$(i).hidden=i!==co;if(co==='prihlas')$('heslo').focus()}
async function nacti(){
  const dni=document.querySelector('[name=dni]:checked').value;
  try{
    const r=await fetch('/api/statistiky?dni='+dni,{cache:'no-store'});
    if(r.status===401)return ukaz('prihlas');if(r.status===503)return ukaz('bezhesla');if(!r.ok)throw 0;
    posledni={...await r.json(),dni:+dni};vykresli(posledni);ukaz('prehled');
  }catch{ukaz('potiz')}
}
const datum=d=>new Date(d+'T12:00:00'),den=d=>datum(d).toLocaleDateString('cs-CZ',{day:'numeric',month:'numeric'}),cely=d=>datum(d).toLocaleDateString('cs-CZ',{weekday:'long',day:'numeric',month:'long',year:'numeric'});
const plus=(d,n)=>{const x=datum(d);x.setDate(x.getDate()+n);return x.toLocaleDateString('sv-SE')};

function sloupce(s){ // dny, nebo měsíce; {k,kratce,dlouze,lide,stazeni}
  const m=new Map(s.dny.map(x=>[x.den,x])),od=s.od||s.zacatek,dni=Math.round((datum(s.dnes)-datum(od))/864e5)+1;
  if(dni<=92)return Array.from({length:Math.max(dni,s.od?0:7)},(_,i)=>{const d=plus(s.dnes,i+1-Math.max(dni,s.od?0:7)),x=m.get(d)||{};return{kratce:den(d),dlouze:cely(d),mereno:d>=s.zacatek,lide:x.lide||0,stazeni:x.stazeni||0}});
  const M=new Map();for(let r=+od.slice(0,4),n=+od.slice(5,7);;){const k=r+'-'+String(n).padStart(2,'0');M.set(k,{kratce:n+'/'+String(r).slice(2),dlouze:datum(k+'-01').toLocaleDateString('cs-CZ',{month:'long',year:'numeric'}),mereno:k>=s.zacatek.slice(0,7),lide:0,stazeni:0});if(k>=s.dnes.slice(0,7))break;if(++n>12){n=1;r++}}
  for(const x of s.dny){const q=M.get(x.den.slice(0,7));q.lide+=x.lide;q.stazeni+=x.stazeni}return[...M.values()];
}
function graf(titul,X,klic,barva,slovo){
  const W=Math.max(280,Math.min(1080,document.documentElement.clientWidth-32)-36),H=170,L=34,D=24,T=18,w=(W-L)/X.length,max=Math.max(...X.map(x=>x[klic]));
  const krok=[1,2,5,10,20,50,100,200,500,1000,2000,5000,10000,1e5].find(k=>max/k<=3)||1e6,strop=Math.max(krok,Math.ceil(max/krok)*krok),y=v=>T+(H-T-D)*(1-v/strop);
  const s=sv('svg',{viewBox:`0 0 ${W} ${H}`,role:'img','aria-label':titul+': '+X.filter(x=>x[klic]).map(x=>x.kratce+' '+x[klic]).join(', ')});
  for(let v=0;v<=strop;v+=krok){s.append(sv('line',{x1:L,x2:W,y1:y(v),y2:y(v),stroke:'var(--linka)','stroke-width':1}),sv('text',{x:L-8,y:y(v)+4,'text-anchor':'end'},cis(v)))}
  const sir=Math.min(24,Math.max(2,w-Math.max(2,w*.25))),kazdy=Math.ceil(46/w),vrch=max?X.findLastIndex(x=>x[klic]===max):-1;
  X.forEach((x,i)=>{
    const a=L+i*w,h=H-D-y(x[klic]),b=a+(w-sir)/2,r=Math.min(4,sir/2,h),g=sv('g',{tabindex:x[klic]?0:-1});
    g.append(sv('rect',{class:'pas',x:a,y:T-4,width:w,height:H-T-D+4}));
    if(h>0)g.append(sv('path',{fill:barva,d:`M${b} ${H-D}V${H-D-h+r}Q${b} ${H-D-h} ${b+r} ${H-D-h}H${b+sir-r}Q${b+sir} ${H-D-h} ${b+sir} ${H-D-h+r}V${H-D}Z`}));
    if(i===vrch)g.append(sv('text',{class:'hod',x:Math.min(a+w/2,W-8),y:y(x[klic])-5,'text-anchor':'middle'},cis(x[klic])));
    if((X.length-1-i)%kazdy===0)g.append(sv('text',{x:a+w/2,y:H-6,'text-anchor':i===X.length-1&&w<30?'end':'middle',...(i===X.length-1&&w<30?{x:W}:{})},x.kratce));
    const bub=e=>{const B=$('bub');B.replaceChildren(el('b',{},velke(x.dlouze)),el('br'),x.mereno?slovo(x[klic]):'tehdy se ještě neměřilo');B.hidden=false;const o=g.getBoundingClientRect(),q=B.getBoundingClientRect();B.style.left=Math.max(6,Math.min(innerWidth-q.width-6,o.left+o.width/2-q.width/2))+'px';B.style.top=Math.max(6,o.top-q.height-4)+'px'};
    g.addEventListener('pointerenter',bub);g.addEventListener('focus',bub);for(const t of['pointerleave','blur'])g.addEventListener(t,()=>$('bub').hidden=true);s.append(g);
  });
  return el('section',{class:'karta graf'},el('h2',{},titul),s);
}
const B={lide:'var(--lide)',otevreni:'var(--lide)',stazeni:'var(--staz)'},SL={lide:'Návštěvníci',otevreni:'Otevření',stazeni:'Stažení'};
function tabulka(titul,R,jmeno,kl){
  const max=Math.max(1,...R.flatMap(r=>kl.map(k=>r[k]||0)));
  const t=el('table',{},el('thead',{},el('tr',{},el('th',{scope:'col'},''),...kl.map(k=>el('th',{scope:'col'},el('span',{class:'znak',style:'--b:'+B[k]}),SL[k])))),
    el('tbody',{},...R.map(r=>el('tr',{},el('td',{},...[jmeno(r)].flat(),...kl.filter(k=>r[k]).map(k=>el('span',{class:'cara',style:`--b:${B[k]};width:${Math.max(1,r[k]/max*100)}%`}))),...kl.map(k=>el('td',{},cis(r[k])))))));
  return el('section',{class:'karta'},el('h2',{},titul),R.length?t:el('p',{class:'tise'},'V tomhle období nic.'));
}
function vykresli(s){
  const o=$('obsah');$('odkdy').textContent=s.zacatek?'Měří se od '+datum(s.zacatek).toLocaleDateString('cs-CZ')+'.':'';
  if(!s.zacatek)return o.replaceChildren(el('section',{class:'karta prazdno'},el('h2',{},'Zatím nic nenaměřeno'),el('p',{},'První čísla se objeví, jakmile někdo otevře cvičné listy.')));
  const q=s.souhrn,X=sloupce(s),poj=X.length&&X[0].kratce.includes('/')?' po měsících':' po dnech',dlazd=(t,n,p)=>el('section',{class:'karta'},t,el('b',{},cis(n)),el('span',{class:'tise'},p));
  const pr=k=>popisky.predmety[k]||k,ZAR={pocitac:'Počítač',mobil:'Mobil',tablet:'Tablet'};
  // všechny předměty z aplikace, i ty, které zatím nikdo neotevřel
  const vsechny=[...s.predmety,...Object.keys(popisky.predmety).filter(k=>!s.predmety.some(r=>r.k===k)).map(k=>({k}))];
  o.replaceChildren(
    el('div',{class:'cisla'},dlazd('Návštěvníci',q.lide,'dnes '+cis(s.dnesek.lide)),dlazd('Otevření stránky',q.otevreni,'včetně opakovaných'),dlazd('Stažená PDF',q.stazeni,'dnes '+cis(s.dnesek.stazeni)),dlazd('Stran v PDF',q.stran,'i s výsledky')),
    tabulka('Předměty',vsechny,r=>pr(r.k),['otevreni','stazeni']),
    graf('Návštěvníci'+poj,X,'lide','var(--lide)',n=>tvar(n,'návštěvník','návštěvníci','návštěvníků')),
    graf('Stažená PDF'+poj,X,'stazeni','var(--staz)',n=>tvar(n,'stažení','stažení','stažení')),
    el('details',{class:'karta'},el('summary',{},'Ukázat čísla z grafů v tabulce'),el('table',{},el('thead',{},el('tr',{},...['','Návštěvníci','Stažení'].map(t=>el('th',{scope:'col'},t)))),el('tbody',{},...X.filter(x=>x.mereno).reverse().map(x=>el('tr',{},el('td',{},velke(x.dlouze)),el('td',{},cis(x.lide)),el('td',{},cis(x.stazeni))))))),
    el('div',{class:'mriz'},
      el('div',{},tabulka('Nejstahovanější úkoly',s.ukoly,r=>[(popisky.ukoly[r.predmet]||{})[r.tema]||r.tema||'Neznámý',el('span',{class:'tise'},' '+pr(r.predmet))],['stazeni'])),
      el('div',{},tabulka('Třída',s.tridy,r=>r.k?r.k+'. třída':'Neznámá',['stazeni']),
        tabulka('Zařízení',s.zarizeni,r=>ZAR[r.k]||'Neznámé',['lide','stazeni']),
        tabulka('Země',s.zeme,r=>r.k?nazev('region',r.k):'Neznámá',['lide','stazeni']))));
}
$('prihlas').addEventListener('submit',async e=>{
  e.preventDefault();$('vejit').disabled=true;$('chyba').textContent='';
  try{
    const r=await fetch('/api/prihlaseni',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({heslo:$('heslo').value})});
    if(r.ok){$('heslo').value='';await nacti()}
    else $('chyba').textContent=r.status===401?'Heslo nesouhlasí.':r.status===429?'Moc pokusů za sebou. Zkuste to za minutu.':'Přihlášení se nepovedlo. Zkuste to znovu.';
  }catch{$('chyba').textContent='Nejde se připojit. Zkontrolujte internet.'}
  $('vejit').disabled=false;
});
$('odhlasit').addEventListener('click',async()=>{await fetch('/api/odhlaseni',{method:'POST'});$('obsah').replaceChildren();posledni=null;ukaz('prihlas')});
$('obnovit').addEventListener('click',nacti);
for(const e of document.querySelectorAll('[name=dni]'))e.addEventListener('change',nacti);
let cekej;addEventListener('resize',()=>{clearTimeout(cekej);cekej=setTimeout(()=>posledni&&vykresli(posledni),150)});
fetch('/popisky.json').then(r=>r.json()).then(p=>popisky=p).catch(()=>{}).then(nacti);
