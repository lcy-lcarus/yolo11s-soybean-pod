/* 大豆荚标注工具 —— 前端逻辑（无依赖，原生 canvas 交互） */
(() => {
  'use strict';

  const $ = (id) => document.getElementById(id);
  const cv = $('cv');
  const ctx = cv.getContext('2d');
  const stage = $('stage');

  const S = {
    cfg: null,
    images: [],
    idx: -1,
    boxes: [],
    sel: -1,
    src: 'file',
    dirty: false,
    img: null,
    iw: 0,
    ih: 0,
    view: { s: 1, x: 0, y: 0 },
    drag: null,
    tmp: null,
    undo: [],
    redo: [],
    conf: 0.25,
    showConf: true,
    space: false,
    busy: false,
    jobWasRunning: false,
  };

  const HANDLES = ['nw', 'n', 'ne', 'e', 'se', 's', 'sw', 'w'];

  // ---------------------------------------------------------------- utils
  function basename(p) { return String(p || '').split(/[\\/]/).pop(); }
  function clamp(v, a, b) { return Math.max(a, Math.min(b, v)); }
  function fmt(n, d = 0) { return Number(n).toFixed(d); }

  function hint(text, ms = 0, isError = false) {
    const el = $('hint');
    el.textContent = text;
    el.style.borderColor = isError ? 'var(--red)' : 'var(--line)';
    el.style.color = isError ? '#fca5a5' : '#cbd5e1';
    el.classList.remove('hidden');
    clearTimeout(hint._t);
    if (ms) hint._t = setTimeout(() => el.classList.add('hidden'), ms);
  }
  function clearHint() { $('hint').classList.add('hidden'); }

  async function api(path, opt) {
    const r = await fetch(path, opt || {});
    const t = await r.text();
    try { return JSON.parse(t); } catch (e) { throw new Error(t.slice(0, 300) || ('HTTP ' + r.status)); }
  }
  function post(path, body) {
    return api(path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body || {}),
    });
  }

  // ---------------------------------------------------------------- list
  function renderList() {
    const q = $('search').value.trim().toLowerCase();
    const only = $('onlyUnlabeled').checked;
    const rows = [];
    for (const it of S.images) {
      if (q && !it.rel.toLowerCase().includes(q)) continue;
      if (only && it.n !== null) continue;
      const tag = it.n === null ? '未标注' : (it.n === 0 ? '0' : String(it.n));
      rows.push(`<div class="item${it.i === S.idx ? ' active' : ''}${it.n !== null ? ' done' : ''}" data-i="${it.i}" title="${it.rel}">
        <span class="nm">${it.name}</span><span class="tag">${tag}</span></div>`);
    }
    $('list').innerHTML = rows.join('') || '<div class="item muted">没有匹配的图片</div>';
    updateProgress();
  }

  function updateRow(i) {
    const it = S.images.find((x) => x.i === i);
    if (!it) return;
    const row = $('list').querySelector(`[data-i="${i}"]`);
    if (!row) return;
    const tag = it.n === null ? '未标注' : (it.n === 0 ? '0' : String(it.n));
    row.querySelector('.tag').textContent = tag;
    row.classList.toggle('done', it.n !== null);
  }

  function updateProgress() {
    const labeled = S.images.filter((x) => x.n !== null).length;
    const pods = S.images.reduce((a, x) => a + (x.n || 0), 0);
    $('progress').textContent = `已标注 ${labeled} / ${S.images.length} · 共 ${pods} 个荚`;
  }

  async function refreshList(keepIndex = true) {
    const j = await api('/api/list');
    if (!j.ok) { hint('读取列表失败：' + j.error, 5000, true); return; }
    S.images = j.images;
    if (!keepIndex) S.idx = -1;
    renderList();
  }

  // ---------------------------------------------------------------- view
  function fitView() {
    if (!S.iw) return;
    const w = cv.clientWidth, h = cv.clientHeight;
    const s = Math.min(w / S.iw, h / S.ih) * 0.97;
    S.view.s = s;
    S.view.x = (w - S.iw * s) / 2;
    S.view.y = (h - S.ih * s) / 2;
    draw();
  }

  function toImg(mx, my) {
    return { x: (mx - S.view.x) / S.view.s, y: (my - S.view.y) / S.view.s };
  }
  function toScreen(x, y) {
    return { x: x * S.view.s + S.view.x, y: y * S.view.s + S.view.y };
  }

  function handlePoints(b) {
    const ax = [b.x1, (b.x1 + b.x2) / 2, b.x2];
    const ay = [b.y1, (b.y1 + b.y2) / 2, b.y2];
    const p1 = toScreen(ax[0], ay[0]), p2 = toScreen(ax[1], ay[0]), p3 = toScreen(ax[2], ay[0]);
    const p4 = toScreen(ax[2], ay[1]), p5 = toScreen(ax[2], ay[2]), p6 = toScreen(ax[1], ay[2]);
    const p7 = toScreen(ax[0], ay[2]), p8 = toScreen(ax[0], ay[1]);
    return [p1, p2, p3, p4, p5, p6, p7, p8];
  }

  // ---------------------------------------------------------------- draw
  function resizeCanvas() {
    const dpr = window.devicePixelRatio || 1;
    const w = stage.clientWidth, h = stage.clientHeight;
    cv.width = Math.max(1, Math.round(w * dpr));
    cv.height = Math.max(1, Math.round(h * dpr));
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  function draw() {
    const dpr = window.devicePixelRatio || 1;
    const w = cv.width / dpr, h = cv.height / dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    ctx.fillStyle = '#0d0f12';
    ctx.fillRect(0, 0, w, h);
    if (!S.img) return;

    const { s, x, y } = S.view;
    ctx.imageSmoothingQuality = 'high';
    ctx.drawImage(S.img, x, y, S.iw * s, S.ih * s);

    S.boxes.forEach((b, i) => drawBox(b, i === S.sel));

    if (S.tmp) {
      const p = toScreen(S.tmp.x1, S.tmp.y1);
      const q = toScreen(S.tmp.x2, S.tmp.y2);
      ctx.save();
      ctx.setLineDash([5, 4]);
      ctx.lineWidth = 1.5;
      ctx.strokeStyle = '#38bdf8';
      ctx.strokeRect(p.x, p.y, q.x - p.x, q.y - p.y);
      ctx.restore();
    }
  }

  function drawBox(b, selected) {
    const p = toScreen(b.x1, b.y1);
    const q = toScreen(b.x2, b.y2);
    const w = q.x - p.x, h = q.y - p.y;
    if (w < 0.5 && h < 0.5) return;

    const fromModel = b.src === 'model';
    ctx.save();
    ctx.lineWidth = selected ? 2.5 : 1.6;
    if (selected) {
      ctx.strokeStyle = '#3b82f6';
    } else if (fromModel) {
      ctx.strokeStyle = '#f59e0b';
      ctx.setLineDash([6, 4]);
    } else {
      ctx.strokeStyle = '#22c55e';
    }
    ctx.strokeRect(p.x, p.y, w, h);

    if (S.showConf && b.conf != null && S.view.s > 0.12) {
      const txt = fmt(b.conf, 2);
      ctx.font = '11px Consolas, monospace';
      const tw = ctx.measureText(txt).width + 6;
      ctx.setLineDash([]);
      ctx.fillStyle = selected ? 'rgba(59,130,246,.85)' : 'rgba(0,0,0,.65)';
      ctx.fillRect(p.x, p.y - 15, tw, 14);
      ctx.fillStyle = selected ? '#fff' : (fromModel ? '#fbbf24' : '#86efac');
      ctx.fillText(txt, p.x + 3, p.y - 4);
    }

    if (selected) {
      ctx.setLineDash([]);
      ctx.fillStyle = '#3b82f6';
      for (const pt of handlePoints(b)) {
        ctx.fillRect(pt.x - 3.5, pt.y - 3.5, 7, 7);
      }
    }
    ctx.restore();
  }

  // ---------------------------------------------------------------- model
  function setBoxes(boxes, src) {
    S.boxes = (boxes || []).map((b) => ({
      x1: b.x1, y1: b.y1, x2: b.x2, y2: b.y2,
      cls: b.cls != null ? b.cls : 0,
      conf: b.conf != null ? b.conf : null,
      src: b.src || src || 'human',
    }));
    S.src = src || 'file';
    S.sel = -1;
    S.dirty = true;
    updateSidebar();
    draw();
  }

  function snapshot() {
    S.undo.push({ boxes: JSON.stringify(S.boxes), sel: S.sel });
    if (S.undo.length > 80) S.undo.shift();
    S.redo.length = 0;
  }
  function undo() {
    if (!S.undo.length) return;
    S.redo.push({ boxes: JSON.stringify(S.boxes), sel: S.sel });
    const st = S.undo.pop();
    S.boxes = JSON.parse(st.boxes);
    S.sel = Math.min(st.sel, S.boxes.length - 1);
    S.dirty = true;
    updateSidebar(); draw();
  }
  function redo() {
    if (!S.redo.length) return;
    S.undo.push({ boxes: JSON.stringify(S.boxes), sel: S.sel });
    const st = S.redo.pop();
    S.boxes = JSON.parse(st.boxes);
    S.sel = Math.min(st.sel, S.boxes.length - 1);
    S.dirty = true;
    updateSidebar(); draw();
  }

  // ---------------------------------------------------------------- sidebar
  function updateSidebar() {
    $('podCount').textContent = S.boxes.length;
    $('boxSource').textContent = S.src === 'model' ? '模型预框' : (S.src === 'file' ? '已有标签' : '人工');
    $('imgName').textContent = S.idx >= 0 ? (S.images[S.idx] ? S.images[S.idx].name : '') : '—';

    const has = S.sel >= 0 && S.sel < S.boxes.length;
    $('selPanel').classList.toggle('hidden', has);
    $('selFields').classList.toggle('hidden', !has);
    if (has) {
      const b = S.boxes[S.sel];
      $('fx1').value = Math.round(b.x1);
      $('fy1').value = Math.round(b.y1);
      $('fx2').value = Math.round(b.x2);
      $('fy2').value = Math.round(b.y2);
    } else {
      $('selPanel').textContent = S.boxes.length
        ? '未选中（点击框选中；拖拽空白处新建）'
        : '没有框。点“重新预框”让模型先画，或直接拖拽空白处新建。';
    }
    updateStatusLeft();
  }

  function updateStatusLeft() {
    const it = S.idx >= 0 ? S.images[S.idx] : null;
    const dirty = S.dirty ? ' · <span style="color:#f59e0b">未保存</span>' : '';
    $('stLeft').innerHTML = it ? `${it.name} · ${S.iw}×${S.ih}${dirty}` : '—';
  }
  function updateStatusRight(mx, my) {
    const zoom = (S.view.s * 100).toFixed(0);
    let pos = '';
    if (mx != null) {
      const p = toImg(mx, my);
      pos = `${Math.round(p.x)}, ${Math.round(p.y)} · `;
    }
    $('stRight').textContent = `${pos}缩放 ${zoom}%`;
  }

  // ---------------------------------------------------------------- loading
  function loadImg(i) {
    return new Promise((resolve, reject) => {
      const im = new Image();
      im.onload = () => resolve(im);
      im.onerror = () => reject(new Error('图片加载失败'));
      im.src = `/img/${i}`;
    });
  }

  let loadToken = 0;
  async function loadIndex(i) {
    if (i < 0 || i >= S.images.length) return;
    await flushSave();
    const token = ++loadToken;
    S.idx = i;
    S.sel = -1;
    S.undo = []; S.redo = [];
    S.img = null;
    S.boxes = [];
    S.dirty = false;
    S.tmp = null;
    hint('加载中…');
    renderList();

    try {
      const [im, data] = await Promise.all([
        loadImg(i),
        api(`/api/boxes/${i}?use=auto&conf=${S.conf}`),
      ]);
      if (token !== loadToken) return;
      S.img = im;
      S.iw = im.naturalWidth || data.width || 1;
      S.ih = im.naturalHeight || data.height || 1;
      if (data.ok) {
        setBoxes(data.boxes, data.source);
        S.dirty = data.source === 'model';
        if (data.source === 'model') hint('模型预框已就绪，检查后按 Ctrl+S 保存', 3500);
        else clearHint();
      } else {
        setBoxes([], 'file');
        S.dirty = false;
        hint('预框失败：' + (data.error || '未知错误'), 6000, true);
      }
      resizeCanvas();
      fitView();
      updateSidebar();
      updateStatusRight();
    } catch (err) {
      if (token !== loadToken) return;
      hint('加载失败：' + err.message, 6000, true);
    }
  }

  // ---------------------------------------------------------------- saving
  let saveChain = Promise.resolve();
  function doSave() {
    if (!S.dirty || S.idx < 0) return saveChain;
    const i = S.idx;
    const body = { i, boxes: S.boxes };
    saveChain = saveChain.then(async () => {
      try {
        const j = await post('/api/save', body);
        if (!j.ok) throw new Error(j.error || '保存失败');
        const it = S.images.find((x) => x.i === i);
        if (it) it.n = j.n;
        if (i === S.idx) S.dirty = false;
        updateRow(i);
        updateProgress();
        updateStatusLeft();
      } catch (err) {
        hint('保存失败：' + err.message, 5000, true);
      }
    });
    return saveChain;
  }
  function flushSave() { doSave(); return saveChain; }

  // ---------------------------------------------------------------- editing
  function selectAt(mx, my) {
    const RAD = 8;
    if (S.sel >= 0 && S.sel < S.boxes.length) {
      const pts = handlePoints(S.boxes[S.sel]);
      for (let k = 0; k < pts.length; k++) {
        if (Math.abs(pts[k].x - mx) <= RAD && Math.abs(pts[k].y - my) <= RAD) {
          return { type: 'handle', h: k };
        }
      }
    }
    for (let i = S.boxes.length - 1; i >= 0; i--) {
      const b = S.boxes[i];
      const p = toScreen(b.x1, b.y1), q = toScreen(b.x2, b.y2);
      if (mx >= p.x - 2 && mx <= q.x + 2 && my >= p.y - 2 && my <= q.y + 2) {
        return { type: 'box', i };
      }
    }
    return null;
  }

  function applyResize(orig, h, pt) {
    const b = { x1: orig.x1, y1: orig.y1, x2: orig.x2, y2: orig.y2 };
    if (h === 0 || h === 6 || h === 7) b.x1 = pt.x;
    if (h === 2 || h === 3 || h === 4) b.x2 = pt.x;
    if (h === 0 || h === 1 || h === 2) b.y1 = pt.y;
    if (h === 4 || h === 5 || h === 6) b.y2 = pt.y;
    b.x1 = clamp(b.x1, 0, S.iw); b.x2 = clamp(b.x2, 0, S.iw);
    b.y1 = clamp(b.y1, 0, S.ih); b.y2 = clamp(b.y2, 0, S.ih);
    return normalize(b);
  }

  function normalize(b) {
    return {
      x1: Math.min(b.x1, b.x2), y1: Math.min(b.y1, b.y2),
      x2: Math.max(b.x1, b.x2), y2: Math.max(b.y1, b.y2),
      cls: b.cls != null ? b.cls : 0,
      conf: b.conf != null ? b.conf : null,
      src: b.src || 'human',
    };
  }

  const MIN_SIZE = 3;

  cv.addEventListener('mousedown', (e) => {
    if (!S.img) return;
    const rect = cv.getBoundingClientRect();
    const mx = e.clientX - rect.left, my = e.clientY - rect.top;
    const pt = toImg(mx, my);

    if (e.button === 1 || (e.button === 0 && S.space)) {
      S.drag = { type: 'pan', mx, my, vx: S.view.x, vy: S.view.y };
      stage.classList.add('panning');
      e.preventDefault();
      return;
    }
    if (e.button !== 0) return;

    const hit = selectAt(mx, my);
    if (hit && hit.type === 'handle' && S.sel >= 0) {
      S.drag = { type: 'resize', h: hit.h, orig: { ...S.boxes[S.sel] } };
      S._before = JSON.stringify(S.boxes);
      return;
    }
    if (hit && hit.type === 'box') {
      S.sel = hit.i;
      S.drag = { type: 'move', i: hit.i, start: pt, orig: { ...S.boxes[hit.i] } };
      S._before = JSON.stringify(S.boxes);
      updateSidebar(); draw();
      return;
    }
    S.sel = -1;
    S.drag = { type: 'new', start: pt };
    S.tmp = { x1: pt.x, y1: pt.y, x2: pt.x, y2: pt.y };
    updateSidebar(); draw();
  });

  cv.addEventListener('mousemove', (e) => {
    const rect = cv.getBoundingClientRect();
    const mx = e.clientX - rect.left, my = e.clientY - rect.top;
    updateStatusRight(mx, my);
    if (!S.drag) return;

    const pt = toImg(mx, my);
    if (S.drag.type === 'pan') {
      S.view.x = S.drag.vx + (mx - S.drag.mx);
      S.view.y = S.drag.vy + (my - S.drag.my);
      draw();
    } else if (S.drag.type === 'new') {
      S.tmp = {
        x1: clamp(S.drag.start.x, 0, S.iw), y1: clamp(S.drag.start.y, 0, S.ih),
        x2: clamp(pt.x, 0, S.iw), y2: clamp(pt.y, 0, S.ih),
      };
      draw();
    } else if (S.drag.type === 'move') {
      const dx = pt.x - S.drag.start.x, dy = pt.y - S.drag.start.y;
      const o = S.drag.orig;
      let nb = { x1: o.x1 + dx, y1: o.y1 + dy, x2: o.x2 + dx, y2: o.y2 + dy, cls: o.cls, conf: o.conf, src: 'human' };
      // 平移时不缩减尺寸，超出边界就整体推回
      const w = nb.x2 - nb.x1, h = nb.y2 - nb.y1;
      nb.x1 = clamp(nb.x1, 0, S.iw - w); nb.x2 = nb.x1 + w;
      nb.y1 = clamp(nb.y1, 0, S.ih - h); nb.y2 = nb.y1 + h;
      S.boxes[S.drag.i] = nb;
      draw();
    } else if (S.drag.type === 'resize') {
      S.boxes[S.sel] = { ...applyResize(S.drag.orig, S.drag.h, pt), src: 'human' };
      updateSidebar(); draw();
    }
  });

  window.addEventListener('mouseup', () => {
    if (!S.drag) return;
    const d = S.drag;
    S.drag = null;
    stage.classList.remove('panning');

    if (d.type === 'pan') return;

    if (d.type === 'new') {
      const t = S.tmp;
      S.tmp = null;
      if (t && Math.abs(t.x2 - t.x1) > MIN_SIZE && Math.abs(t.y2 - t.y1) > MIN_SIZE) {
        S.undo.push({ boxes: JSON.stringify(S.boxes), sel: S.sel });
        if (S.undo.length > 80) S.undo.shift();
        S.redo.length = 0;
        S.boxes.push(normalize({ ...t, cls: 0, conf: null, src: 'human' }));
        S.sel = S.boxes.length - 1;
        S.dirty = true;
        S.src = S.boxes.some((b) => b.src === 'model') ? 'model' : 'human';
        updateSidebar();
      }
      draw();
      return;
    }

    if (S._before && S._before !== JSON.stringify(S.boxes)) {
      S.undo.push({ boxes: S._before, sel: S.sel });
      if (S.undo.length > 80) S.undo.shift();
      S.redo.length = 0;
      S.dirty = true;
    }
    S._before = null;
    updateSidebar(); draw();
  });

  cv.addEventListener('wheel', (e) => {
    if (!S.img) return;
    e.preventDefault();
    const rect = cv.getBoundingClientRect();
    const mx = e.clientX - rect.left, my = e.clientY - rect.top;
    const before = toImg(mx, my);
    const factor = e.deltaY < 0 ? 1.15 : 1 / 1.15;
    const ns = clamp(S.view.s * factor, 0.005, 40);
    S.view.s = ns;
    S.view.x = mx - before.x * ns;
    S.view.y = my - before.y * ns;
    updateStatusRight(mx, my);
    draw();
  }, { passive: false });

  cv.addEventListener('contextmenu', (e) => {
    e.preventDefault();
    const rect = cv.getBoundingClientRect();
    const hit = selectAt(e.clientX - rect.left, e.clientY - rect.top);
    if (hit && hit.type === 'box') {
      S.sel = hit.i;
      removeSelected();
    }
  });

  // ---------------------------------------------------------------- ops
  function removeSelected() {
    if (S.sel < 0 || S.sel >= S.boxes.length) return;
    snapshot();
    S.boxes.splice(S.sel, 1);
    S.sel = -1;
    S.dirty = true;
    updateSidebar(); draw();
  }

  async function save() {
    await flushSave();
    if (!S.dirty) hint('已保存', 1200);
    updateStatusLeft();
  }

  async function prelabel() {
    if (S.idx < 0 || S.busy) return;
    if (S.boxes.length && !confirm('用模型重新预框会覆盖当前所有框，继续？')) return;
    S.busy = true;
    hint('模型推理中…');
    try {
      const j = await post('/api/prelabel', { i: S.idx, conf: S.conf });
      if (!j.ok) { hint('预框失败：' + j.error, 6000, true); return; }
      snapshot();
      setBoxes(j.boxes, 'model');
      hint(`预框 ${j.boxes.length} 个荚，检查后 Ctrl+S 保存`, 3000);
    } catch (err) {
      hint('预框失败：' + err.message, 6000, true);
    } finally {
      S.busy = false;
    }
  }

  async function bulkPrelabel() {
    const todo = S.images.filter((x) => x.n === null).length;
    if (!todo) { hint('所有图片都已有标签了', 3000); return; }
    if (!confirm(`对 ${todo} 张未标注图片批量预框？会用当前置信度 ${S.conf}，已存在的标签不覆盖。`)) return;
    const j = await post('/api/prelabel_all', { conf: S.conf, overwrite: false });
    if (!j.ok) { hint('启动失败：' + j.error, 5000, true); return; }
    S.jobWasRunning = true;
    $('jobbar').classList.remove('hidden');
  }

  async function pollJob() {
    let j;
    try { j = await api('/api/job'); } catch (e) { return; }
    if (j.running) {
      S.jobWasRunning = true;
      $('jobbar').classList.remove('hidden');
      const pct = j.total ? (j.done / j.total) * 100 : 0;
      $('jobfill').style.width = pct.toFixed(1) + '%';
      $('jobtext').textContent = `${j.done}/${j.total} · ${j.current}`;
    } else if (S.jobWasRunning) {
      S.jobWasRunning = false;
      $('jobbar').classList.add('hidden');
      await refreshList();
      hint('批量预框完成，可以逐张检查了', 3000);
    }
    if (j.model_error) hint('模型不可用：' + j.model_error, 8000, true);
  }

  // ---------------------------------------------------------------- nav
  function navigate(delta) {
    if (!S.images.length) return;
    const visible = visibleIndexes();
    const pos = visible.indexOf(S.idx);
    let next;
    if (pos < 0) next = visible[0];
    else next = visible[clamp(pos + delta, 0, visible.length - 1)];
    if (next != null && next !== S.idx) loadIndex(next);
  }

  function visibleIndexes() {
    const q = $('search').value.trim().toLowerCase();
    const only = $('onlyUnlabeled').checked;
    return S.images
      .filter((it) => (!q || it.rel.toLowerCase().includes(q)) && (!only || it.n === null))
      .map((it) => it.i);
  }

  // ---------------------------------------------------------------- export
  function openExport() {
    const labeled = S.images.filter((x) => x.n !== null).length;
    if (!labeled) { hint('还没有已保存的标签，先保存几张', 3500, true); return; }
    $('exOut').value = S.cfg ? S.cfg.source.replace(/[\\/][^\\/]+[\\/]?$/, '') + '\\podset_export' : '';
    $('exResult').classList.add('hidden');
    $('modal').classList.remove('hidden');
  }
  function closeExport() { $('modal').classList.add('hidden'); }

  async function runExport() {
    const out = $('exOut').value.trim();
    if (!out) { $('exResult').textContent = '请填写输出目录'; $('exResult').classList.remove('hidden'); return; }
    $('exRun').disabled = true;
    $('exResult').textContent = '导出中…';
    $('exResult').classList.remove('hidden');
    try {
      const j = await post('/api/export', {
        out,
        val_frac: parseFloat($('exVal').value) || 0,
        link: $('exLink').checked,
        coco: $('exCoco').checked,
      });
      if (!j.ok) throw new Error(j.error || '导出失败');
      const r = j.report;
      $('exResult').textContent =
        `完成 ✔\n图片 ${r.images}（训练 ${r.train} / 验证 ${r.val}）\n` +
        `荚总数 ${r.pods_total}，平均 ${r.pods_mean}/图，空图 ${r.empty_images} 张\n` +
        `输出：${r.out}`;
    } catch (err) {
      $('exResult').textContent = '导出失败：' + err.message;
    } finally {
      $('exRun').disabled = false;
    }
  }

  // ---------------------------------------------------------------- events
  function bind() {
    $('list').addEventListener('click', (e) => {
      const row = e.target.closest('.item[data-i]');
      if (row) loadIndex(parseInt(row.dataset.i, 10));
    });
    $('search').addEventListener('input', renderList);
    $('onlyUnlabeled').addEventListener('change', renderList);

    $('btnSave').addEventListener('click', save);
    $('btnPrelabel').addEventListener('click', prelabel);
    $('btnAll').addEventListener('click', bulkPrelabel);
    $('btnExport').addEventListener('click', openExport);
    $('btnDel').addEventListener('click', removeSelected);
    $('btnUndo').addEventListener('click', undo);
    $('btnRedo').addEventListener('click', redo);
    $('jobcancel').addEventListener('click', () => post('/api/cancel', {}));

    $('conf').addEventListener('input', (e) => {
      S.conf = parseFloat(e.target.value);
      $('confVal').textContent = S.conf.toFixed(2);
    });

    const fields = ['fx1', 'fy1', 'fx2', 'fy2'];
    fields.forEach((id) => {
      $(id).addEventListener('change', () => {
        if (S.sel < 0 || S.sel >= S.boxes.length) return;
        const b = S.boxes[S.sel];
        const nb = normalize({
          x1: parseFloat($('fx1').value) || 0,
          y1: parseFloat($('fy1').value) || 0,
          x2: parseFloat($('fx2').value) || 0,
          y2: parseFloat($('fy2').value) || 0,
          cls: b.cls, conf: b.conf, src: 'human',
        });
        nb.x1 = clamp(nb.x1, 0, S.iw); nb.x2 = clamp(nb.x2, 0, S.iw);
        nb.y1 = clamp(nb.y1, 0, S.ih); nb.y2 = clamp(nb.y2, 0, S.ih);
        snapshot();
        S.boxes[S.sel] = nb;
        S.dirty = true;
        updateSidebar(); draw();
      });
    });

    $('exCancel').addEventListener('click', closeExport);
    $('exRun').addEventListener('click', runExport);
    $('modal').addEventListener('click', (e) => { if (e.target === $('modal')) closeExport(); });

    window.addEventListener('keydown', (e) => {
      const tag = (e.target.tagName || '').toLowerCase();
      const inField = tag === 'input' || tag === 'textarea';
      if (e.code === 'Space' && !inField) { S.space = true; e.preventDefault(); }

      if (e.key === 'Escape') {
        S.sel = -1; S.drag = null; S.tmp = null; closeExport();
        updateSidebar(); draw();
        return;
      }
      if (inField) return;

      const k = e.key.toLowerCase();
      if ((e.ctrlKey || e.metaKey) && k === 's') { e.preventDefault(); save(); return; }
      if ((e.ctrlKey || e.metaKey) && k === 'z') {
        e.preventDefault(); if (e.shiftKey) redo(); else undo(); return;
      }
      if ((e.ctrlKey || e.metaKey) && k === 'y') { e.preventDefault(); redo(); return; }
      if (e.ctrlKey || e.metaKey) return;

      if (k === 'w') { e.preventDefault(); prelabel(); }
      else if (k === 'a' || e.key === 'ArrowLeft') { e.preventDefault(); navigate(-1); }
      else if (k === 'd' || e.key === 'ArrowRight') { e.preventDefault(); navigate(1); }
      else if (k === 'delete' || k === 'backspace') { e.preventDefault(); removeSelected(); }
      else if (k === 'f') { fitView(); }
      else if (k === 's') { save(); }
    });

    window.addEventListener('keyup', (e) => { if (e.code === 'Space') S.space = false; });

    window.addEventListener('beforeunload', (e) => {
      if (S.dirty) { doSave(); e.preventDefault(); e.returnValue = ''; }
    });

    new ResizeObserver(() => { resizeCanvas(); draw(); }).observe(stage);
  }

  // ---------------------------------------------------------------- boot
  async function boot() {
    bind();
    resizeCanvas();
    try {
      const cfg = await api('/api/config');
      S.cfg = cfg;
      S.conf = cfg.conf;
      $('conf').value = cfg.conf;
      $('confVal').textContent = Number(cfg.conf).toFixed(2);
      $('meta').textContent = `${cfg.source}  ·  标签 → ${cfg.labels}  ·  模型 ${basename(cfg.weights)} (${cfg.imgsz}px, IoU ${cfg.iou})`;
      if (cfg.model_error) hint('模型不可用：' + cfg.model_error, 10000, true);
      await refreshList(false);
      if (!S.images.length) { hint('这个目录里没有图片', 0, true); return; }
      await loadIndex(0);
      setInterval(pollJob, 1200);
    } catch (err) {
      hint('初始化失败：' + err.message, 0, true);
    }
  }

  boot();
})();
