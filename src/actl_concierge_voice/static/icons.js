// The microphone and the speaker, drawn in the style of the base's icon set, which has neither.

const SVG = 'http://www.w3.org/2000/svg';

function shape(tag, attrs) {
  const node = document.createElementNS(SVG, tag);
  for (const [name, value] of Object.entries(attrs)) node.setAttribute(name, value);
  return node;
}

function icon(...shapes) {
  const svg = shape('svg', {
    class: 'icon',
    viewBox: '0 0 24 24',
    fill: 'none',
    stroke: 'currentColor',
    'stroke-width': '2',
    'stroke-linecap': 'round',
    'stroke-linejoin': 'round',
    'aria-hidden': 'true',
    focusable: 'false',
  });
  svg.append(...shapes);
  return svg;
}

export const micIcon = () =>
  icon(
    shape('rect', { x: '9', y: '3', width: '6', height: '11', rx: '3' }),
    shape('path', { d: 'M5 11a7 7 0 0 0 14 0M12 18v3' }),
  );

export const speakerIcon = () =>
  icon(
    shape('path', { d: 'M4 9v6h4l5 4V5L8 9H4z' }),
    shape('path', { d: 'M16.5 8.5a5 5 0 0 1 0 7' }),
  );
