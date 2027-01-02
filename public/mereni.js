// počítá otevření stránky, předmětů a stažená PDF; bez cookies
(()=>{
  const videno=new Set();
  const posli=d=>fetch('/api/m',{method:'POST',keepalive:true,headers:{'Content-Type':'application/json'},body:JSON.stringify({jazyk:navigator.language,dotyk:navigator.maxTouchPoints>1,...d})}).catch(()=>{});
  const predmet=()=>{const p=document.documentElement.dataset.v;if(p!=='uvod'&&!videno.has(p)){videno.add(p);posli({typ:'predmet',predmet:p})}};
  posli({typ:'navsteva'});predmet();
  addEventListener('hashchange',()=>setTimeout(predmet));
  document.addEventListener('cl-stazeno',e=>posli({typ:'stazeni',...e.detail}));
})();
