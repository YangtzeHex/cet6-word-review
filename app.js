'use strict';

const $ = id => document.getElementById(id);
const groups = window.GROUPS || [];
const wordGraphs = window.WORD_GRAPHS || {};
const mapLayouts = new Map();
const svgNamespace = 'http://www.w3.org/2000/svg';
const progressKey = 'cet6-word-map-current-v1';
const marksKey = 'cet6-circled-words-v1';
const dictionary = new Map();
let current = 0;
let activeEntry = null;
let anchor = null;
let circleMode = false;
let notebookOpen = false;
let scale = 1;
let fitToWindow = false;

function wordKey(word) {
  return word.normalize('NFKC').trim().toLowerCase();
}

groups.forEach((group, groupIndex) => {
  group.words.forEach((word, wordIndex) => {
    const key = wordKey(word.word);
    if (!dictionary.has(key)) {
      dictionary.set(key, {
        word: word.word, meaning: word.meaning,
        mnemonic: word.mnemonic || '', mnemonicType: word.mnemonicType || '',
        locations: []
      });
    }
    const entry = dictionary.get(key);
    if (word.mnemonic && (!entry.mnemonic || word.mnemonicType === '视频讲解')) {
      entry.mnemonic = word.mnemonic;
      entry.mnemonicType = word.mnemonicType || '';
    }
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
  activeEntry = null;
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
  if (!activeEntry) return;
  const isMarked = marked.has(wordKey(activeEntry.word));
  $('markWord').textContent = isMarked ? '取消圈选' : '圈起这个词';
  $('markWord').setAttribute('aria-pressed', String(isMarked));
}

function reveal(entry, node) {
  if (anchor === node) {
    hideMeaning();
    return;
  }
  hideMeaning();
  activeEntry = entry;
  anchor = node;
  anchor.classList.add('active');
  $('term').textContent = entry.word;
  $('meaning').textContent = entry.meaning;
  $('mnemonicBox').hidden = !entry.mnemonic;
  $('mnemonicType').textContent = entry.mnemonicType || '助记';
  $('mnemonicType').hidden = !entry.mnemonicType;
  $('mnemonic').textContent = entry.mnemonic || '';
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
  document.querySelectorAll('.chip').forEach(chip => {
    chip.classList.toggle('marked', marked.has(chip.dataset.key));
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
  if (notebookOpen) renderNotebook();
  $('announcement').textContent = dictionary.get(key).word + (removing ? ' 已取消圈选' : ' 已加入小本本');
}

function activateWord(wordIndex, node) {
  if (circleMode) {
    hideMeaning();
    toggleMark(node.dataset.key);
  } else reveal(groups[current].words[wordIndex], node);
}

function getMap(group) {
  if (!mapLayouts.has(group.id)) {
    mapLayouts.set(group.id, layoutWordMap(group, wordGraphs[group.id]));
  }
  return mapLayouts.get(group.id);
}

function drawMap(group) {
  const map = getMap(group);
  const svg = svgElement('svg', {
    viewBox: '0 0 ' + map.width + ' ' + map.height,
    role: 'group',
    'aria-label': group.title + '，点击单词查看释义'
  });
  const connectors = svgElement('g', { 'aria-hidden': 'true', class: 'connectors' });
  for (const edge of map.edges) {
    connectors.append(svgElement('path', {
      d: edge.d, fill: 'none', stroke: edge.color,
      'stroke-width': edge.width, 'stroke-linecap': 'round'
    }));
  }
  svg.append(connectors);
  const root = map.root;
  const topic = svgElement('g', { class: 'topic-node', 'aria-hidden': 'true' });
  topic.append(svgElement('rect', { x: root.x, y: root.y, width: root.width, height: root.height, rx: 19 }));
  root.lines.forEach((line, index) => {
    const label = svgElement('text', {
      x: root.x + root.width / 2,
      y: root.y + root.height / 2 - 9 + (index - (root.lines.length - 1) / 2) * 27,
      'text-anchor': 'middle', 'dominant-baseline': 'central', class: 'topic-title'
    });
    label.textContent = line;
    topic.append(label);
  });
  const count = svgElement('text', {
    x: root.x + root.width / 2, y: root.y + root.height / 2 + (root.lines.length === 1 ? 19 : 28),
    'text-anchor': 'middle', 'dominant-baseline': 'central', class: 'topic-count'
  });
  count.textContent = group.words.length + ' 个单词';
  topic.append(count);
  svg.append(topic);
  for (const box of map.nodes) {
    const wordIndex = box.wordIndex;
    const word = group.words[wordIndex];
    const node = svgElement('g', { class: 'word-node', role: 'button', tabindex: '0' });
    node.dataset.key = wordKey(word.word);
    node.dataset.term = word.word;
    node.dataset.word = wordIndex;
    node.style.setProperty('--node-ink', box.theme.ink);
    node.style.setProperty('--node-fill', box.theme.fill);
    node.style.setProperty('--node-border', box.theme.border);
    if (box.depth === 0) node.classList.add('branch-head');
    node.append(svgElement('rect', {
      class: 'node-card', x: box.x, y: box.y,
      width: box.width, height: box.height, rx: 11
    }));
    node.append(svgElement('rect', {
      class: 'hit', x: box.x - 2, y: box.y - 2,
      width: box.width + 4, height: box.height + 4, rx: 12
    }));
    const text = svgElement('text', {
      x: box.x + box.width / 2, y: box.y + box.height / 2,
      'dominant-baseline': 'central', 'text-anchor': 'middle'
    });
    text.textContent = word.word;
    node.append(text);
    node.append(svgElement('ellipse', {
      class: 'word-ring', cx: box.x + box.width / 2, cy: box.y + box.height / 2,
      rx: box.width / 2 + 7, ry: box.height / 2 + 5,
      transform: 'rotate(-3 ' + (box.x + box.width / 2) + ' ' + (box.y + box.height / 2) + ')',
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
  }
  $('figure').replaceChildren(svg);
  $('partialNote').hidden = !map.partial;
  refreshMarks();
}

function availableWidth() {
  const style = getComputedStyle($('board'));
  return $('board').clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
}

function applyScale() {
  const map = getMap(groups[current]);
  const baseWidth = map.width;
  const boardStyle = getComputedStyle($('board'));
  const availableHeight = parseFloat(boardStyle.maxHeight) - parseFloat(boardStyle.paddingTop) - parseFloat(boardStyle.paddingBottom);
  const width = fitToWindow ? Math.min(availableWidth(), baseWidth * availableHeight / map.height, baseWidth * 1.15) : baseWidth * scale;
  $('figure').style.width = width + 'px';
  const percentage = Math.round(width / baseWidth * 100);
  $('zoomReset').textContent = fitToWindow ? '原始大小' : '查看全图';
  $('zoomReset').setAttribute('aria-label', '当前缩放 ' + percentage + '%，' + $('zoomReset').textContent);
  $('zoomOut').disabled = !fitToWindow && scale <= .35;
  $('zoomIn').disabled = !fitToWindow && scale >= 3;
}

function changeZoom(multiplier) {
  hideMeaning();
  const board = $('board');
  const oldScale = parseFloat($('figure').style.width) / getMap(groups[current]).width;
  const centerX = (board.scrollLeft + availableWidth() / 2) / oldScale;
  const centerY = (board.scrollTop + board.clientHeight / 2) / oldScale;
  if (fitToWindow) {
    scale = oldScale;
    fitToWindow = false;
  }
  scale = Math.max(.35, Math.min(3, scale * multiplier));
  applyScale();
  board.scrollTo(Math.max(0, centerX * scale - availableWidth() / 2), Math.max(0, centerY * scale - board.clientHeight / 2));
}

function show(index) {
  if (index < 0 || index >= groups.length) return;
  hideMeaning();
  current = index;
  const group = groups[current];
  $('title').textContent = group.title;
  $('progress').textContent = '词群 ' + (current + 1) + ' / ' + groups.length;
  $('unit').textContent = group.unit ? 'Unit ' + group.unit + ' · Lesson ' + group.lesson : '';
  $('unit').hidden = !group.unit;
  $('source').textContent = group.source || 'PDF 第 ' + group.page + ' 页';
  $('prev').disabled = current === 0;
  $('next').disabled = current === groups.length - 1;
  drawMap(group);
  scale = 1;
  fitToWindow = innerWidth >= 650;
  applyScale();
  if (fitToWindow && parseFloat($('figure').style.width) / getMap(group).width < .72) {
    fitToWindow = false;
    scale = .85;
    applyScale();
  }
  const map = getMap(group);
  const actualScale = parseFloat($('figure').style.width) / map.width;
  $('board').scrollTo({
    left: Math.max(0, (map.root.x + map.root.width / 2) * actualScale - availableWidth() / 2),
    top: Math.max(0, (map.root.y + map.root.height / 2) * actualScale - $('board').clientHeight / 2)
  });
  try {
    localStorage.setItem(progressKey, String(group.id));
  } catch {
    $('storageWarning').hidden = false;
  }
}

function unitLabel(group) {
  return group.unit ? 'U' + group.unit + ' L' + group.lesson : '';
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
      title, textElement('span', 'page', unitLabel(group) || group.source || '第 ' + group.page + ' 页'));
    button.addEventListener('click', () => {
      $('catalog').close();
      setNotebook(false);
      show(groupIndex);
      if (hit) focusWord(group.words.indexOf(hit));
    });
    box.append(button);
  });
  if (!box.childElementCount) box.append(textElement('p', 'empty', '没有匹配词群，试试其他单词。'));
}

function focusWord(wordIndex) {
  if (parseFloat($('figure').style.width) / getMap(groups[current]).width < .8) {
    fitToWindow = false;
    scale = 1;
    applyScale();
  }
  const node = $('figure').querySelector('[data-word="' + wordIndex + '"]');
  node.scrollIntoView({ block: 'nearest', inline: 'center' });
  node.focus({ preventScroll: true });
  requestAnimationFrame(() => {
    if (node.isConnected) reveal(groups[current].words[wordIndex], node);
  });
}

function renderNotebook() {
  const groupIndices = new Set();
  for (const key of marked) {
    dictionary.get(key).locations.forEach(location => groupIndices.add(location.groupIndex));
  }
  $('notebookStats').textContent = '已圈 ' + marked.size + ' 个单词 · 分布在 ' + groupIndices.size +
    ' 个词群，点词查看释义和助记法。';
  const query = $('markedQuery').value.trim().toLowerCase();
  const list = $('markedList');
  list.replaceChildren();
  for (const key of marked) {
    const entry = dictionary.get(key);
    if (query && !(entry.word + ' ' + entry.meaning + ' ' + entry.mnemonic).toLowerCase().includes(query)) continue;
    const chip = textElement('button', 'chip', entry.word);
    chip.dataset.key = key;
    chip.addEventListener('click', () => reveal(entry, chip));
    list.append(chip);
  }
  if (!list.childElementCount) {
    list.append(textElement('p', 'empty', marked.size
      ? '没有匹配的圈词。'
      : '还没有圈词。点击导图中的单词后选择“圈起这个词”，或开启圈词模式直接点选。'));
  }
  refreshMarks();
}

function setNotebook(open) {
  if (notebookOpen === open) return;
  notebookOpen = open;
  hideMeaning();
  $('toggleNotebook').setAttribute('aria-pressed', String(open));
  $('toggleNotebook').firstChild.textContent = open ? '返回导图 ' : '小本本 ';
  document.querySelector('.heading').hidden = open;
  $('mapView').hidden = open;
  $('notebookView').hidden = !open;
  if (open) {
    $('markedQuery').value = '';
    renderNotebook();
    $('markedQuery').focus();
  }
}

$('prev').onclick = () => show(current - 1);
$('next').onclick = () => show(current + 1);
$('zoomIn').onclick = () => changeZoom(1.25);
$('zoomOut').onclick = () => changeZoom(.8);
$('zoomReset').onclick = () => {
  hideMeaning();
  fitToWindow = !fitToWindow;
  scale = 1;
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
  if (activeEntry) toggleMark(wordKey(activeEntry.word));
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
$('toggleNotebook').onclick = () => setNotebook(!notebookOpen);
$('query').oninput = renderCatalog;
$('markedQuery').oninput = renderNotebook;
$('closeCatalog').onclick = () => $('catalog').close();

$('catalog').addEventListener('click', event => {
  if (event.target !== $('catalog')) return;
  const rect = $('catalog').getBoundingClientRect();
  if (event.clientX < rect.left || event.clientX > rect.right ||
      event.clientY < rect.top || event.clientY > rect.bottom) $('catalog').close();
});
document.addEventListener('click', event => {
  if (anchor && !event.target.closest('.word-node, .chip, #pop')) hideMeaning();
});
document.addEventListener('keydown', event => {
  if ($('catalog').open || !groups.length || event.altKey || event.ctrlKey || event.metaKey) return;
  if (event.key === 'Escape') hideMeaning(true);
  if (notebookOpen || event.target === $('board') || /INPUT|TEXTAREA/.test(event.target.tagName)) return;
  if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
    event.preventDefault();
    show(current + (event.key === 'ArrowRight' ? 1 : -1));
  }
});
$('board').addEventListener('scroll', () => {
  if (!anchor || !$('board').contains(anchor)) return;
  const word = anchor.getBoundingClientRect();
  const board = $('board').getBoundingClientRect();
  if (word.right < board.left || word.left > board.right || word.bottom < board.top || word.top > board.bottom) {
    hideMeaning();
  } else placeMeaning();
});
window.addEventListener('scroll', placeMeaning);
window.addEventListener('resize', () => {
  if (groups.length && wordGraphs[groups[current].id]) applyScale();
  placeMeaning();
});
window.addEventListener('storage', event => {
  if (event.key === marksKey || event.key === null) {
    marked = readMarks() || marked;
    refreshMarks();
    if (notebookOpen) renderNotebook();
  }
});

if (groups.length && groups.every(group => wordGraphs[group.id]?.parents.length === group.words.length)) {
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
  $('toggleNotebook').disabled = true;
}
