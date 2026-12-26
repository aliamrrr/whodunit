import { byId } from './dom.js';

const WIDE_SCREEN = 1040;
const SIDE_PANEL = 488;

function boardArea() {
  const { innerWidth: w, innerHeight: h } = window;
  if (!document.body.classList.contains('running')) {
    const dock = byId('dock').offsetHeight;
    return { x: 0, y: 8, w, h: Math.max(200, h - dock - Math.max(20, h * 0.045) - 14) };
  }
  return w >= WIDE_SCREEN ? { x: 0, y: 30, w: w - SIDE_PANEL, h: h - 130 } : { x: 0, y: 10, w, h: h * 0.44 - 6 };
}

export function fitBoard(board) {
  board.resize();
  board.setFrame(boardArea());
}
