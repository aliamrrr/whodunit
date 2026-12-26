const SHAPES = {
  chip: {
    base: '<path fill-rule="evenodd" d="M8 5h8a3 3 0 0 1 3 3v8a3 3 0 0 1-3 3H8a3 3 0 0 1-3-3V8a3 3 0 0 1 3-3Zm1.7 3.2A1.5 1.5 0 0 0 8.2 9.7v4.6a1.5 1.5 0 0 0 1.5 1.5h4.6a1.5 1.5 0 0 0 1.5-1.5V9.7a1.5 1.5 0 0 0-1.5-1.5Z"/><path class="line" d="M9 2.4v1.2M12 2.4v1.2M15 2.4v1.2M9 20.4v1.2M12 20.4v1.2M15 20.4v1.2M2.4 9h1.2M2.4 12h1.2M2.4 15h1.2M20.4 9h1.2M20.4 12h1.2M20.4 15h1.2"/>',
    accent: '<rect x="10" y="10" width="4" height="4" rx="1"/>',
  },
  firmware: {
    base: '<path fill-rule="evenodd" d="M6 3.5h12A3.5 3.5 0 0 1 21.5 7v10a3.5 3.5 0 0 1-3.5 3.5H6A3.5 3.5 0 0 1 2.5 17V7A3.5 3.5 0 0 1 6 3.5Zm.9 5.2a1 1 0 0 0 0 1.4L8.8 12l-1.9 1.9a1 1 0 0 0 1.4 1.4l2.6-2.6a1 1 0 0 0 0-1.4L8.3 8.7a1 1 0 0 0-1.4 0Zm5.6 5.3a1 1 0 0 0 0 2h4a1 1 0 0 0 0-2Z"/>',
  },
  datasheet: {
    base: '<path fill-rule="evenodd" d="M7 2.5h6.4a2 2 0 0 1 1.4.6l3.6 3.6a2 2 0 0 1 .6 1.4V18.5a3 3 0 0 1-3 3H7a3 3 0 0 1-3-3v-13a3 3 0 0 1 3-3Zm1.2 9.1a.9.9 0 0 0 0 1.8h6.6a.9.9 0 0 0 0-1.8Zm0 3.8a.9.9 0 0 0 0 1.8h4a.9.9 0 0 0 0-1.8Z"/>',
    accent: '<path d="M8.2 7h2.6a.9.9 0 0 1 0 1.8H8.2a.9.9 0 0 1 0-1.8Z"/>',
  },
  test: {
    base: '<path fill-rule="evenodd" d="M6 4h12a3.5 3.5 0 0 1 3.5 3.5v9A3.5 3.5 0 0 1 18 20H6a3.5 3.5 0 0 1-3.5-3.5v-9A3.5 3.5 0 0 1 6 4Zm.4 2.6a1.3 1.3 0 0 0-1.3 1.3v5a1.3 1.3 0 0 0 1.3 1.3h11.2a1.3 1.3 0 0 0 1.3-1.3v-5a1.3 1.3 0 0 0-1.3-1.3Z"/>',
    accent: '<path class="line" stroke-width="1.7" d="M7 11.7h2V9h3v2.7h3V9h2"/>',
  },
  read: {
    base: '<path d="M11 6.3C9.3 5 7 4.5 4.3 4.6A1.9 1.9 0 0 0 2.5 6.5v9.9c0 1.1.9 1.9 1.9 1.9 2.6 0 4.8.5 6.6 1.7ZM13 6.3c1.7-1.3 4-1.8 6.7-1.7a1.9 1.9 0 0 1 1.8 1.9v9.9c0 1.1-.9 1.9-1.9 1.9-2.6 0-4.8.5-6.6 1.7Z"/>',
  },
  second_checker: {
    base: '<path fill-rule="evenodd" d="M10 3a7 7 0 1 1 0 14 7 7 0 0 1 0-14Zm0 2.2a4.8 4.8 0 1 0 0 9.6 4.8 4.8 0 0 0 0-9.6Z"/><path class="line" stroke-width="2.6" d="m15.6 15.6 4.6 4.6"/>',
    accent: '<path class="line" d="m7.9 10.1 1.5 1.5 2.8-3"/>',
  },
  register_trace: {
    base: '<path class="line" d="M3 8.5h3.5v-4h5v4H15v-4h3.5v4H21"/>',
    accent: '<path class="line" d="M3 19h6v-4h5.5v4H21"/>',
  },
  datasheet_probe: {
    base: '<path d="M19.9 4.1a3.2 3.2 0 0 0-4.5 0l-1.7 1.7-.5-.5a1 1 0 0 0-1.4 1.4l5.5 5.5a1 1 0 0 0 1.4-1.4l-.5-.5 1.7-1.7a3.2 3.2 0 0 0 0-4.5ZM11.5 8.4 6 13.9c-.6.6-.9 1.3-1 2.1l-.1 1.4-1.5 1.5a1.2 1.2 0 0 0 1.7 1.7l1.5-1.5 1.4-.1c.8-.1 1.5-.4 2.1-1l5.5-5.5Z"/>',
    accent: '<circle cx="18.5" cy="18.5" r="2.2"/>',
  },
  simple_input: {
    base: '<rect x="3" y="3" width="18" height="18" rx="5.5" class="line"/>',
    accent: '<circle cx="12" cy="12" r="3.2"/>',
  },
  slow_motion: {
    base: '<path fill-rule="evenodd" d="M12 4a9 9 0 0 1 7.9 13.3c-.3.6-1 .9-1.7.9H5.8c-.7 0-1.4-.3-1.7-.9A9 9 0 0 1 12 4Zm-5.3 8.3a1.2 1.2 0 1 0 0 2.4 1.2 1.2 0 0 0 0-2.4Zm10.6 0a1.2 1.2 0 1 0 0 2.4 1.2 1.2 0 0 0 0-2.4ZM8.2 7.7a1 1 0 0 0-.3 1.4l2.5 3.9a2.1 2.1 0 1 0 1.7-1.1L9.6 8a1 1 0 0 0-1.4-.3Z"/>',
  },
  signal_count: {
    base: '<rect x="3" y="12" width="3.6" height="8" rx="1.5"/><rect x="8.2" y="8" width="3.6" height="12" rx="1.5"/><rect x="18.4" y="10" width="3.6" height="10" rx="1.5"/>',
    accent: '<rect x="13.3" y="4" width="3.6" height="16" rx="1.5"/>',
  },
  other_data: {
    base: '<path fill-rule="evenodd" d="M7.5 7h6A3.5 3.5 0 0 1 17 10.5v6a3.5 3.5 0 0 1-3.5 3.5h-6A3.5 3.5 0 0 1 4 16.5v-6A3.5 3.5 0 0 1 7.5 7Zm.3 2.7a1.2 1.2 0 1 0 0 2.4 1.2 1.2 0 0 0 0-2.4Zm5.4 5.2a1.2 1.2 0 1 0 0 2.4 1.2 1.2 0 0 0 0-2.4Zm-2.7-2.6a1.2 1.2 0 1 0 0 2.4 1.2 1.2 0 0 0 0-2.4Z"/>',
    accent: '<path class="line" d="M10 3.7h5.8a4.5 4.5 0 0 1 4.5 4.5V14"/>',
  },
  feed_checker: {
    base: '<path d="M12 2.6c.7 0 1.4.3 1.9.8l1 1 1.4-.1a2.7 2.7 0 0 1 2.9 2.9l-.1 1.4 1 1a2.7 2.7 0 0 1 0 3.8l-1 1 .1 1.4a2.7 2.7 0 0 1-2.9 2.9l-1.4-.1-1 1a2.7 2.7 0 0 1-3.8 0l-1-1-1.4.1a2.7 2.7 0 0 1-2.9-2.9l.1-1.4-1-1a2.7 2.7 0 0 1 0-3.8l1-1-.1-1.4a2.7 2.7 0 0 1 2.9-2.9l1.4.1 1-1c.5-.5 1.2-.8 1.9-.8Z"/><path fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="m8.6 11.7 2.3 2.3 4.5-4.7"/>',
  },
  own: {
    base: '<path class="line" d="M4 7.5h7M17.5 7.5H20M4 16.5h2.5M13 16.5h7"/><circle cx="9.7" cy="16.5" r="3"/>',
    accent: '<circle cx="14.3" cy="7.5" r="3"/>',
  },
  object: {
    base: '<path fill-rule="evenodd" d="M12 5c4.7 0 8.2 3 9.7 6.1.3.6.3 1.2 0 1.8C20.2 16 16.7 19 12 19s-8.2-3-9.7-6.1a2 2 0 0 1 0-1.8C3.8 8 7.3 5 12 5Zm0 2.8a4.2 4.2 0 1 0 0 8.4 4.2 4.2 0 0 0 0-8.4Z"/>',
    accent: '<circle cx="12" cy="12" r="2.1"/>',
  },
  accuse: {
    base: '<path class="line" d="M12 2.8v3M12 18.2v3M2.8 12h3M18.2 12h3"/><circle cx="12" cy="12" r="6.2" class="line"/>',
    accent: '<circle cx="12" cy="12" r="2.5"/>',
  },
  patch: {
    base: '<path d="M20.7 6.7a.7.7 0 0 0-1.2-.3l-2.3 2.3-2.2-.6-.6-2.2 2.3-2.3a.7.7 0 0 0-.3-1.2 5.6 5.6 0 0 0-7 7L3.7 15a3.3 3.3 0 0 0 0 4.7l.6.6a3.3 3.3 0 0 0 4.7 0l5.7-5.7a5.6 5.6 0 0 0 6-7.9Z"/><circle cx="6.7" cy="17.3" r="1.2" fill="#fff"/>',
  },
  up: { base: '<path class="line" stroke-width="2.3" d="M12 19V5.5M6.2 11 12 5.2 17.8 11"/>' },
  stop: { base: '<rect x="7" y="7" width="10" height="10" rx="2.6"/>' },
  plus: { base: '<path class="line" d="M12 5v14M5 12h14"/>' },
  down: { base: '<path class="line" d="m7 10 5 5 5-5"/>' },
  ok: {
    base: '<path fill-rule="evenodd" d="M12 3a9 9 0 1 1 0 18 9 9 0 0 1 0-18Z"/><path fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" d="m8.3 12.3 2.5 2.5 5-5.3"/>',
  },
  bad: {
    base: '<path d="M12 3a9 9 0 1 1 0 18 9 9 0 0 1 0-18Z"/><path fill="none" stroke="#fff" stroke-width="2.1" stroke-linecap="round" d="M12 7.7v5M12 16.2v.1"/>',
  },
  dma: {
    base: '<rect x="2" y="4" width="8.5" height="16" rx="3"/>',
    accent: '<path class="line" stroke-width="2.3" d="M14 12h7M17.6 8l4 4-4 4"/>',
  },
  uart: { base: '<path class="line" d="M3 15.5h3v-7h4.5v7H15v-7h3v7h3"/>' },
  spi: {
    base: '<path fill-rule="evenodd" d="M7.5 3h9A2.5 2.5 0 0 1 19 5.5v13a2.5 2.5 0 0 1-2.5 2.5h-9A2.5 2.5 0 0 1 5 18.5v-13A2.5 2.5 0 0 1 7.5 3Zm5.2 3.8L8.6 12.3a.8.8 0 0 0 .6 1.3h1.9l-.6 3.3c-.1.8.8 1.2 1.3.6l3.9-5.3a.8.8 0 0 0-.6-1.3h-1.9l.8-3.5c.2-.8-.8-1.3-1.3-.6Z"/>',
  },
};

export function createIcon(name) {
  const { base = '', accent = '' } = SHAPES[name] || {};
  const template = document.createElement('template');
  template.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true" stroke-width="1.9"><g>${base}</g><g class="accent">${accent}</g></svg>`;
  return template.content.firstElementChild;
}
