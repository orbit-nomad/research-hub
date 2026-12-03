/* Research Hub API Client — Bearer Auth + Fetch/ReadableStream SSE + Polling Fallback */

export class ApiError extends Error {
  constructor(status, code, message, details = {}) {
    super(message || code || `HTTP ${status}`);
    this.name = 'ApiError';
    this.status = status;
    this.code = code || 'http_error';
    this.details = details || {};
  }
}

function authHeaders(extra = {}) {
  const headers = { ...extra };
  const token = window.RHStore && window.RHStore.get('accessToken');
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }
  return headers;
}

async function request(method, path, body) {
  const opts = {
    method,
    headers: authHeaders({ Accept: 'application/json' }),
  };
  if (body !== undefined) {
    opts.headers['Content-Type'] = 'application/json; charset=utf-8';
    opts.body = JSON.stringify(body);
  }
  const res = await fetch(path, opts);
  if (res.status === 204) return null;

  const ct = res.headers.get('content-type') || '';
  const data = ct.includes('application/json') ? await res.json().catch(() => null) : await res.text();

  if (!res.ok) {
    const errObj = data && typeof data === 'object' && data.error ? data.error : {};
    throw new ApiError(
      res.status,
      errObj.code || `http_${res.status}`,
      errObj.message || (typeof data === 'string' ? data : `Request failed (${res.status})`),
      errObj.details || {},
    );
  }
  return data;
}

export const api = {
  get: (path) => request('GET', path),
  post: (path, body = {}) => request('POST', path, body),
  patch: (path, body = {}) => request('PATCH', path, body),
  put: (path, body = {}) => request('PUT', path, body),
  del: (path) => request('DELETE', path),
  async getText(path) {
    const res = await fetch(path, { headers: authHeaders() });
    if (!res.ok) throw new ApiError(res.status, `http_${res.status}`, `HTTP ${res.status}`);
    return res.text();
  },
};

/**
 * Bearer-authenticated SSE client built on fetch() + ReadableStream
 * (avoids EventSource token-in-URL leak and falls back cleanly to polling).
 */
export function streamSSE(url, { onEvent, onError, pollUrl, signal } = {}) {
  const controller = new AbortController();
  const combinedSignal = signal || controller.signal;
  if (signal) {
    signal.addEventListener('abort', () => controller.abort(), { once: true });
  }

  let closed = false;
  let lastSeq = -1;
  let failCount = 0;

  async function runPolling() {
    if (!pollUrl || closed) return;
    while (!closed && !combinedSignal.aborted) {
      try {
        const sep = pollUrl.includes('?') ? '&' : '?';
        const data = await api.get(`${pollUrl}${sep}after_seq=${lastSeq}`);
        if (data && Array.isArray(data.chunks)) {
          for (const ch of data.chunks) {
            if (typeof ch.seq === 'number') lastSeq = Math.max(lastSeq, ch.seq);
            onEvent && onEvent('delta', ch);
          }
        }
        if (data && data.reset) {
          // The cursor fell outside the retained buffer: replace local state
          // with the authoritative snapshot and resume after next_seq.
          if (typeof data.next_seq === 'number') lastSeq = data.next_seq;
          onEvent && onEvent('reset', data);
        }
        const msg = data && (data.message || data.run || data);
        if (msg && ['done', 'error', 'cancelled', 'succeeded', 'failed', 'paused'].includes(msg.status)) {
          onEvent && onEvent(msg.status === 'error' ? 'error' : 'done', data);
          closed = true;
          return;
        }
      } catch (err) {
        onError && onError(err);
      }
      await new Promise((r) => setTimeout(r, 700));
    }
  }

  async function runStream() {
    while (!closed && !combinedSignal.aborted) {
      try {
        const sep = url.includes('?') ? '&' : '?';
        const fullUrl = lastSeq >= 0 ? `${url}${sep}after_seq=${lastSeq}` : url;
        const res = await fetch(fullUrl, {
          headers: authHeaders({ Accept: 'text/event-stream' }),
          signal: combinedSignal,
        });
        if (!res.ok || !res.body) {
          throw new ApiError(res.status, 'sse_failed', `SSE HTTP ${res.status}`);
        }
        failCount = 0;
        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buf = '';

        while (!closed) {
          const { done, value } = await reader.read();
          if (done) break;
          buf += decoder.decode(value, { stream: true });
          const frames = buf.split('\n\n');
          buf = frames.pop() || '';
          for (const frame of frames) {
            let evType = 'message';
            let dataLines = [];
            let idVal = null;
            for (const line of frame.split('\n')) {
              if (!line || line.startsWith(':')) continue;
              if (line.startsWith('event:')) evType = line.slice(6).trim();
              else if (line.startsWith('id:')) idVal = line.slice(3).trim();
              else if (line.startsWith('data:')) dataLines.push(line.slice(5).trimStart());
            }
            if (idVal !== null && /^\d+$/.test(idVal)) {
              lastSeq = Math.max(lastSeq, parseInt(idVal, 10));
            }
            if (dataLines.length) {
              const raw = dataLines.join('\n');
              let parsed = raw;
              try {
                parsed = JSON.parse(raw);
              } catch (_) {}
              if (parsed && typeof parsed.seq === 'number') {
                lastSeq = Math.max(lastSeq, parsed.seq);
              }
              onEvent && onEvent(evType, parsed);
              if (evType === 'reset') {
                // A reset is an authoritative snapshot after a pruned buffer.
                // Close only when that snapshot is terminal; otherwise keep
                // consuming live events that follow it.
                const entity = parsed && (parsed.message || parsed.run);
                if (entity && ['done', 'error', 'cancelled', 'succeeded', 'failed', 'paused'].includes(entity.status)) {
                  closed = true;
                  return;
                }
              }
              if (evType === 'done' || evType === 'error') {
                closed = true;
                return;
              }
            }
          }
        }
        if (closed) return;
      } catch (err) {
        if (combinedSignal.aborted || closed) return;
        failCount += 1;
        if (failCount >= 2 && pollUrl) {
          return runPolling();
        }
        if (failCount >= 3) {
          onError && onError(err);
          closed = true;
          return;
        }
        await new Promise((r) => setTimeout(r, 600 * failCount));
      }
    }
  }

  runStream();
  return () => {
    closed = true;
    controller.abort();
  };
}

export function formatRelativeTime(iso) {
  if (!iso) return '—';
  const ts = Date.parse(iso);
  if (Number.isNaN(ts)) return iso;
  const diff = Math.round((Date.now() - ts) / 1000);
  if (Math.abs(diff) < 45) return '刚刚';
  const mins = Math.round(diff / 60);
  if (Math.abs(mins) < 60) return mins > 0 ? `${mins} 分钟前` : `${-mins} 分钟后`;
  const hrs = Math.round(mins / 60);
  if (Math.abs(hrs) < 24) return hrs > 0 ? `${hrs} 小时前` : `${-hrs} 小时后`;
  const days = Math.round(hrs / 24);
  return days > 0 ? `${days} 天前` : `${-days} 天后`;
}

export function formatCountdown(seconds) {
  if (seconds === null || seconds === undefined) return 'TBD';
  if (seconds <= 0) return '已截止';
  const d = Math.floor(seconds / 86400);
  const h = Math.floor((seconds % 86400) / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  if (d >= 1) return `${d}d ${h}h`;
  if (h >= 1) return `${h}h ${m}m`;
  return `${Math.max(1, m)}m`;
}
