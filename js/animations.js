/* ============================================================
   animations.js
   - Floating gold particles in the background
   - Scroll-triggered fade/slide animations (IntersectionObserver)
   - Auto-tagging of common elements with data-animate
   ============================================================ */

(function () {
  'use strict';

  /* ---------- 1. Floating gold particles ---------- */
  function createParticles(count) {
    if (document.querySelector('.gold-particles')) return; // already mounted
    const layer = document.createElement('div');
    layer.className = 'gold-particles';
    layer.setAttribute('aria-hidden', 'true');
    document.body.appendChild(layer);

    const total = count || 22;
    for (let i = 0; i < total; i++) {
      const p = document.createElement('span');
      const size = 4 + Math.random() * 10;          // 4–14 px
      const left = Math.random() * 100;             // 0–100 %
      const dur = 14 + Math.random() * 18;          // 14–32 s
      const delay = -Math.random() * dur;           // staggered start
      const op = 0.25 + Math.random() * 0.5;
      p.style.width  = size + 'px';
      p.style.height = size + 'px';
      p.style.left   = left + '%';
      p.style.bottom = '-30px';
      p.style.animationDuration = dur + 's';
      p.style.animationDelay    = delay + 's';
      p.style.opacity = op;
      layer.appendChild(p);
    }
  }

  /* ---------- 2. Scroll reveal ---------- */
  function setupScrollReveal() {
    const targets = document.querySelectorAll('[data-animate]');
    if (!targets.length) return;

    if (!('IntersectionObserver' in window)) {
      targets.forEach((el) => el.classList.add('visible'));
      return;
    }

    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            const el = entry.target;
            const delay = parseInt(el.getAttribute('data-animate-delay') || '0', 10);
            setTimeout(() => el.classList.add('visible'), delay);
            io.unobserve(el);
          }
        });
      },
      { threshold: 0.12, rootMargin: '0px 0px -40px 0px' }
    );

    targets.forEach((el) => io.observe(el));
  }

  /* ---------- 3. Auto-tag common elements ---------- */
  function autoTagElements() {
    // Hero block: title, paragraph, badge, buttons cascade
    const hero = document.querySelector('.hero');
    if (hero) {
      const items = hero.querySelectorAll('.hero-badge, h1, p, .hero-btns');
      items.forEach((el, i) => {
        if (!el.hasAttribute('data-animate')) {
          el.setAttribute('data-animate', 'fade-up');
          el.setAttribute('data-animate-delay', i * 120);
        }
      });
    }

    // Stats row
    document.querySelectorAll('.stats-grid > div').forEach((el, i) => {
      if (!el.hasAttribute('data-animate')) {
        el.setAttribute('data-animate', 'zoom-in');
        el.setAttribute('data-animate-delay', i * 90);
      }
    });

    // Cards in info-grid
    document.querySelectorAll('.info-grid .card').forEach((el, i) => {
      if (!el.hasAttribute('data-animate')) {
        el.setAttribute('data-animate', 'fade-up');
        el.setAttribute('data-animate-delay', i * 110);
      }
    });

    // Section titles + subtitles
    document.querySelectorAll('.section-title, .section-subtitle').forEach((el) => {
      if (!el.hasAttribute('data-animate')) {
        el.setAttribute('data-animate', 'fade-right');
      }
    });

    // About grid
    const aboutGrid = document.querySelector('.about-grid');
    if (aboutGrid) {
      const visual = aboutGrid.querySelector('.about-visual');
      if (visual && !visual.hasAttribute('data-animate')) visual.setAttribute('data-animate', 'fade-right');
      aboutGrid.querySelectorAll('.feature-item').forEach((el, i) => {
        if (!el.hasAttribute('data-animate')) {
          el.setAttribute('data-animate', 'fade-left');
          el.setAttribute('data-animate-delay', i * 90);
        }
      });
    }

    // Page header
    document.querySelectorAll('.page-header .page-title-wrap, .page-header .admin-actions').forEach((el, i) => {
      if (!el.hasAttribute('data-animate')) {
        el.setAttribute('data-animate', i === 0 ? 'fade-right' : 'fade-left');
      }
    });

    // Student cards
    document.querySelectorAll('.students-grid .student-card').forEach((el, i) => {
      if (!el.hasAttribute('data-animate')) {
        el.setAttribute('data-animate', 'zoom-in');
        el.setAttribute('data-animate-delay', (i % 8) * 60);
      }
    });

    // Table rows (subtle fade-up)
    document.querySelectorAll('.table-wrapper tbody tr').forEach((el, i) => {
      if (!el.hasAttribute('data-animate')) {
        el.setAttribute('data-animate', 'fade-up');
        el.setAttribute('data-animate-delay', Math.min(i, 12) * 40);
      }
    });

    // AI page chunks
    const aiSidebar = document.querySelector('.ai-sidebar, .grading-sidebar');
    if (aiSidebar && !aiSidebar.hasAttribute('data-animate')) aiSidebar.setAttribute('data-animate', 'fade-right');
    const aiResults = document.querySelector('.ai-results, .grading-results');
    if (aiResults && !aiResults.hasAttribute('data-animate')) aiResults.setAttribute('data-animate', 'fade-left');

    // Login card
    const loginCard = document.querySelector('.login-card');
    if (loginCard && !loginCard.hasAttribute('data-animate')) loginCard.setAttribute('data-animate', 'zoom-in');
  }

  /* ---------- 4. Re-observe newly added items ---------- */
  function watchDynamicContent() {
    let timer = null;
    const mo = new MutationObserver(() => {
      clearTimeout(timer);
      timer = setTimeout(() => {
        // tag any new students/table rows added by JS
        document.querySelectorAll('.students-grid .student-card:not([data-animate])').forEach((el, i) => {
          el.setAttribute('data-animate', 'zoom-in');
          el.setAttribute('data-animate-delay', (i % 8) * 50);
        });
        document.querySelectorAll('.table-wrapper tbody tr:not([data-animate])').forEach((el, i) => {
          el.setAttribute('data-animate', 'fade-up');
          el.setAttribute('data-animate-delay', Math.min(i, 12) * 35);
        });
        // run reveal again
        setupScrollReveal();
      }, 80);
    });
    mo.observe(document.body, { childList: true, subtree: true });
  }

  /* ---------- 5. Boot ---------- */
  function boot() {
    createParticles(22);
    autoTagElements();
    setupScrollReveal();
    watchDynamicContent();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot);
  } else {
    boot();
  }
})();
