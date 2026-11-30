import React, { useState, useCallback, useRef, useEffect } from 'react';
import { MicButton } from './components/MicButton';
import { Transcript } from './components/Transcript';
import { ConfirmUI } from './components/ConfirmUI';
import { Ledger } from './components/Ledger';
import { TypedFallback } from './components/TypedFallback';
import { BandwidthBanner } from './components/BandwidthBanner';
import { KeyBanner } from './components/KeyBanner';
import { useAudioCapture } from './hooks/useAudioCapture';
import { useVAD } from './hooks/useVAD';
import { useSTT } from './hooks/useSTT';
import { useLLM } from './hooks/useLLM';
import { useTTS } from './hooks/useTTS';
import { useOfflineQueue } from './hooks/useOfflineQueue';
import { CONFIG } from './lib/config';

const PHASE = {
  IDLE: 'idle',
  LISTENING: 'listening',
  TRANSCRIBING: 'transcribing',
  THINKING: 'thinking',
  CONFIRMING: 'confirming',
  SPEAKING: 'speaking',
};

export default function App() {
  const [phase, setPhase] = useState(PHASE.IDLE);
  const [language, setLanguage] = useState(CONFIG.DEFAULT_LANG);
  const [finalTranscript, setFinalTranscript] = useState('');
  const [interimTranscript, setInterimTranscript] = useState('');
  const [reply, setReply] = useState('');
  const [ledger, setLedger] = useState([]);
  const [balances, setBalances] = useState([]);
  const [lowBandwidth, setLowBandwidth] = useState(CONFIG.LOW_BW_DEFAULT);
  const [confirmData, setConfirmData] = useState(null);
  const [isOnline, setIsOnline] = useState(navigator.onLine);
  const browserSTTStopRef = useRef(null);
  const latestTranscriptRef = useRef('');
  const fetchLedgerRef = useRef(null);

  const { speak } = useTTS();

  const { process: processLLM, fetchLedger } = useLLM({
    onReply: useCallback(async (data) => {
      setReply(data.reply);

      if (data.ledgerSnapshot) {
        setLedger(data.ledgerSnapshot);
        const latest = await fetchLedgerRef.current?.();
        if (latest?.balances) setBalances(latest.balances);
      } else if (data.ledgerEntry) {
        setLedger((prev) => [data.ledgerEntry, ...prev]);
      }

      if (data.needsConfirmation) {
        setPhase(PHASE.CONFIRMING);
        setConfirmData(data);
        if (!lowBandwidth) await speak(data.reply, data.language || language);
      } else {
        setConfirmData(null);
        setPhase(PHASE.SPEAKING);
        if (!lowBandwidth) await speak(data.reply, data.language || language);
        setPhase(PHASE.IDLE);
      }
    }, [speak, lowBandwidth, language]),
  });

  fetchLedgerRef.current = fetchLedger;

  useEffect(() => {
    let active = true;
    fetchLedger().then((data) => {
      if (!active || !data) return;
      if (Array.isArray(data.entries)) setLedger(data.entries);
      if (Array.isArray(data.balances)) setBalances(data.balances);
    });
    return () => { active = false; };
  }, [fetchLedger]);

  const { loading: sttLoading, error: sttError, usingFallback, transcribeAudio, startBrowserSTT } = useSTT({
    onTranscript: useCallback(async (text, confidence) => {
      setFinalTranscript(text);
      setPhase(PHASE.THINKING);
      await processLLM(text, { language, confidence });
    }, [processLLM, language]),
    lowBandwidth,
    language,
  });

  const { startCapture, stopCapture } = useAudioCapture();
  const stopVADRef = useRef(null);

  const handleSpeechEnd = useCallback(async () => {
    if (phase !== PHASE.LISTENING) return;
    stopVADRef.current?.();
    browserSTTStopRef.current?.();
    setPhase(PHASE.TRANSCRIBING);
    const wavBlob = await stopCapture();
    const fallbackText = latestTranscriptRef.current.trim();
    if (wavBlob && !lowBandwidth) {
      const text = await transcribeAudio(wavBlob);
      if (!text) {
        if (fallbackText) {
          setFinalTranscript(fallbackText);
          setInterimTranscript('');
          setPhase(PHASE.THINKING);
          await processLLM(fallbackText, { language, confidence: 0.9 });
        } else {
          setPhase(PHASE.IDLE);
        }
      }
    } else if (fallbackText) {
      setFinalTranscript(fallbackText);
      setInterimTranscript('');
      setPhase(PHASE.THINKING);
      await processLLM(fallbackText, { language, confidence: 0.9 });
    } else {
      setPhase(PHASE.IDLE);
    }
  }, [phase, stopCapture, transcribeAudio, lowBandwidth, processLLM, language]);

  const { start: startVAD, stop: stopVAD } = useVAD({
    onSpeechStart: useCallback(() => {}, []),
    onSpeechEnd: handleSpeechEnd,
  });
  stopVADRef.current = stopVAD;

  const toggleMic = useCallback(async () => {
    if (phase === PHASE.LISTENING) {
      await handleSpeechEnd();
      return;
    }
    if (phase !== PHASE.IDLE && phase !== PHASE.CONFIRMING) {
      stopVAD();
      await stopCapture();
      browserSTTStopRef.current?.();
      setPhase(PHASE.IDLE);
      return;
    }

    latestTranscriptRef.current = '';
    setFinalTranscript('');
    setInterimTranscript('');
    if (phase === PHASE.IDLE) setReply('');

    try {
      setPhase(PHASE.LISTENING);
      if (lowBandwidth) {
        const stop = startBrowserSTT((text, isFinal) => {
          latestTranscriptRef.current = text;
          if (isFinal) {
            setFinalTranscript(text);
            setInterimTranscript('');
            if (text.trim()) {
              setPhase(PHASE.THINKING);
              processLLM(text, { language, confidence: 0.9 });
            } else {
              setPhase(PHASE.IDLE);
            }
          } else {
            setInterimTranscript(text);
          }
        });
        browserSTTStopRef.current = stop;
      } else {
        const stream = await startCapture();
        startVAD(stream);
        const stop = startBrowserSTT((text, isFinal) => {
          if (text) latestTranscriptRef.current = text;
          if (isFinal) setFinalTranscript(text);
          else setInterimTranscript(text);
        });
        browserSTTStopRef.current = stop;
      }
    } catch (err) {
      console.error(err);
      setPhase(PHASE.IDLE);
    }
  }, [phase, handleSpeechEnd, lowBandwidth, startCapture, startVAD, stopCapture, stopVAD, startBrowserSTT, processLLM, language]);

  const handleTyped = useCallback(async (text) => {
    setFinalTranscript(text);
    setInterimTranscript('');
    setPhase(PHASE.THINKING);
    await processLLM(text, { language, confidence: 1.0 });
  }, [processLLM, language]);

  const handleConfirm = useCallback(async (choice) => {
    const isOfflineMode = confirmData?.mode === 'offline';
    if (isOfflineMode) {
      setPhase(PHASE.IDLE);
      setConfirmData(null);
      const msg = choice ? 'Confirmed! Saved locally.' : 'Cancelled.';
      setReply(msg);
      if (!lowBandwidth) await speak(msg, language);
      return;
    }

    let responseText;
    if (choice === true) {
      responseText = language === 'hi' ? 'haan' : 'yes';
    } else if (choice === false) {
      responseText = language === 'hi' ? 'nahi' : 'no';
    } else {
      responseText = String(choice);
    }

    setConfirmData(null);
    setPhase(PHASE.THINKING);
    await processLLM(responseText, { language, confidence: 1.0 });
  }, [confirmData, lowBandwidth, speak, language, processLLM]);

  const { queueLength, syncing } = useOfflineQueue({
    onSync: useCallback(async (item) => {
      if (item.type === 'converse' || item.type === 'process') {
        await processLLM(item.text, {
          language: item.language || language,
          confidence: item.confidence ?? 1.0,
        });
      }
    }, [processLLM, language]),
  });

  useEffect(() => {
    const on = () => setIsOnline(true);
    const off = () => setIsOnline(false);
    window.addEventListener('online', on);
    window.addEventListener('offline', off);
    return () => { window.removeEventListener('online', on); window.removeEventListener('offline', off); };
  }, []);

  // Proxy defaults (/api/l1, /api/l2) work out of the box without env keys
  const keyFeatures = [];

  const phaseLabel = {
    [PHASE.IDLE]: 'Tap to speak',
    [PHASE.LISTENING]: '🎙️ Listening…',
    [PHASE.TRANSCRIBING]: '✍️ Transcribing…',
    [PHASE.THINKING]: '🧠 Thinking…',
    [PHASE.CONFIRMING]: '❓ Confirm / Reply',
    [PHASE.SPEAKING]: '🔊 Speaking…',
  }[phase];

  return (
    <div style={{
      minHeight: '100dvh', background: '#0f0f1a', color: '#fff',
      fontFamily: '-apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif',
      display: 'flex', flexDirection: 'column', alignItems: 'center',
      padding: '24px 20px', maxWidth: 480, margin: '0 auto', boxSizing: 'border-box',
    }}>
      {/* Header */}
      <div style={{ width: '100%', display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 20 }}>
        <div>
          <span style={{ fontSize: 22, fontWeight: 700, letterSpacing: -0.5 }}>L3</span>
          <span style={{ fontSize: 13, color: '#666', marginLeft: 8 }}>Voice Ledger</span>
        </div>
        <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
          <button
            onClick={() => setLanguage((prev) => (prev === 'en' ? 'hi' : 'en'))}
            aria-label="Toggle language"
            style={{
              fontSize: 11, fontWeight: 600, background: 'rgba(68,102,255,0.2)',
              color: '#88aaff', border: '1px solid rgba(68,102,255,0.3)',
              padding: '3px 8px', borderRadius: 6, cursor: 'pointer',
            }}
          >
            {language === 'hi' ? 'HI / Hinglish' : 'EN'}
          </button>
          {!isOnline && <span style={{ fontSize: 11, background: 'rgba(255,68,102,0.2)', color: '#ff4466', padding: '3px 8px', borderRadius: 6 }}>Offline</span>}
          {queueLength > 0 && <span style={{ fontSize: 11, background: 'rgba(255,160,0,0.2)', color: '#ffaa00', padding: '3px 8px', borderRadius: 6 }}>{syncing ? 'Syncing…' : `${queueLength} queued`}</span>}
        </div>
      </div>

      <KeyBanner features={keyFeatures} />
      <BandwidthBanner lowBandwidth={lowBandwidth} onToggle={() => setLowBandwidth((p) => !p)} />

      {/* Mic + status */}
      <div style={{ flex: 1, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', width: '100%', gap: 24, paddingTop: 20 }}>
        <MicButton
          isRecording={phase === PHASE.LISTENING}
          onClick={toggleMic}
          disabled={phase === PHASE.TRANSCRIBING || phase === PHASE.THINKING}
        />
        <div style={{ color: '#888', fontSize: 15, letterSpacing: 0.3 }}>{phaseLabel}</div>

        <div style={{ width: '100%' }}>
          <Transcript
            text={finalTranscript}
            interim={interimTranscript}
            loading={sttLoading}
            usingFallback={usingFallback}
          />

          {reply && phase !== PHASE.CONFIRMING && (
            <div style={{
              background: 'rgba(68,102,255,0.1)', border: '1px solid rgba(68,102,255,0.3)',
              borderRadius: 12, padding: '12px 16px', marginBottom: 16,
            }}>
              <div style={{ color: '#88aaff', fontSize: 11, marginBottom: 4 }}>L3 says</div>
              <div style={{ color: '#fff', fontSize: 15, lineHeight: 1.5 }}>{reply}</div>
            </div>
          )}

          <ConfirmUI
            visible={phase === PHASE.CONFIRMING}
            question={confirmData ? confirmData.reply : ''}
            pendingReason={confirmData?.pendingReason}
            candidates={confirmData?.candidates || []}
            onYes={() => handleConfirm(true)}
            onNo={() => handleConfirm(false)}
            onSelect={(candidate) => handleConfirm(candidate)}
          />

          {sttError && (
            <div style={{ color: '#ff9966', fontSize: 12, marginBottom: 8 }}>⚠️ {sttError}</div>
          )}

          <TypedFallback
            onSubmit={handleTyped}
            disabled={phase !== PHASE.IDLE && phase !== PHASE.CONFIRMING}
          />
        </div>
      </div>

      <Ledger entries={ledger} balances={balances} />

      <style>{`
        * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
        input::placeholder { color: #555; }
        @keyframes fadeIn { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: translateY(0); } }
      `}</style>
    </div>
  );
}
