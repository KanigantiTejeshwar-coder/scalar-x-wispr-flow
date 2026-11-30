import { useState, useCallback, useMemo } from 'react';
import { CONFIG } from '../lib/config';
import { enqueue } from '../lib/offlineQueue';

function getOrCreateSessionId() {
  try {
    const existing = window.localStorage?.getItem(CONFIG.SESSION_STORAGE_KEY);
    if (existing) return existing;
    const created = `s-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 7)}`;
    window.localStorage?.setItem(CONFIG.SESSION_STORAGE_KEY, created);
    return created;
  } catch {
    return 's-default';
  }
}

export function useLLM({ onReply }) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const sessionId = useMemo(() => getOrCreateSessionId(), []);

  const fetchLedger = useCallback(async () => {
    try {
      const res = await fetch(`${CONFIG.L2_URL}/ledger?session_id=${encodeURIComponent(sessionId)}&limit=50`);
      if (!res.ok) return null;
      return await res.json();
    } catch {
      return null;
    }
  }, [sessionId]);

  const process = useCallback(async (text, { language = 'en', confidence = 1.0 } = {}) => {
    if (!text?.trim()) return null;
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(`${CONFIG.L2_URL}/converse`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          session_id: sessionId,
          text,
          language,
          confidence,
        }),
      });
      if (!res.ok) throw new Error(`L2 error: ${res.status}`);
      const data = await res.json();
      const normalized = {
        reply: data.reply_text,
        language: data.language || language,
        actionType: data.action,
        needsConfirmation: Boolean(data.needs_confirmation),
        pendingReason: data.pending_reason || null,
        candidates: Array.isArray(data.candidates) ? data.candidates : [],
        ledgerSnapshot: Array.isArray(data.ledger_snapshot) ? data.ledger_snapshot : null,
        mode: 'online',
      };
      await onReply?.(normalized);
      return normalized;
    } catch (err) {
      setError('L2 unreachable');
      if (!navigator.onLine) {
        await enqueue({
          type: 'converse',
          session_id: sessionId,
          text,
          language,
          confidence,
          timestamp: new Date().toISOString(),
        });
      }
      const isExpense = /\b(spent|paid|bought|expense|cost|udhaar|credit|jama|\$|₹)\b/i.test(text);
      const replyText = `[Offline] Logged: "${text}"`;
      const fallback = {
        reply: replyText,
        language,
        actionType: isExpense ? 'credit_given' : 'query',
        needsConfirmation: isExpense,
        pendingReason: isExpense ? 'confirm_entry' : null,
        candidates: [],
        ledgerEntry: { timestamp: new Date().toISOString(), input: text, output: replyText },
        mode: 'offline',
      };
      await onReply?.(fallback);
      return fallback;
    } finally {
      setLoading(false);
    }
  }, [onReply, sessionId]);

  return { process, fetchLedger, sessionId, loading, error };
}
