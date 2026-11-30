import { useState, useCallback } from 'react';
import { CONFIG } from '../lib/config';
import { enqueue } from '../lib/offlineQueue';

export function useLLM({ onReply }) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const process = useCallback(async (text, history = []) => {
    if (!text?.trim()) return;
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(`${CONFIG.L2_URL}/process`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text, history })
      });
      if (!res.ok) throw new Error(`L2 error: ${res.status}`);
      const data = await res.json();
      onReply?.(data);
      return data;
    } catch (err) {
      setError('L2 unreachable');
      if (!navigator.onLine) {
        await enqueue({ type: 'process', text, timestamp: new Date().toISOString() });
      }
      // Echo fallback (also triggers confirmation for financial entries)
      const isExpense = /\b(spent|paid|bought|expense|cost|\$|₹)\b/i.test(text);
      const replyText = `[Offline] Logged: "${text}"`;
      const fallback = {
        reply: replyText,
        action: isExpense ? { requiresConfirmation: true, description: text } : null,
        ledger_entry: { timestamp: new Date().toISOString(), input: text, output: replyText },
        mode: 'offline'
      };
      onReply?.(fallback);
      return fallback;
    } finally {
      setLoading(false);
    }
  }, [onReply]);

  return { process, loading, error };
}
