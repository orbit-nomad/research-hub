'use strict';

const isNativeHost = new URLSearchParams(location.search).get('embedded') === '1';
if ('serviceWorker' in navigator && !isNativeHost) {
  navigator.serviceWorker.register('/sw.js', { updateViaCache: 'none' }).catch((error) => {
    console.warn('Research Hub offline page unavailable', error);
  });
}
