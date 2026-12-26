export const byId = (id) => document.getElementById(id);

export function element(tag, attributes = {}, ...children) {
  const node = document.createElement(tag);
  Object.entries(attributes).forEach(([name, value]) => {
    if (name === 'class') node.className = value;
    else node.setAttribute(name, value);
  });
  node.append(...children.flat().filter((child) => child !== null && child !== undefined));
  return node;
}

export function richText(text) {
  return text.split('`').map((part, i) => (i % 2 ? element('code', {}, part) : part));
}
