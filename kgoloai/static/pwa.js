// --- Service worker registration ---
if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/service-worker.js').catch((err) => {
      console.warn('Service worker registration failed:', err);
    });
  });
}

// --- Install prompt handling ---
window.kgoloaiInstall = { deferred: null };

window.addEventListener('beforeinstallprompt', (e) => {
  e.preventDefault();
  window.kgoloaiInstall.deferred = e;
});

window.addEventListener('appinstalled', () => {
  localStorage.setItem('kgoloai_installed', '1');
  hideInstallBanner();
});

function isStandalone() {
  return (
    window.matchMedia('(display-mode: standalone)').matches ||
    window.navigator.standalone === true
  );
}

function isIos() {
  return /iphone|ipad|ipod/i.test(window.navigator.userAgent) && !window.MSStream;
}

function hideInstallBanner() {
  const banner = document.getElementById('installBanner');
  if (banner) banner.classList.remove('show');
}

function createInstallBanner(iosMode) {
  let banner = document.getElementById('installBanner');
  if (banner) return banner;

  banner = document.createElement('div');
  banner.id = 'installBanner';
  banner.className = 'install-banner';

  const instructions = iosMode
    ? '<span>Tap the Share icon, then "Add to Home Screen" for quick, secure access.</span>'
    : '<span>Add to your home screen for quick, secure access.</span>';

  banner.innerHTML = `
    <div class="install-banner-content">
      <img src="/static/icons/icon-96.png" alt="KgoloAI" class="install-banner-icon">
      <div class="install-banner-text">
        <strong>Install KgoloAI</strong>
        ${instructions}
      </div>
    </div>
    <div class="install-banner-actions">
      <button id="installBtnDismiss" class="install-btn-secondary">Not now</button>
      ${iosMode ? '' : '<button id="installBtnConfirm" class="install-btn-primary">Install</button>'}
    </div>
  `;
  document.body.appendChild(banner);

  document.getElementById('installBtnDismiss').addEventListener('click', () => {
    localStorage.setItem('kgoloai_install_dismissed', Date.now().toString());
    hideInstallBanner();
  });

  const confirmBtn = document.getElementById('installBtnConfirm');
  if (confirmBtn) {
    confirmBtn.addEventListener('click', async () => {
      hideInstallBanner();
      const evt = window.kgoloaiInstall.deferred;
      if (!evt) return;
      evt.prompt();
      const { outcome } = await evt.userChoice;
      if (outcome === 'accepted') {
        localStorage.setItem('kgoloai_installed', '1');
      }
      window.kgoloaiInstall.deferred = null;
    });
  }

  return banner;
}

// Call this once the user has finished their core task
// (uploaded a file and seen their insights).
window.maybeShowInstallPrompt = function () {
  if (isStandalone()) return;
  if (localStorage.getItem('kgoloai_installed')) return;

  const dismissedAt = localStorage.getItem('kgoloai_install_dismissed');
  if (dismissedAt && Date.now() - parseInt(dismissedAt, 10) < 1000 * 60 * 60 * 24 * 3) {
    return; // dismissed recently, don't nag
  }

  const iosMode = isIos();
  if (!iosMode && !window.kgoloaiInstall.deferred) {
    return; // browser hasn't offered a native install yet
  }

  const banner = createInstallBanner(iosMode);
  requestAnimationFrame(() => banner.classList.add('show'));
};
