import { useState, useEffect, useCallback } from 'react';
import { dequeueAll, removeItem, getQueueLength } from '../lib/offlineQueue';

export function useOfflineQueue({ onSync }) {
  const [queueLength, setQueueLength] = useState(0);
  const [syncing, setSyncing] = useState(false);

  const refresh = useCallback(async () => {
    setQueueLength(await getQueueLength());
  }, []);

  const syncNow = useCallback(async () => {
    if (!navigator.onLine) return;
    setSyncing(true);
    const items = await dequeueAll();
    for (const item of items) {
      try {
        await onSync?.(item);
        await removeItem(item.id);
      } catch { /* leave in queue */ }
    }
    await refresh();
    setSyncing(false);
  }, [onSync, refresh]);

  useEffect(() => {
    refresh();
    const handler = () => syncNow();
    window.addEventListener('online', handler);
    return () => window.removeEventListener('online', handler);
  }, [syncNow, refresh]);

  return { queueLength, syncing, syncNow, refresh };
}
