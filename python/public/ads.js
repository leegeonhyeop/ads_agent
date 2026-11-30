/* 혼밥 밥친구 광고 카드: 지도 화면 가게 목록 사이에 게시된 광고를 끼운다.
   index.html 에서 쓰는 법 (자세한 건 INTEGRATION.md):
     <script src="ads.js"></script>
     $('#mapList').innerHTML = ... + HonbapAds.mix(n.all.map(row), n.c).join('')   // n.c = 기준점 {lat,lng}
*/
(function () {
  const EVERY = 5;               // 가게 몇 줄마다 광고 하나
  let ads = [];

  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const meters = (a, b) => {
    const k = Math.PI / 180, x = (b.lng - a.lng) * k * Math.cos((a.lat + b.lat) * k / 2), y = (b.lat - a.lat) * k;
    return Math.hypot(x, y) * 6371000;
  };
  const photoUrl = (name, w) => `/api/ads?photo=${encodeURIComponent(name)}&w=${w || 200}`;

  function adRow(ad) {
    const pic = ad.photo_name
      ? `<img src="${photoUrl(ad.photo_name, 160)}" alt="" style="width:100%;height:100%;object-fit:cover;border-radius:inherit" onerror="this.replaceWith(document.createTextNode('${esc(ad.icon || '🍴')}'))">`
      : esc(ad.icon || '🍴');
    const credit = ad.photo_name && ad.photo_attribution != null
      ? `<small style="display:block;font-size:9px;color:#999;margin-top:2px">사진: ${ad.photo_source === 'site' ? '가게 홈페이지' : `${esc(ad.photo_attribution || '구글 사용자')} / Google`}</small>` : '';
    return `<div class="listrow ad-row" role="link" tabindex="0" data-ad="${esc(ad.id)}" onclick="HonbapAds.open('${esc(ad.id)}')" style="background:#fff8ec;border:1px solid #f1dcb6">` +
      `<span class="ico" style="overflow:hidden">${pic}</span>` +
      `<div><h5>${esc(ad.name)} <span style="font-size:10px;font-weight:700;padding:1px 5px;border-radius:5px;background:#222;color:#fff;vertical-align:middle">광고</span></h5>` +
      `<small>${esc(ad.headline)}</small>${credit}</div>` +
      `<div class="r"><small style="color:#999">${esc(ad.category || '')}</small></div></div>`;
  }

  // 가게 줄(html 문자열 배열) 사이에 광고 줄을 넣는다. center가 있으면 가까운 광고부터
  function mix(rows, center) {
    if (!ads.length || !rows.length) return rows;
    const far = a => (a.lat == null || a.lng == null ? Infinity : meters(center, a));   // 좌표 없는 광고는 맨 뒤
    const order = center && center.lat != null
      ? ads.slice().sort((a, b) => far(a) - far(b)) : ads.slice();
    const out = [];
    let next = 0;
    rows.forEach((r, i) => {
      out.push(r);
      if ((i + 1) % EVERY === 0 && i < rows.length - 1 && next < order.length) out.push(adRow(order[next++]));
    });
    return out;
  }

  function open(id) {
    const ad = ads.find(a => a.id === id);
    if (!ad) return;
    if (ad.app_id && typeof window.detail === 'function') {   // 앱 안의 가게 상세
      try { window.detail(ad.app_id); return; } catch (e) { /* 아래로 */ }
    }
    const link = ad.lat != null && ad.lng != null
      ? `https://map.kakao.com/link/map/${encodeURIComponent(ad.name)},${ad.lat},${ad.lng}`
      : `https://map.kakao.com/?q=${encodeURIComponent(ad.name)}`;   // 좌표를 모르는 가게는 이름으로 검색
    window.open(link, '_blank', 'noopener');
  }

  function load() {
    return fetch('/api/ads').then(r => (r.ok ? r.json() : { ads: [] })).then(j => {
      ads = Array.isArray(j.ads) ? j.ads : [];
      // 목록이 이미 그려져 있으면 광고를 넣어 다시 그린다
      if (ads.length && document.querySelector('#mapList .knear') && typeof window.drawStores === 'function') {
        try { window.drawStores(); } catch (e) { /* 지도 준비 전이면 다음에 그릴 때 들어감 */ }
      }
    }).catch(() => { ads = []; });
  }

  window.HonbapAds = { mix, adRow, open, load, list: () => ads.slice() };
  load();
})();
