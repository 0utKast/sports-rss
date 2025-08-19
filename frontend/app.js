const grid = document.getElementById('grid');
const statusEl = document.getElementById('status');
const reloadBtn = document.getElementById('reloadBtn');
const clearReadBtn = document.getElementById('clearReadBtn');
const discoverBtn = document.getElementById('discoverBtn');
const showReadToggle = document.getElementById('toggleShowRead');
const refreshSelect = document.getElementById('refreshInterval');
const tpl = document.getElementById('cardTemplate');

let timer = null;
const READ_KEY = 'readArticlesV1';
const SHOW_READ_KEY = 'showReadV1';
let readSet = loadRead();
let showRead = loadShowRead();

function loadRead(){
  try{
    const raw = localStorage.getItem(READ_KEY);
    if(!raw) return new Set();
    const arr = JSON.parse(raw);
    return new Set(Array.isArray(arr)?arr:[]);
  }catch{ return new Set(); }
}

function saveRead(){
  try{ localStorage.setItem(READ_KEY, JSON.stringify([...readSet])); }catch{}
}

function getId(a){
  if(a.link) return a.link;
  const base = `${a.source||''}|${a.title||''}|${a.published||''}`;
  let h=0; for(let i=0;i<base.length;i++){ h=((h<<5)-h)+base.charCodeAt(i); h|=0; }
  return 'id_'+h;
}

function timeAgo(iso) {
  if (!iso) return '';
  const then = new Date(iso);
  const now = new Date();
  const diff = Math.floor((now - then) / 1000);
  const rtf = new Intl.RelativeTimeFormat(navigator.language || 'es', { numeric: 'auto' });
  const units = [
    ['year', 31536000],
    ['month', 2592000],
    ['week', 604800],
    ['day', 86400],
    ['hour', 3600],
    ['minute', 60],
    ['second', 1]
  ];
  for (const [unit, sec] of units) {
    if (diff >= sec || unit === 'second') {
      const value = Math.round(diff / sec) * -1;
      return rtf.format(value, unit);
    }
  }
}

function setStatus(text) {
  statusEl.textContent = text;
}

let observer = null;

function ensureObserver(){
  if(observer) return observer;
  observer = new IntersectionObserver((entries)=>{
    for(const e of entries){
      if(e.isIntersecting){
        const el = e.target;
        const id = el.dataset.id;
        if(id && !readSet.has(id)){
          readSet.add(id);
          saveRead();
          el.classList.add('read');
        }
        observer.unobserve(el);
      }
    }
  }, { root: null, threshold: 0.6 });
  return observer;
}

function renderArticles(articles) {
  grid.innerHTML = '';
  const frag = document.createDocumentFragment();
  for (const a of articles) {
    const node = tpl.content.cloneNode(true);
    const cardEl = node.querySelector('.card');
    const linkEl = node.querySelector('.image');
    const imgEl = node.querySelector('img');
    const sourceEl = node.querySelector('.source');
    const timeEl = node.querySelector('.time');
    const titleEl = node.querySelector('.title');
    const sumEl = node.querySelector('.summary');
    const readEl = node.querySelector('.readmore');

    cardEl.dataset.id = a._id || getId(a);
    if (readSet.has(cardEl.dataset.id)) {
      cardEl.classList.add('read');
    }
    linkEl.href = a.link || '#';
    readEl.href = a.link || '#';
    sourceEl.textContent = a.source || '';
    timeEl.textContent = timeAgo(a.published) || '';
    if (a.published) timeEl.dateTime = a.published;
    titleEl.textContent = a.title || '';
    sumEl.textContent = a.summary || '';

    if (a.image) {
      imgEl.src = a.image;
      imgEl.onload = () => {
        imgEl.style.display = 'block';
        const ph = imgEl.previousElementSibling;
        if (ph) ph.style.display = 'none';
      };
      imgEl.onerror = () => {
        imgEl.style.display = 'none';
      };
    }

    frag.appendChild(node);
  }
  grid.appendChild(frag);

  const obs = ensureObserver();
  grid.querySelectorAll('.card').forEach((el)=>obs.observe(el));
}

