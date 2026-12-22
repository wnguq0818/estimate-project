// 카카오 지도로 광역·상세 위치도 PNG를 만든다.
//   KAKAO_JS_KEY=... node tools/kakao_map.js "<주소>" <출력폴더> [상세레벨=3] [광역레벨=7]
// - Kakao Developers 앱의 JavaScript SDK 도메인에 http://localhost 가 등록돼 있어야 한다.
// - 결과: <출력폴더>/상세위치도.png, 광역위치도.png (1000x1080, 감정서 위치도 칸 비율)
//   주소 대신 "위도,경도"를 주면 그 좌표를 쓴다(아파트 동 위치 등).
//   본건(주소 좌표)은 항상 이미지 정중앙(500, 540)에 온다.
const http = require('http');
const path = require('path');
const fs = require('fs');
const { chromium } = require('playwright');

const [addr, outDir, detailLv = '3', wideLv = '7'] = process.argv.slice(2);
const KEY = process.env.KAKAO_JS_KEY;
if (!addr || !outDir || !KEY) { console.error('사용법: KAKAO_JS_KEY=... node kakao_map.js "<주소>" <출력폴더> [상세] [광역]'); process.exit(1); }

const PAGE = `<!doctype html><html><head><meta charset="utf-8"><style>html,body{margin:0}#m{width:1000px;height:1080px}</style></head>
<body><div id="m"></div><script>
const q=new URLSearchParams(location.search);const s=document.createElement('script');
s.src='https://dapi.kakao.com/v2/maps/sdk.js?autoload=false&libraries=services&appkey='+q.get('key');
s.onerror=()=>{window.__err='SDK 로드 실패'};
s.onload=()=>kakao.maps.load(()=>{((a,cb)=>{const m=a.match(/^([\\d.]+),([\\d.]+)$/);if(m)cb([{y:m[1],x:m[2],address_name:a}],kakao.maps.services.Status.OK);else new kakao.maps.services.Geocoder().addressSearch(a,cb);})(q.get('addr'),(r,st)=>{
 if(st!==kakao.maps.services.Status.OK){window.__err='주소 검색 실패: '+st;return;}
 const p=new kakao.maps.LatLng(r[0].y,r[0].x);
 const map=new kakao.maps.Map(document.getElementById('m'),{center:p,level:+q.get('level'),mapTypeId:q.get('sky')==='1'?kakao.maps.MapTypeId.HYBRID:kakao.maps.MapTypeId.ROADMAP});
 window.__coord=[+r[0].y,+r[0].x,r[0].address_name];
 if(q.get('cad')==='1') map.addOverlayMapTypeId(kakao.maps.MapTypeId.USE_DISTRICT);
 window.__px={}; const gc=new kakao.maps.services.Geocoder();
 (q.get('extra')||'').split('|').filter(Boolean).forEach(a=>{const mm=a.match(/^([\\d.]+),([\\d.]+)$/);(mm?((x,cb)=>cb([{y:mm[1],x:mm[2]}],kakao.maps.services.Status.OK)):((x,cb)=>gc.addressSearch(x,cb)))(a,(rr,ss)=>{if(ss===kakao.maps.services.Status.OK){const pt=map.getProjection().containerPointFromCoords(new kakao.maps.LatLng(rr[0].y,rr[0].x));window.__px[a]=[Math.round(pt.x),Math.round(pt.y)];}})});
 kakao.maps.event.addListener(map,'tilesloaded',()=>{window.__ready=true});});});
document.head.appendChild(s);</script></body></html>`;

const server = http.createServer((req, res) => { res.writeHead(200, { 'content-type': 'text/html; charset=utf-8' }); res.end(PAGE); });

(async () => {
  await new Promise(r => server.listen(80, '127.0.0.1', r));   // 등록 도메인 http://localhost (포트 80)
  const proxy = process.env.HTTPS_PROXY || process.env.https_proxy;
  const browser = await chromium.launch(proxy ? { proxy: { server: proxy, bypass: 'localhost,127.0.0.1' } } : {});
  const ctx = await browser.newContext({ viewport: { width: 1000, height: 1080 } });
  // SDK가 http:// 로 요청하는 카카오 리소스를 https로 받아 넘긴다(프록시가 평문 http를 막음).
  await ctx.route(/^http:\/\/(?!localhost|127\.0\.0\.1)/, async route => {
    const rq = route.request(); const h = rq.headers(); h.origin = h.origin || 'http://localhost';
    try {
      const r = await ctx.request.fetch(rq.url().replace(/^http:/, 'https:'), { method: rq.method(), headers: h, data: rq.postDataBuffer() || undefined });
      await route.fulfill({ status: r.status(), headers: r.headers(), body: await r.body() });
    } catch (e) { await route.abort(); }
  });
  fs.mkdirSync(outDir, { recursive: true });
  // CADASTRAL=1 : 상세위치도에 지적편집도를 겹친 '상세위치도_지적.png'를 따로 만든다(필지 외곽 확인용)
  // EXTRA="주소2|주소3" : 그 주소들이 이미지에서 어느 픽셀에 오는지 출력(기호 표시용)
  const jobs = [['상세위치도', detailLv, 0], ['광역위치도', wideLv, 0]];
  if (process.env.CADASTRAL) jobs.push(['상세위치도_지적', detailLv, 1]);
  // SKYVIEW=1 : 위성(하이브리드)+지적편집도 '상세위치도_위성.png' (건물이 필지 경계에 걸치는지 확인용)
  if (process.env.SKYVIEW) jobs.push(['상세위치도_위성', detailLv, 1, 1]);
  const extra = process.env.EXTRA || '';
  for (const [name, lv, cad, sky = 0] of jobs) {
    const p = await ctx.newPage();
    await p.goto(`http://localhost/?key=${KEY}&level=${lv}&cad=${cad}&sky=${sky}&extra=${encodeURIComponent(extra)}&addr=${encodeURIComponent(addr)}`);
    await p.waitForFunction(() => window.__ready || window.__err, null, { timeout: 30000 });
    const st = await p.evaluate(() => ({ err: window.__err, coord: window.__coord }));
    if (st.err) { console.error(st.err); process.exitCode = 1; break; }
    await p.waitForTimeout(1200);
    const file = path.join(outDir, name + '.png');
    await p.screenshot({ path: file });
    console.log(`${name}: ${file}  (레벨 ${lv}, 좌표 ${st.coord[0]}, ${st.coord[1]}, ${st.coord[2]})`);
    const px = await p.evaluate(() => window.__px);
    for (const [a, xy] of Object.entries(px || {})) console.log(`  ${a} → 픽셀 ${xy[0]}, ${xy[1]}`);
    await p.close();
  }
  await browser.close(); server.close();
})().catch(e => { console.error(e.message); server.close(); process.exit(1); });
