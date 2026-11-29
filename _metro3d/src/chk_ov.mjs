const M = await import('../cdp_util.js');
const path = await import('node:path');
const CHROME = process.env.CHROME_BIN || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const target = 'file:///' + path.resolve('index.html').replace(/\\/g,'/');
const { chrome, page } = await M.open(target, { chrome: CHROME,
  viewport:{width:1440,height:900,dsf:1}, settleMs:4000,
  args:['--disable-http2','--allow-file-access-from-files']});
const r = await page.eval(`(()=>{
  // 3D 重叠对
  const els=[...labelLayer.children].filter(e=>!e.classList.contains('hide'));
  const rs=els.map(e=>{const r=e.getBoundingClientRect();return {n:e.textContent,r:[r.left,r.top,r.right,r.bottom]};});
  const ov3=[];
  for(let i=0;i<rs.length;i++)for(let j=i+1;j<rs.length;j++){
    const a=rs[i].r,b=rs[j].r;
    if(!(a[2]<b[0]||a[0]>b[2]||a[3]<b[1]||a[1]>b[3])){
      const w=Math.min(a[2],b[2])-Math.max(a[0],b[0]);
      const h=Math.min(a[3],b[3])-Math.max(a[1],b[1]);
      ov3.push(rs[i].n+'/'+rs[j].n+' '+w.toFixed(1)+'x'+h.toFixed(1));
    }
  }
  // 2D 重叠对（复算）
  const L=cur(), box=cv2d.parentElement, W=box.clientWidth, H=box.clientHeight;
  const isMobile=W<560, pl=isMobile?34:44, pr=isMobile?12:22, pt=isMobile?18:24, pb=isMobile?30:34;
  const iw=W-pl-pr, ih=H-pt-pb;
  let eLo=1e9,eHi=-1e9;
  for(const p of L.path){const rr=p[4]-p[3]; eLo=Math.min(eLo,p[4],rr); eHi=Math.max(eHi,p[4],rr);}
  eLo=Math.min(eLo,-6); eHi=Math.max(eHi,6);
  const padE=Math.max(2,(eHi-eLo)*0.14); eLo-=padE; eHi+=padE;
  const kx=iw/L.length, ky=Math.min(kx*S.exag, ih/(eHi-eLo));
  const X=m=>pl+m*kx, Y=e=>pt+ih-(e-eLo)*ky;
  const ctx=cv2d.getContext('2d');
  ctx.font=(isMobile?8.5:9.5)+'px system-ui,"PingFang SC",sans-serif';
  const placed=[], ov2=[];
  const step=Math.max(1,Math.ceil(L.stations.length/(isMobile?9:16)));
  for(let i=0;i<L.stations.length;i+=step){
    const s=L.stations[i], sx=X(s.mile), sy=Y(s.groundElev-s.burial);
    const tw=ctx.measureText(s.name).width, up=(i/step)%2===0;
    let ty=up?sy-8:sy+14;
    if(up&&ty<pt+9) ty=sy+14;
    if(!up&&ty>pt+ih+11) ty=sy-8;
    const rc=[sx-tw/2-2,ty-9,sx+tw/2+2,ty+3];
    const hit=placed.find(q=>!(rc[2]<q.r[0]||rc[0]>q.r[2]||rc[3]<q.r[1]||rc[1]>q.r[3]));
    if(hit){ ov2.push(s.name+' x '+hit.n); continue; }
    placed.push({n:s.name,r:rc});
  }
  return {ov3, ov2, vis3:els.length};
})()`);
console.log(JSON.stringify(r,null,1));
await page.close(); await chrome.close();
