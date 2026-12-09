/* Animated warm blob background shared by the Games and Aurora pages. */
(() => {
  const WARM_PALETTE = [
    [255, 154, 158],  // soft pink
    [254, 207, 239],  // blush
    [252, 182, 159],  // peach
    [255, 110, 127],  // coral
    [248, 187, 208],  // rose
    [255, 218, 185],  // warm apricot
    [255, 166, 158],  // salmon
    [244, 154, 194],  // hot pink muted
    [200, 182, 232],  // soft lavender
    [174, 210, 240],  // light sky blue
  ];

  function initBlobBackground(options) {
    const {
      canvas,
      palette = WARM_PALETTE,
      count = 7,
      baseFill,
      alpha = [0.35, 0.25, 0.12],
      clear = false,
    } = options;

    const ctx = canvas.getContext('2d');

    function resize() {
      canvas.width = window.innerWidth;
      canvas.height = window.innerHeight;
    }
    resize();
    window.addEventListener('resize', resize);

    // Each blob has independent pseudo-random movement via incommensurate sine frequencies
    class Blob {
      constructor(i) {
        this.color = palette[i % palette.length];
        // Golden-ratio-based initial spread
        const phi = (1 + Math.sqrt(5)) / 2;
        this.baseX = ((i * phi) % 1);
        this.baseY = ((i * phi * phi) % 1);
        // Each blob gets unique irrational frequency multipliers → never repeats
        this.freqX1 = 0.13 + i * 0.071;
        this.freqY1 = 0.11 + i * 0.083;
        this.freqX2 = 0.037 + i * 0.029;
        this.freqY2 = 0.043 + i * 0.031;
        this.freqR  = 0.05 + i * 0.019;
        // Phase offsets from seeded hash
        this.phaseX = i * 2.39996;
        this.phaseY = i * 3.14159;
        this.baseRadius = Math.max(canvas.width, canvas.height) * (0.45 + (i % 3) * 0.1);
      }

      update(t) {
        const w = canvas.width, h = canvas.height;
        // Multi-frequency sine → organic pseudo-random
        this.x = w * (this.baseX
          + 0.3 * Math.sin(t * this.freqX1 + this.phaseX)
          + 0.15 * Math.sin(t * this.freqX2 + this.phaseX * 1.7));
        this.y = h * (this.baseY
          + 0.3 * Math.sin(t * this.freqY1 + this.phaseY)
          + 0.15 * Math.sin(t * this.freqY2 + this.phaseY * 1.3));
        this.radius = this.baseRadius * (0.85 + 0.15 * Math.sin(t * this.freqR + this.phaseX));
      }

      draw(ctx) {
        const [r, g, b] = this.color;
        const grad = ctx.createRadialGradient(this.x, this.y, 0, this.x, this.y, this.radius);
        grad.addColorStop(0,   `rgba(${r},${g},${b},${alpha[0]})`);
        grad.addColorStop(0.3, `rgba(${r},${g},${b},${alpha[1]})`);
        grad.addColorStop(0.6, `rgba(${r},${g},${b},${alpha[2]})`);
        grad.addColorStop(1,   `rgba(${r},${g},${b},0)`);
        ctx.fillStyle = grad;
        ctx.fillRect(0, 0, canvas.width, canvas.height);
      }
    }

    const blobs = Array.from({ length: count }, (_, i) => new Blob(i));

    function frame(ts) {
      const t = ts * 0.001; // seconds
      if (clear) {
        ctx.clearRect(0, 0, canvas.width, canvas.height);
      }
      ctx.fillStyle = baseFill;
      ctx.fillRect(0, 0, canvas.width, canvas.height);

      for (const blob of blobs) {
        blob.update(t);
        blob.draw(ctx);
      }
      requestAnimationFrame(frame);
    }
    requestAnimationFrame(frame);
  }

  window.initBlobBackground = initBlobBackground;
})();
