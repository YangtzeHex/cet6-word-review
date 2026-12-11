'use strict';

const branchPalette = [
  { ink: '#237b68', line: '#72b7a3', fill: '#eaf6f0', border: '#b8dccf' },
  { ink: '#7861a6', line: '#ab96ce', fill: '#f1edf9', border: '#d5c9e9' },
  { ink: '#ad7131', line: '#d6ad77', fill: '#fcf3e6', border: '#e9d5b9' },
  { ink: '#3d7b9f', line: '#83b4cd', fill: '#edf5fa', border: '#c2dae8' },
  { ink: '#a25d78', line: '#cb96aa', fill: '#faeef3', border: '#e8cbd7' },
  { ink: '#7b8548', line: '#acb77c', fill: '#f2f5e7', border: '#d7dfbb' }
];

// The layout uses word relationships only. All coordinates are computed afresh.
function layoutWordMap(group, graph) {
  const measure = document.createElement('canvas').getContext('2d');
  measure.font = '500 18px "Segoe UI", sans-serif';
  const nodes = group.words.map((word, wordIndex) => ({
    wordIndex,
    children: [],
    width: Math.ceil(measure.measureText(word.word).width) + 32,
    height: 46,
    parent: graph.parents[wordIndex],
    depth: 0
  }));
  const roots = [];
  nodes.forEach(node => {
    if (node.parent < 0) roots.push(node);
    else nodes[node.parent].children.push(node);
  });
  function measureBranch(node, depth) {
    node.depth = depth;
    node.height = depth === 0 ? 50 : 46;
    const childHeights = node.children.map(child => measureBranch(child, depth + 1));
    node.span = Math.max(node.height, childHeights.reduce((sum, height) => sum + height, 0)
      + Math.max(0, childHeights.length - 1) * 18);
    return node.span;
  }
  roots.forEach(root => measureBranch(root, 0));
  const sides = [[], []];
  const sideSpans = [0, 0];
  [...roots].sort((a, b) => b.span - a.span || a.wordIndex - b.wordIndex).forEach((root, index) => {
    const side = sideSpans[0] <= sideSpans[1] ? 0 : 1;
    root.theme = branchPalette[index % branchPalette.length];
    sides[side].push(root);
    sideSpans[side] += root.span + 28;
  });
  const topic = group.title.replace(/相关/g, '').replace(/（原页残图）/g, '').trim();
  const rootLines = topic.length > 10 ? [topic.slice(0, Math.ceil(topic.length / 2)), topic.slice(Math.ceil(topic.length / 2))] : [topic];
  measure.font = '600 22px "Microsoft YaHei", sans-serif';
  const rootWidth = Math.max(146, ...rootLines.map(line => measure.measureText(line).width + 48));
  const rootHeight = rootLines.length === 1 ? 76 : 100;
  const centerY = Math.max(rootHeight, ...sideSpans.map(span => span - 28)) / 2;
  const rootBox = { x: -rootWidth / 2, y: centerY - rootHeight / 2, width: rootWidth, height: rootHeight, lines: rootLines };
  sides.forEach((sideRoots, sideIndex) => {
    const direction = sideIndex === 0 ? -1 : 1;
    sideRoots.sort((a, b) => a.wordIndex - b.wordIndex);
    const levelWidths = [];
    function measureLevels(node) {
      levelWidths[node.depth] = Math.max(levelWidths[node.depth] || 0, node.width);
      node.children.forEach(measureLevels);
    }
    sideRoots.forEach(measureLevels);
    const levelOffsets = [];
    let offset = rootWidth / 2 + 76;
    levelWidths.forEach((width, depth) => {
      levelOffsets[depth] = offset;
      offset += width + 44;
    });
    function placeBranch(node, top, theme) {
      node.theme = theme;
      node.side = direction;
      node.x = direction === 1 ? levelOffsets[node.depth] : -levelOffsets[node.depth] - node.width;
      node.y = top + node.span / 2 - node.height / 2;
      let childTop = top + (node.span - (node.children.reduce((sum, child) => sum + child.span, 0)
        + Math.max(0, node.children.length - 1) * 18)) / 2;
      node.children.forEach(child => {
        placeBranch(child, childTop, theme);
        childTop += child.span + 18;
      });
    }
    let top = centerY - (sideSpans[sideIndex] - (sideRoots.length ? 28 : 0)) / 2;
    sideRoots.forEach(root => {
      placeBranch(root, top, root.theme);
      top += root.span + 28;
    });
  });
  const minX = Math.min(rootBox.x, ...nodes.map(node => node.x));
  const maxX = Math.max(rootBox.x + rootBox.width, ...nodes.map(node => node.x + node.width));
  const minY = Math.min(rootBox.y, ...nodes.map(node => node.y));
  const maxY = Math.max(rootBox.y + rootBox.height, ...nodes.map(node => node.y + node.height));
  const shiftX = 46 - minX;
  const shiftY = 46 - minY;
  for (const box of [rootBox, ...nodes]) {
    box.x += shiftX;
    box.y += shiftY;
  }
  const edges = nodes.map(node => {
    const parent = node.parent < 0 ? rootBox : nodes[node.parent];
    const startX = node.side === 1 ? parent.x + parent.width : parent.x;
    const startY = parent.y + parent.height / 2;
    const endX = node.side === 1 ? node.x : node.x + node.width;
    const endY = node.y + node.height / 2;
    const handle = (endX - startX) * .5;
    return {
      d: 'M' + startX + ',' + startY + ' C' + (startX + handle) + ',' + startY
        + ' ' + (endX - handle) + ',' + endY + ' ' + endX + ',' + endY,
      color: node.theme.line,
      width: node.parent < 0 ? 2.5 : 1.8
    };
  });
  return { width: Math.ceil(maxX - minX + 92), height: Math.ceil(maxY - minY + 92), nodes, edges, root: rootBox, partial: group.partial === true };
}
