'use strict';

const $ = id => document.getElementById(id);
const groups = window.GROUPS || [];
const vectorMaps = window.VECTOR_MAPS || {};
const svgNamespace = 'http://www.w3.org/2000/svg';
const progressKey = 'cet6-word-map-current-v1';
const marksKey = 'cet6-circled-words-v1';
const dictionary = new Map();
const textMeasure = document.createElement('canvas').getContext('2d');
let current = 0;
let activeWord = -1;
let anchor = null;
let circleMode = false;
let scale = 1;
let fitToWindow = false;

function wordKey(word) {
  return word.normalize('NFKC').trim().toLowerCase();
}

groups.forEach((group, groupIndex) => {
  group.words.forEach((word, wordIndex) => {
    const key = wordKey(word.word);
    if (!dictionary.has(key)) {
      dictionary.set(key, { word: word.word, meaning: word.meaning, locations: [] });
    }
    const entry = dictionary.get(key);
    if (!entry.locations.some(location => location.groupIndex === groupIndex)) {
      entry.locations.push({ groupIndex, wordIndex });
    }
  });
});

function readMarks() {
  try {
    const stored = JSON.parse(localStorage.getItem(marksKey) || '{"version":1,"words":[]}');
    if (stored.version !== 1 || !Array.isArray(stored.words)) return new Set();
    return new Set(stored.words.filter(key => dictionary.has(key)));
  } catch {
    $('storageWarning').hidden = false;
    return null;
  }
}

let marked = readMarks() || new Set();

function svgElement(name, attributes = {}) {
  const element = document.createElementNS(svgNamespace, name);
  for (const [key, value] of Object.entries(attributes)) element.setAttribute(key, String(value));
  return element;
}

function textElement(name, className, text) {
  const element = document.createElement(name);
  element.className = className;
  element.textContent = text;
  return element;
}

function hideMeaning(restoreFocus = false) {
  if (restoreFocus && anchor?.isConnected) anchor.focus({ preventScroll: true });
  if (anchor) anchor.classList.remove('active');
  anchor = null;
  activeWord = -1;
  $('pop').hidden = true;
}

function placeMeaning() {
  if (!anchor?.isConnected) return;
  const rect = anchor.getBoundingClientRect();
  const popup = $('pop');
  popup.style.left = Math.max(12, Math.min(innerWidth - popup.offsetWidth - 12,
    rect.left + rect.width / 2 - popup.offsetWidth / 2)) + 'px';
  const below = rect.bottom + 10;
  popup.style.top = (below + popup.offsetHeight < innerHeight - 12
    ? below : Math.max(12, rect.top - popup.offsetHeight - 10)) + 'px';
}

function updateMarkButton() {
  if (activeWord < 0) return;
  const isMarked = marked.has(wordKey(groups[current].words[activeWord].word));
  $('markWord').textContent = isMarked ? '取消圈选' : '圈起这个词';
  $('markWord').setAttribute('aria-pressed', String(isMarked));
}

function reveal(wordIndex, node) {
  if (anchor === node) {
    hideMeaning();
    return;
  }
  hideMeaning();
  activeWord = wordIndex;
  anchor = node;
  anchor.classList.add('active');
  const word = groups[current].words[wordIndex];
  $('term').textContent = word.word;
  $('meaning').textContent = word.meaning;
  updateMarkButton();
  $('pop').hidden = false;
  placeMeaning();
}

function refreshMarks() {
  $('markedCount').textContent = marked.size;
  document.querySelectorAll('.word-node').forEach(node => {
    const isMarked = marked.has(node.dataset.key);
    node.querySelector('.word-ring').setAttribute('visibility', isMarked ? 'visible' : 'hidden');
    node.setAttribute('aria-label', node.dataset.term + (isMarked ? '，已圈选' : '') + '，查看释义');
  });
  updateMarkButton();
}

