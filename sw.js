/* AI 관상 판독기 — 오프라인 대응
   전시장 와이파이가 끊겨도 돌아가게, 한 번 받은 파일을 기계에 저장해둡니다.
   - index.html 은 "인터넷 먼저" (새 버전을 바로 받기 위해), 끊기면 저장본을 씁니다.
   - 나머지(AI 모델·글꼴·음성·그림)는 "저장본 먼저" (빠르고, 끊겨도 동작).
   이 파일은 브라우저 규칙상 index.html 안에 넣을 수 없어 따로 둡니다. */

/* 이 줄은 올릴 때 deploy.py 가 바꿔 씁니다. 값이 바뀌면 저장소가 새로 만들어지고
   예전에 저장해둔 낡은 파일은 통째로 지워집니다 — 사람이 캐시를 비울 일이 없습니다. */
const V = 'gwansang-261211-4efd27';
const CORE = [
  './', './index.html', './og.png',
  './voice/attract-line.mp3', './voice/attract-laugh.mp3',
  './voice/step-front.mp3', './voice/step-right.mp3', './voice/step-left.mp3',
  './voice/step-done.mp3', './voice/step-final.mp3', './voice/step-scan.mp3',
  './voice/res-plain.mp3', './voice/res-noble.mp3', './voice/res-king.mp3',
];
// 바깥에서 받아오는 것들 — 이 주소들은 저장해두고 다음부터 꺼내 씁니다
const KEEP = [
  'cdn.jsdelivr.net',        // 얼굴 인식 라이브러리, QR
  'storage.googleapis.com',  // 얼굴 인식 AI 모델 (가장 큼)
  'fonts.googleapis.com',    // 글꼴 목록
  'fonts.gstatic.com',       // 글꼴 파일
];

self.addEventListener('install', e => {
  e.waitUntil((async () => {
    const c = await caches.open(V);
    // 하나가 실패해도 나머지는 저장되도록 따로 받습니다.
    // cache:'reload' — 브라우저가 들고 있던 낡은 사본을 쓰지 않고 새로 받아옵니다
    await Promise.allSettled(CORE.map(async u => {
      try { const r = await fetch(u, { cache: 'reload' }); if (r.ok) await c.put(u, r); } catch (e) {}
    }));
    self.skipWaiting();
  })());
});

self.addEventListener('activate', e => {
  e.waitUntil((async () => {
    const names = await caches.keys();
    await Promise.all(names.filter(n => n !== V).map(n => caches.delete(n)));
    await self.clients.claim();
  })());
});

const savable = r => r && r.ok && (r.type === 'basic' || r.type === 'cors');

self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  const sameSite = url.origin === self.location.origin;
  const outside = KEEP.some(h => url.hostname.endsWith(h));
  if (!sameSite && !outside) return;                 // 그 외 주소는 건드리지 않습니다

  /* 주소창으로 들어오는 '페이지 요청'은 모두 인터넷 먼저입니다.
     전에는 주소가 '/' 나 'index.html' 로 끝날 때만 그렇게 봤습니다.
     그래서 nahk227.github.io/gwansang-machine (끝에 / 없음) 으로 들어오면
     저장본이 계속 나오고 새 버전이 영영 반영되지 않았습니다. */
  const isPage = req.mode === 'navigate' ||
                 (sameSite && (url.pathname.endsWith('/') || url.pathname.endsWith('index.html')));

  if (isPage) {
    // 화면 코드: 인터넷 먼저 → 끊기면 저장본
    e.respondWith((async () => {
      try {
        const net = await fetch(req, { cache: 'no-store' });
        if (savable(net)) (await caches.open(V)).put(req, net.clone());
        return net;
      } catch (err) {
        const hit = await caches.match(req) || await caches.match('./index.html');
        if (hit) return hit;
        throw err;
      }
    })());
    return;
  }

  // 나머지: 저장본 먼저 → 없으면 받아서 저장
  e.respondWith((async () => {
    const hit = await caches.match(req);
    if (hit) return hit;
    try {
      const net = await fetch(req);
      if (savable(net)) (await caches.open(V)).put(req, net.clone());
      return net;
    } catch (err) {
      const any = await caches.match(req, { ignoreSearch: true });
      if (any) return any;
      throw err;
    }
  })());
});

// 화면 쪽에서 "지금 저장해둬" 라고 알려줄 때
self.addEventListener('message', e => {
  if (e.data && e.data.warm) {
    caches.open(V).then(c => Promise.allSettled(e.data.warm.map(u => c.add(u))));
  }
  // 화면 쪽에서 "지금 깔린 버전이 뭐야?" 라고 물을 때
  if (e.data && e.data.ask === 'version' && e.ports && e.ports[0]) e.ports[0].postMessage(V);
});
