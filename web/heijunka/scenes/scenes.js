import { scenes } from './illustrations.js';

class LineScene extends HTMLElement {
  static observedAttributes = ['kind', 'unit', 'station', 'frequency', 'paused'];

  #canvas = document.createElement('canvas');
  #context = this.#canvas.getContext('2d', { alpha: false });
  #atlas = new Image();
  #scene;
  #visible = false;
  #frame = 0;
  #last = null;
  #time = 0;
  #selectedAt = -Infinity;
  #target = 0;
  #frequency = 0;
  #scale = 0;

  #intersection = new IntersectionObserver(entries => {
    this.#visible = entries[entries.length - 1].isIntersecting;
    this.#schedule();
  });

  #resize = new ResizeObserver(([entry]) => {
    const { width, height } = entry.contentRect;
    const ratio = Math.min(devicePixelRatio, 2, 1600 / width);
    this.#canvas.width = Math.round(width * ratio);
    this.#canvas.height = Math.round(height * ratio);
    this.#fit();
  });

  constructor() {
    super();
    const sheet = document.createElement('link');
    sheet.rel = 'stylesheet';
    sheet.href = new URL('./scenes.css', import.meta.url);
    this.#canvas.setAttribute('aria-hidden', 'true');
    this.#canvas.hidden = true;
    this.#atlas.decoding = 'async';
    this.attachShadow({ mode: 'open' }).append(sheet, this.#canvas);
  }

  connectedCallback() {
    this.#atlas.onload = this.#schedule;
    document.addEventListener('visibilitychange', this.#schedule);
    this.#intersection.observe(this);
    this.#resize.observe(this);
    this.#load();
  }

  disconnectedCallback() {
    this.#atlas.onload = null;
    document.removeEventListener('visibilitychange', this.#schedule);
    this.#intersection.disconnect();
    this.#resize.disconnect();
    this.#visible = false;
    this.#schedule();
  }

  attributeChangedCallback(name, previous, next) {
    if (previous === next) return;
    if (name === 'frequency') {
      this.#target = Number(next) / 100;
      if (previous === null || !this.isConnected) this.#frequency = this.#target;
    }
    if (!this.isConnected) return;
    if (name === 'kind') return this.#load();
    if (name === 'unit' || name === 'station') this.#selectedAt = this.#time;
    this.#schedule();
  }

  #load() {
    const value = this.getAttribute('kind');
    const kind = value === 'zone' || value === 'gate' ? value : 'line';
    if (this.#scene !== scenes[kind]) {
      this.#scene = scenes[kind];
      this.#canvas.hidden = true;
      this.#atlas.src = new URL(`./${kind}.webp`, import.meta.url);
      this.#time = 0;
      this.#last = null;
      this.#selectedAt = -Infinity;
    }
    this.#fit();
  }

  #fit() {
    const { width, height } = this.#canvas;
    this.#scale = Math.min(width / this.#scene.width, height / this.#scene.height);
    this.#schedule();
  }

  #schedule = () => {
    if (!this.isConnected || !this.#visible || document.hidden || !this.#scale ||
        !this.#atlas.complete || !this.#atlas.naturalWidth) {
      cancelAnimationFrame(this.#frame);
      this.#frame = 0;
      this.#last = null;
    } else if (!this.#frame) {
      this.#frame = requestAnimationFrame(this.#draw);
    }
  };

  #draw = now => {
    const paused = this.getAttribute('paused') === 'true';
    const dt = paused || this.#last === null ? 0 : Math.min(0.08, (now - this.#last) / 1000);
    this.#last = paused ? null : now;
    this.#time += dt;
    this.#frequency += (this.#target - this.#frequency) * (paused ? 1 : 1 - Math.exp(-12 * dt));
    const ctx = this.#context;
    const { width, height } = this.#canvas;
    const scale = this.#scale;
    const x = (width - 1344 * scale) / 2;
    const y = (height - 756 * scale) / 2;
    ctx.setTransform(scale, 0, 0, scale, x, y);
    ctx.drawImage(this.#atlas, 0, 0, 1344, 756, 0, 0, 1344, 756);

    // Extend only the empty studio edges when the panel is wider or taller than the camera.
    if (x > 0) {
      const margin = x / scale;
      ctx.drawImage(this.#atlas, 0, 0, 1, 756, -margin, 0, margin + 1, 756);
      ctx.drawImage(this.#atlas, 1343, 0, 1, 756, 1343, 0, margin + 1, 756);
    }
    if (y > 0) {
      const margin = y / scale;
      ctx.drawImage(this.#atlas, 0, 0, 1344, 1, 0, -margin, 1344, margin + 1);
      ctx.drawImage(this.#atlas, 0, 755, 1344, 1, 0, 755, 1344, margin + 1);
    }
    this.#scene.paint(ctx, this.#atlas, this.#time, this.#frequency, this.#time - this.#selectedAt);
    if (this.#canvas.hidden) this.#canvas.hidden = false;
    this.#frame = paused ? 0 : requestAnimationFrame(this.#draw);
  };
}

customElements.define('line-scene', LineScene);