function toggleMark(key) {
  const latest = readMarks();
  if (latest) marked = latest;
  const removing = marked.has(key);
  if (removing) marked.delete(key);
  else marked.add(key);
  try {
    localStorage.setItem(marksKey, JSON.stringify({ version: 1, words: [...marked] }));
  } catch {
    $('storageWarning').hidden = false;
  }
  refreshMarks();
  if ($('notebook').open) renderNotebook();
  $('announcement').textContent = dictionary.get(key).word + (removing ? ' 已取消圈选' : ' 已加入圈词清单');
}

function activateWord(wordIndex, node) {
  if (circleMode) {
    hideMeaning();
    toggleMark(node.dataset.key);
  } else reveal(wordIndex, node);
}

function drawMap(group) {
  const map = vectorMaps[group.id];
  const svg = svgElement('svg', {
    viewBox: '-14 -14 ' + (map.width + 28) + ' ' + (map.height + 28),
    role: 'group',
    'aria-label': group.title + '，点击单词查看释义'
  });
  const geometry = svgElement('g', { 'aria-hidden': 'true' });
  for (const path of map.paths) {
    geometry.append(svgElement('path', { d: path.d, fill: path.fill, 'fill-rule': 'evenodd' }));
  }
  for (const label of map.labels) {
    const text = svgElement('text', {
      x: label.x, y: label.y,
      fill: label.fill,
      'font-size': label.fontSize,
      'font-family': '"Microsoft YaHei", sans-serif',
      'text-anchor': label.anchor || 'start'
    });
    text.textContent = label.text;
    geometry.append(text);
  }
  svg.append(geometry);
  group.words.forEach((word, wordIndex) => {
    const x = word.x * map.width / 100;
    const y = word.y * map.height / 100;
    const width = word.w * map.width / 100;
    const height = word.h * map.height / 100;
    const fontSize = Math.max(14, Math.min(20, height * .8));
    let targetHeight = height + 6;
    for (const neighbor of group.words) {
      const sharedX = Math.min(word.x + word.w, neighbor.x + neighbor.w) - Math.max(word.x, neighbor.x);
      const distance = Math.abs(word.y + word.h / 2 - neighbor.y - neighbor.h / 2) * map.height / 100;
      if (sharedX > 0 && distance > 0) targetHeight = Math.min(targetHeight, distance - 1);
    }
    const node = svgElement('g', { class: 'word-node', role: 'button', tabindex: '0' });
    node.dataset.key = wordKey(word.word);
    node.dataset.term = word.word;
    node.dataset.word = wordIndex;
    node.append(svgElement('rect', {
      class: 'hit', x: x - 4, y: y + height / 2 - targetHeight / 2,
      width: width + 8, height: Math.max(1, targetHeight), rx: 4
    }));
    const text = svgElement('text', {
      x: x + width / 2, y: y + height / 2,
      'dominant-baseline': 'central', 'text-anchor': 'middle',
      'font-size': fontSize
    });
    textMeasure.font = fontSize + 'px Georgia';
    if (textMeasure.measureText(word.word).width > width) {
      text.setAttribute('textLength', width);
      text.setAttribute('lengthAdjust', 'spacingAndGlyphs');
    }
    text.textContent = word.word;
    node.append(text);
    node.append(svgElement('ellipse', {
      class: 'word-ring', cx: x + width / 2, cy: y + height / 2,
      rx: width / 2 + 7, ry: height / 2 + 5,
      transform: 'rotate(-5 ' + (x + width / 2) + ' ' + (y + height / 2) + ')',
      visibility: 'hidden'
    }));
    node.addEventListener('click', () => activateWord(wordIndex, node));
    node.addEventListener('keydown', event => {
      if (event.key === 'Enter' || event.key === ' ') {
        event.preventDefault();
        activateWord(wordIndex, node);
      }
    });
    svg.append(node);
  });
  $('figure').replaceChildren(svg);
  $('partialNote').hidden = !map.partial;
  refreshMarks();
}

function availableWidth() {
  const style = getComputedStyle($('board'));
  return $('board').clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
}

