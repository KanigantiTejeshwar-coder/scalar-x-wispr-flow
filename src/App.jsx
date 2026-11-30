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
import { CONFIG, checkKey } from './lib/config';

const PHASE = { IDLE: 'idle', LISTENING: 'listening', TRANSCRIBING: 'transcribing', THINKING: 'thinking', CONFIRMING: 'confirming', SPEAKING: 'speaking' };

export default function App() {
  const [phase, setPhase] = useState(PHASE.IDLE);
  const [finalTranscript, setFinalTranscript] = useState('');
  const [interimTranscript, setInterimTranscript] = useState('');
  const [reply, setReply] = useState('');
  const [ledger, setLedger] = useState([]);
  const [lowBandwidth, setLowBandwidth] = useState(CONFIG.LOW_BW_DEFAULT);
  const [confirmData, setConfirmData] = useState(null);
  const [isOnline, setIsOnline] = useState(navigator.onLine);
  const browserSTTStopRef = useRef(null);

  const addToLedger = useCallback((entry) => {
    if (entry) setLedger(prev => [...prev, entry]);
  }, []);

  const { speak, cancel } = useTTS();

  const { process: processLLM, loading: llmLoading } = useLLM({
    onReply: useCallback(async (data) => {
      setReply(data.reply);
      addToLedger(data.ledger_entry);
      // Check if confirmation needed
      if (data.action?.requiresConfirmation) {
        setPhase(PHASE.CONFIRMING);
        setConfirmData(data);
        if (!lowBandwidth) await speak(`Confirm: ${data.action.description}?`);
      } else {
        setPhase(PHASE.SPEAKING);
        if (!lowBandwidth) await speak(data.reply);
        setPhase(PHASE.IDLE);
      }
    }, [speak, lowBandwidth, addToLedger]),
  });

  const { transcript, setTranscript, loading: sttLoading, error: sttError, usingFallback, transcribeAudio, startBrowserSTT } = useSTT({
    onTranscript: useCallback(async (text) => {
      setFinalTranscript(text);
      setPhase(PHASE.THINKING);
      await processLLM(text, ledger.slice(-5));
    }, [processLLM, ledger]),
    lowBandwidth,
  });

  const { startCapture, stopCapture, isRecording } = useAudioCapture();
  const stopVADRef = useRef(null);

  const handleSpeechEnd = useCallback(async () => {
    if (phase !== PHASE.LISTENING) return;
    stopVADRef.current?.();
    browserSTTStopRef.current?.();
    setPhase(PHASE.TRANSCRIBING);
    const wavBlob = await stopCapture();
    const fallbackText = (finalTranscript || interimTranscript).trim();
    if (wavBlob && !lowBandwidth) {
      const text = await transcribeAudio(wavBlob);
      if (!text) {
        // L1 failed — fall back to browser SpeechRecognition result if available
        if (fallbackText) {
          setFinalTranscript(fallbackText);
          setInterimTranscript('');
          setPhase(PHASE.THINKING);
          await processLLM(fallbackText, ledger.slice(-5));
        } else {
          setPhase(PHASE.IDLE);
        }
      }
    } else if (fallbackText) {
      setFinalTranscript(fallbackText);
      setInterimTranscript('');
      setPhase(PHASE.THINKING);
      await processLLM(fallbackText, ledger.slice(-5));
    } else {
      setPhase(PHASE.IDLE);
    }
  }, [phase, stopCapture, transcribeAudio, lowBandwidth, finalTranscript, interimTranscript, processLLM, ledger]);

  const { start: startVAD, stop: stopVAD } = useVAD({
    onSpeechStart: useCallback(() => {}, []),
    onSpeechEnd: handleSpeechEnd,
  });
  stopVADRef.current = stopVAD;

  const toggleMic = useCallback(async () => {
    if (phase !== PHASE.IDLE) {
      // Force stop
      stopVAD();
      await stopCapture();
      browserSTTStopRef.current?.();
      setPhase(PHASE.IDLE);
      return;
    }
    setFinalTranscript('');
    setInterimTranscript('');
    setReply('');
    try {
      setPhase(PHASE.LISTENING);
      if (lowBandwidth) {
        // Use browser STT only
        const stop = startBrowserSTT((text, isFinal) => {
          if (isFinal) {
            setFinalTranscript(text);
            setInterimTranscript('');
            setPhase(PHASE.THINKING);
            processLLM(text, ledger.slice(-5));
          } else {
            setInterimTranscript(text);
          }
        });
        browserSTTStopRef.current = stop;
      } else {
        const stream = await startCapture();
        startVAD(stream);
        // Also run browser STT in parallel as fallback source
        const stop = startBrowserSTT((text, isFinal) => {
          if (isFinal) setFinalTranscript(text);
          else setInterimTranscript(text);
        });
        browserSTTStopRef.current = stop;
      }
    } catch (err) {
      console.error(err);
      setPhase(PHASE.IDLE);
    }
  }, [phase, lowBandwidth, startCapture, startVAD, stopCapture, stopVAD, startBrowserSTT, processLLM, ledger]);

  const handleTyped = useCallback(async (text) => {
    setFinalTranscript(text);
    setPhase(PHASE.THINKING);
    await processLLM(text, ledger.slice(-5));
  }, [processLLM, ledger]);

  const handleConfirm = useCallback(async (yes) => {
    setPhase(PHASE.IDLE);
    setConfirmData(null);
    if (yes) {
      const msg = 'Confirmed! Done.';
      setReply(msg);
      if (!lowBandwidth) await speak(msg);
    } else {
      const msg = 'Cancelled.';
      setReply(msg);
      if (!lowBandwidth) await speak(msg);
    }
  }, [speak, lowBandwidth]);

  const { queueLength, syncing } = useOfflineQueue({
    onSync: async (item) => {
      if (item.type === 'process') await processLLM(item.text, []);
    }
  });

  useEffect(() => {
    const on = () => setIsOnline(true);
    const off = () => setIsOnline(false);
    window.addEventListener('online', on);
    window.addEventListener('offline', off);
    return () => { window.removeEventListener('online', on); window.removeEventListener('offline', off); };
  }, []);

  const keyFeatures = [
    { name: 'VITE_L1_URL', missing: !checkKey('VITE_L1_URL'), hint: 'Key not set — using browser SpeechRecognition fallback' },
    { name: 'VITE_L2_URL', missing: !checkKey('VITE_L2_URL'), hint: 'Key not set — using local proxy / offline echo mode' },
  ];

  const phaseLabel = {
    [PHASE.IDLE]: 'Tap to speak',
    [PHASE.LISTENING]: '🎙️ Listening…',
    [PHASE.TRANSCRIBING]: '✍️ Transcribing…',
    [PHASE.THINKING]: '🧠 Thinking…',
    [PHASE.CONFIRMING]: '❓ Confirm?',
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
          {!isOnline && <span style={{ fontSize: 11, background: 'rgba(255,68,102,0.2)', color: '#ff4466', padding: '3px 8px', borderRadius: 6 }}>Offline</span>}
          {queueLength > 0 && <span style={{ fontSize: 11, background: 'rgba(255,160,0,0.2)', color: '#ffaa00', padding: '3px 8px', borderRadius: 6 }}>{syncing ? 'Syncing…' : `${queueLength} queued`}</span>}
        </div>
      </div>

      <KeyBanner features={keyFeatures} />
      <BandwidthBanner lowBandwidth={lowBandwidth} onToggle={() => setLowBandwidth(p => !p)} />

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
            question={confirmData ? `Confirm: "${confirmData.action?.description || reply}"?` : ''}
            onYes={() => handleConfirm(true)}
            onNo={() => handleConfirm(false)}
          />

          {sttError && (
            <div style={{ color: '#ff9966', fontSize: 12, marginBottom: 8 }}>⚠️ {sttError}</div>
          )}

          <TypedFallback onSubmit={handleTyped} disabled={phase !== PHASE.IDLE} />
        </div>
      </div>

      <Ledger entries={ledger} />

      <style>{`
        * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
        input::placeholder { color: #555; }
        @keyframes fadeIn { from { opacity: 0; transform: translateY(8px); } to { opacity: 1; transform: translateY(0); } }
      `}</style>
    </div>
  );
}
