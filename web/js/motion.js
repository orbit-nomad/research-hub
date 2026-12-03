/* Research Hub — Fluid Motion & Pointer Gesture Helpers (Apple WWDC Fluid Interfaces) */

export function prefersReducedMotion() {
  return Boolean(
    window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches,
  );
}

/** Apple's exact exponential-decay momentum projection (Designing Fluid Interfaces) */
export function projectMomentum(velocityPxPerSec, decelerationRate = 0.998) {
  return ((velocityPxPerSec / 1000) * decelerationRate) / (1 - decelerationRate);
}

/** Progressive rubber-band resistance past a boundary */
export function rubberband(overshoot, dimension = 240, constant = 0.55) {
  return (overshoot * dimension * constant) / (dimension + constant * Math.abs(overshoot));
}

/**
 * 1:1 Pointer Events Split-Screen Drag Controller
 * Preserves exact grab offset, clamps width to [320, min(760, 58vw)],
 * and supports double-click reset to defaultWidth (420px).
 */
export function attachSplitResize({
  handle,
  pane,
  defaultWidth = 420,
  minWidth = 320,
  onWidthChange,
  onCommit,
}) {
  if (!handle || !pane) return;
  let dragging = false;
  let startX = 0;
  let startWidth = defaultWidth;

  const maxWidth = () => Math.min(760, Math.floor(window.innerWidth * 0.58));

  handle.addEventListener('pointerdown', (e) => {
    if (e.button !== 0 && e.pointerType === 'mouse') return;
    dragging = true;
    startX = e.clientX;
    startWidth = pane.getBoundingClientRect().width || defaultWidth;
    pane.classList.add('dragging');
    handle.setPointerCapture(e.pointerId);
    e.preventDefault();
  });

  handle.addEventListener('pointermove', (e) => {
    if (!dragging) return;
    const delta = startX - e.clientX;
    const next = Math.max(minWidth, Math.min(maxWidth(), Math.round(startWidth + delta)));
    pane.style.width = `${next}px`;
    onWidthChange && onWidthChange(next);
  });

  function finish(e) {
    if (!dragging) return;
    dragging = false;
    pane.classList.remove('dragging');
    if (e && handle.hasPointerCapture(e.pointerId)) {
      handle.releasePointerCapture(e.pointerId);
    }
    const finalWidth = Math.round(pane.getBoundingClientRect().width) || defaultWidth;
    pane.style.width = '';
    onCommit && onCommit(finalWidth);
  }

  handle.addEventListener('pointerup', finish);
  handle.addEventListener('pointercancel', finish);

  handle.addEventListener('dblclick', () => {
    pane.style.width = '';
    onCommit && onCommit(defaultWidth);
  });
}

/**
 * Toast manager (Sonner-inspired: interruptible CSS transitions, pauses when hidden)
 */
export function showToast(message, tone = 'neutral', durationMs = 2800) {
  const stack = document.getElementById('toast-stack');
  if (!stack) return;
  const el = document.createElement('div');
  el.className = 'toast glass-elevated';
  const dot = document.createElement('span');
  dot.className =
    tone === 'ok'
      ? 'dot dot-ok'
      : tone === 'warn'
      ? 'dot dot-warn'
      : tone === 'crit'
      ? 'dot dot-crit'
      : 'dot';
  const text = document.createElement('span');
  text.textContent = message;
  el.append(dot, text);
  stack.appendChild(el);

  requestAnimationFrame(() => el.classList.add('show'));

  let remaining = durationMs;
  let timer = null;
  let startedAt = Date.now();

  function dismiss() {
    el.classList.remove('show');
    setTimeout(() => el.remove(), prefersReducedMotion() ? 10 : 240);
  }
  function startTimer() {
    startedAt = Date.now();
    timer = setTimeout(dismiss, remaining);
  }
  function pauseTimer() {
    if (timer) {
      clearTimeout(timer);
      timer = null;
      remaining = Math.max(400, remaining - (Date.now() - startedAt));
    }
  }

  el.addEventListener('mouseenter', pauseTimer);
  el.addEventListener('mouseleave', startTimer);
  el.addEventListener('click', dismiss);
  startTimer();
}