function applyScale() {
  const map = vectorMaps[groups[current].id];
  const baseWidth = map.width + 28;
  const width = fitToWindow ? availableWidth() : baseWidth * scale;
  $('figure').style.width = width + 'px';
  const percentage = Math.round(width / baseWidth * 100);
  $('zoomReset').textContent = percentage + '%';
  $('zoomReset').setAttribute('aria-label', '当前缩放 ' + percentage + '%，点击适合窗口');
  $('zoomOut').disabled = !fitToWindow && scale <= .35;
  $('zoomIn').disabled = !fitToWindow && scale >= 3;
}

function changeZoom(multiplier) {
  hideMeaning();
  if (fitToWindow) {
    scale = availableWidth() / (vectorMaps[groups[current].id].width + 28);
    fitToWindow = false;
  }
  scale = Math.max(.35, Math.min(3, scale * multiplier));
  applyScale();
}

function show(index) {
  if (index < 0 || index >= groups.length) return;
  hideMeaning();
  current = index;
  const group = groups[current];
  $('title').textContent = group.title;
  $('progress').textContent = '词群 ' + (current + 1) + ' / ' + groups.length;
  $('source').textContent = 'PDF 第 ' + group.page + ' 页';
  $('prev').disabled = current === 0;
  $('next').disabled = current === groups.length - 1;
  drawMap(group);
  scale = 1;
  fitToWindow = availableWidth() >= vectorMaps[group.id].width;
  applyScale();
  $('board').scrollTo(0, 0);
  try {
    localStorage.setItem(progressKey, String(group.id));
  } catch {
    $('storageWarning').hidden = false;
  }
}

function renderCatalog() {
  const query = $('query').value.trim().toLowerCase();
  const box = $('results');
  box.replaceChildren();
  groups.forEach((group, groupIndex) => {
    const hit = query && group.words.find(word => word.word.toLowerCase().includes(query));
    if (query && String(groupIndex + 1) !== query && !group.title.toLowerCase().includes(query) && !hit) return;
    const button = textElement('button', 'result' + (groupIndex === current ? ' current' : ''), '');
    const title = textElement('span', 'rtitle', group.title);
    if (hit) title.append(textElement('span', 'rsub', hit.word));
    button.append(textElement('span', 'num', String(groupIndex + 1).padStart(2, '0')),
      title, textElement('span', 'page', '第 ' + group.page + ' 页'));
    button.addEventListener('click', () => {
      $('catalog').close();
      show(groupIndex);
      if (hit) focusWord(group.words.indexOf(hit));
    });
    box.append(button);
  });
  if (!box.childElementCount) box.append(textElement('p', 'empty', '没有匹配词群，试试其他单词。'));
}

function focusWord(wordIndex) {
  const node = $('figure').querySelector('[data-word="' + wordIndex + '"]');
  node.scrollIntoView({ block: 'nearest', inline: 'center' });
  node.focus({ preventScroll: true });
  requestAnimationFrame(() => {
    if (node.isConnected) reveal(wordIndex, node);
  });
}

function renderNotebook() {
  const groupIndices = new Set();
  for (const key of marked) {
    dictionary.get(key).locations.forEach(location => groupIndices.add(location.groupIndex));
  }
  $('notebookStats').textContent = '已圈 ' + marked.size + ' 个单词 · 分布在 ' + groupIndices.size + ' 个词群，同词合并统计。';
  const query = $('markedQuery').value.trim().toLowerCase();
  const list = $('markedList');
  list.replaceChildren();
  for (const key of marked) {
    const entry = dictionary.get(key);
    if (query && !(entry.word + ' ' + entry.meaning).toLowerCase().includes(query)) continue;
    const row = textElement('article', 'marked-row', '');
    const header = textElement('div', 'marked-head', '');
    const remove = textElement('button', 'remove-mark', '取消圈选');
    remove.setAttribute('aria-label', '取消圈选 ' + entry.word);
    remove.addEventListener('click', () => {
      toggleMark(key);
      const nextButton = $('markedList').querySelector('.remove-mark');
      (nextButton || $('markedQuery')).focus();
    });
    header.append(textElement('strong', '', entry.word), remove);
    const locations = textElement('div', 'locations', '');
    for (const location of entry.locations) {
      const button = textElement('button', 'location', groups[location.groupIndex].title);
      button.addEventListener('click', () => {
        $('notebook').close();
        show(location.groupIndex);
        focusWord(location.wordIndex);
      });
      locations.append(button);
    }
    row.append(header, textElement('p', 'marked-meaning', entry.meaning), locations);
    list.append(row);
  }
  if (!list.childElementCount) {
    list.append(textElement('p', 'empty', marked.size
      ? '没有匹配的圈词。'
      : '还没有圈词。点击导图中的单词后选择“圈起这个词”，或开启圈词模式直接点选。'));
  }
}

