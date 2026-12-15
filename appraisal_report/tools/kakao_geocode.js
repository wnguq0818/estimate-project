// 주소 → 지번·법정동코드·좌표 (건축물대장 API 조회용)
//   KAKAO_JS_KEY=... node tools/kakao_geocode.js "<주소1>" ["<주소2>" ...]
// 출력(한 줄에 하나): {"q":..., "jibun":..., "road":..., "b_code":"4128112500", "bun":"0123", "ji":"0004", "san":false, "lat":..., "lng":...}
const http = require('http');
const { chromium } = require('playwright');

const addrs = process.argv.slice(2);
const KEY = process.env.KAKAO_JS_KEY;
if (!addrs.length || !KEY) { console.error('사용법: KAKAO_JS_KEY=... node kakao_geocode.js "<주소>" ...'); process.exit(1); }

const PAGE = `<!doctype html><html><head><meta charset="utf-8"></head><body><script>
const q=new URLSearchParams(location.search);const s=document.createElement('script');
s.src='https://dapi.kakao.com/v2/maps/sdk.js?autoload=false&libraries=services&appkey='+q.get('key');
s.onerror=()=>{window.__err='SDK 로드 실패'};
s.onload=()=>kakao.maps.load(()=>{const gc=new kakao.maps.services.Geocoder();const list=JSON.parse(q.get('a'));window.__res=[];let n=0;
 list.forEach((a,i)=>gc.addressSearch(a,(r,st)=>{window.__res[i]=st===kakao.maps.services.Status.OK?r[0]:{error:st};if(++n===list.length)window.__ready=true;}));});
document.head.appendChild(s);</script></body></html>`;

const server = http.createServer((req, res) => { res.writeHead(200, { 'content-type': 'text/html; charset=utf-8' }); res.end(PAGE); });

(async () => {
  await new Promise(r => server.listen(80, '127.0.0.1', r));
  const proxy = process.env.HTTPS_PROXY || process.env.https_proxy;
  const browser = await chromium.launch(proxy ? { proxy: { server: proxy, bypass: 'localhost,127.0.0.1' } } : {});
  const ctx = await browser.newContext();
  await ctx.route(/^http:\/\/(?!localhost|127\.0\.0\.1)/, async route => {
    const rq = route.request(); const h = rq.headers(); h.origin = h.origin || 'http://localhost';
    try {
      const r = await ctx.request.fetch(rq.url().replace(/^http:/, 'https:'), { method: rq.method(), headers: h, data: rq.postDataBuffer() || undefined });
      await route.fulfill({ status: r.status(), headers: r.headers(), body: await r.body() });
    } catch (e) { await route.abort(); }
  });
  const page = await ctx.newPage();
  await page.goto(`http://localhost/?key=${encodeURIComponent(KEY)}&a=${encodeURIComponent(JSON.stringify(addrs))}`);
  await page.waitForFunction(() => window.__ready || window.__err, null, { timeout: 30000 });
  const err = await page.evaluate(() => window.__err);
  if (err) { console.error(err); process.exit(2); }
  const res = await page.evaluate(() => window.__res);
  res.forEach((r, i) => {
    if (r.error) { console.log(JSON.stringify({ q: addrs[i], error: r.error })); return; }
    const a = r.address || {};
    console.log(JSON.stringify({
      q: addrs[i], jibun: a.address_name, road: (r.road_address || {}).address_name, building: (r.road_address || {}).building_name,
      b_code: a.b_code, bun: String(a.main_address_no || '0').padStart(4, '0'), ji: String(a.sub_address_no || '0').padStart(4, '0'),
      san: a.mountain_yn === 'Y', lat: +r.y, lng: +r.x,
    }));
  });
  await browser.close(); server.close();
})();