async function loadArticles() {
  setStatus('Cargando…');
  // Determinar ancla y visibles para preservar posición
  const headerH = (document.querySelector('.topbar')?.getBoundingClientRect().height) || 0;
  const cards = Array.from(grid.querySelectorAll('.card'));
  const anchorEl = cards.find(c => c.getBoundingClientRect().top >= headerH) || cards[0];
  const anchorId = anchorEl?.dataset?.id;
  const anchorTop = anchorEl ? anchorEl.getBoundingClientRect().top : null;
  const visibleIds = new Set(
    cards
      .filter(c => {
        const r = c.getBoundingClientRect();
        return r.bottom > headerH && r.top < window.innerHeight; // Intersecta viewport
      })
      .map(c => c.dataset.id)
  );

  try {
    const res = await fetch('/api/articles');
    if (!res.ok) throw new Error('Error al cargar');
    const data = await res.json();
    const withIds = (data.articles || []).map(a => ({...a, _id: getId(a)}));
    let list = withIds;
    if (!showRead) {
      list = withIds.filter(a => !readSet.has(a._id) || visibleIds.has(a._id));
    }

    renderArticles(list);

    // Ajustar scroll para mantener la posición relativa del ancla
    if (anchorId && anchorTop !== null) {
      const newAnchor = grid.querySelector(`.card[data-id="${CSS.escape(anchorId)}"]`);
      if (newAnchor) {
        const newTop = newAnchor.getBoundingClientRect().top;
        const delta = newTop - anchorTop;
        if (delta !== 0) window.scrollBy(0, delta);
      }
    }

    const now = new Date();
    setStatus(`Actualizado: ${now.toLocaleTimeString()}`);
  } catch (e) {
    console.error(e);
    setStatus('Error al actualizar');
  }
}

function setupAutoRefresh() {
  const seconds = Number(refreshSelect.value || '0');
  if (timer) {
    clearInterval(timer);
    timer = null;
  }
  if (seconds > 0) {
    timer = setInterval(loadArticles, seconds * 1000);
  }
}

reloadBtn.addEventListener('click', loadArticles);
if (clearReadBtn) {
  clearReadBtn.addEventListener('click', () => {
    readSet = new Set();
    try { localStorage.removeItem(READ_KEY); } catch {}
    loadArticles();
  });
}
refreshSelect.addEventListener('change', setupAutoRefresh);

function loadShowRead(){
  try{ return localStorage.getItem(SHOW_READ_KEY) === '1'; }catch{ return false; }
}

function saveShowRead(val){
  try{ localStorage.setItem(SHOW_READ_KEY, val ? '1' : '0'); }catch{}
}

if (showReadToggle) {
  showReadToggle.checked = !!showRead;
  showReadToggle.addEventListener('change', () => {
    showRead = !!showReadToggle.checked;
    saveShowRead(showRead);
    loadArticles();
  });
}

if (discoverBtn) {
  discoverBtn.addEventListener('click', async () => {
    const prev = discoverBtn.textContent;
    discoverBtn.disabled = true;
    discoverBtn.textContent = 'Buscando…';
    setStatus('Buscando nuevas fuentes…');
    try {
      const res = await fetch('/api/discover', { method: 'POST' });
      const data = await res.json();
      setStatus(`Descubrimiento: añadidas ${data.added || 0}, total ${data.total || ''}`);
      // Tras descubrir, recargar artículos para incluir nuevas fuentes
      await loadArticles();
    } catch (e) {
      console.error(e);
      setStatus('Error al descubrir fuentes');
    } finally {
      discoverBtn.disabled = false;
      discoverBtn.textContent = prev;
    }
  });
}

// Initial load
loadArticles();
setupAutoRefresh();