$('prev').onclick = () => show(current - 1);
$('next').onclick = () => show(current + 1);
$('zoomIn').onclick = () => changeZoom(1.25);
$('zoomOut').onclick = () => changeZoom(.8);
$('zoomReset').onclick = () => {
  hideMeaning();
  fitToWindow = true;
  applyScale();
  $('board').scrollTo(0, 0);
};
$('circleMode').onclick = () => {
  hideMeaning();
  circleMode = !circleMode;
  $('circleMode').setAttribute('aria-pressed', String(circleMode));
  $('hint').textContent = circleMode
    ? '圈词模式已开启：点词打圈，再点取消。关闭圈词模式即可查义。'
    : '点击图中单词查看释义；开启圈词模式后，点词即可打圈。';
};
$('markWord').onclick = () => {
  if (activeWord >= 0) toggleMark(wordKey(groups[current].words[activeWord].word));
};
$('closePop').onclick = () => hideMeaning(true);
$('browse').onclick = () => {
  hideMeaning();
  $('query').value = '';
  renderCatalog();
  $('catalog').showModal();
  $('results').querySelector('.current')?.scrollIntoView({ block: 'nearest' });
  $('query').focus();
};
$('openNotebook').onclick = () => {
  hideMeaning();
  $('markedQuery').value = '';
  renderNotebook();
  $('notebook').showModal();
  $('markedQuery').focus();
};
$('query').oninput = renderCatalog;
$('markedQuery').oninput = renderNotebook;
$('closeCatalog').onclick = () => $('catalog').close();
$('closeNotebook').onclick = () => $('notebook').close();

for (const dialog of [$('catalog'), $('notebook')]) {
  dialog.addEventListener('click', event => {
    if (event.target !== dialog) return;
    const rect = dialog.getBoundingClientRect();
    if (event.clientX < rect.left || event.clientX > rect.right ||
        event.clientY < rect.top || event.clientY > rect.bottom) dialog.close();
  });
}
document.addEventListener('click', event => {
  if (anchor && !event.target.closest('.word-node, #pop')) hideMeaning();
});
document.addEventListener('keydown', event => {
  if ($('catalog').open || $('notebook').open || !groups.length ||
      event.altKey || event.ctrlKey || event.metaKey) return;
  if (event.key === 'Escape') hideMeaning(true);
  if (event.target === $('board') || /INPUT|TEXTAREA/.test(event.target.tagName)) return;
  if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
    event.preventDefault();
    show(current + (event.key === 'ArrowRight' ? 1 : -1));
  }
});
$('board').addEventListener('scroll', () => hideMeaning());
window.addEventListener('scroll', placeMeaning);
window.addEventListener('resize', () => {
  if (groups.length && vectorMaps[groups[current].id]) applyScale();
  placeMeaning();
});
window.addEventListener('storage', event => {
  if (event.key === marksKey || event.key === null) {
    marked = readMarks() || marked;
    refreshMarks();
    if ($('notebook').open) renderNotebook();
  }
});

if (groups.length && groups.every(group => vectorMaps[group.id])) {
  try {
    const storedId = localStorage.getItem(progressKey);
    current = Math.max(0, groups.findIndex(group => String(group.id) === storedId));
  } catch {
    $('storageWarning').hidden = false;
  }
  $('app').hidden = false;
  show(current);
} else {
  $('error').hidden = false;
  $('browse').disabled = true;
  $('openNotebook').disabled = true;
}
