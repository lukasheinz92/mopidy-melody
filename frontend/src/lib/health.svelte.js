// Queue health from the server (/api/queue/health): which upcoming tracks were
// probed, and which failed (shown as a yellow "!" and skipped by the server).

import { getQueueHealth, retryQueueTrack } from './api.js';
import { rpc } from './rpc.js';
import { player } from './player.svelte.js';
import { toast } from './toast.svelte.js';
import { trackTitle } from './format.js';

export const health = $state({ version: -1, tracks: {} });

// tlids already announced, so a failure toasts once on each client.
const announced = new Set();
let timer;
let inflight = false;

async function refresh() {
  if (inflight) return;
  inflight = true;
  try {
    const data = await getQueueHealth();
    const first = health.version < 0;
    if (data.version !== health.version) {
      for (const [tlid, s] of Object.entries(data.tracks)) {
        if (s.state !== 'error' || announced.has(tlid)) continue;
        announced.add(tlid);
        if (first) continue;
        const tl = player.tracklist.find((t) => String(t.tlid) === tlid);
        const name = tl ? `“${trackTitle(tl.track)}”` : 'A track';
        toast(`${name} can't be played (${s.error}) and is skipped`, { error: true, timeout: 6000 });
      }
      health.version = data.version;
      health.tracks = data.tracks;
    }
  } catch {
    // Older server without the endpoint: no marks.
  } finally {
    inflight = false;
  }
  // Keep polling while probes run; they take a few seconds on YouTube.
  clearTimeout(timer);
  if (Object.values(health.tracks).some((s) => s.state === 'checking')) {
    timer = setTimeout(refresh, 2500);
  }
}

/** Refresh soon; events arrive in bursts. */
function soon(delay = 400) {
  clearTimeout(timer);
  timer = setTimeout(refresh, delay);
}

rpc.on('state:online', () => soon(0));
for (const ev of ['tracklist_changed', 'track_playback_started', 'playback_state_changed']) {
  rpc.on('event:' + ev, () => soon());
}
document.addEventListener('visibilitychange', () => {
  if (!document.hidden) soon(0);
});

/** { state: 'checking' | 'ok' | 'error', error } or undefined */
export const trackHealth = (tlid) => health.tracks[String(tlid)];

/** Forget a failure so the server probes the track again (and lets it play). */
export async function retryTrack(tlid) {
  announced.delete(String(tlid));
  delete health.tracks[String(tlid)];
  try {
    const data = await retryQueueTrack(tlid);
    health.version = data.version;
    health.tracks = data.tracks;
  } catch {
    // ignore: the next refresh shows the real state
  }
  soon(1500);
}
