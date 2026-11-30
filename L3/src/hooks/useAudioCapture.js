import { useRef, useCallback, useState } from 'react';
import { resampleTo16kMono } from '../lib/audio';

export function useAudioCapture() {
  const mediaRecorderRef = useRef(null);
  const chunksRef = useRef([]);
  const streamRef = useRef(null);
  const [isRecording, setIsRecording] = useState(false);

  const startCapture = useCallback(async () => {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true, video: false });
    streamRef.current = stream;
    const recorder = new MediaRecorder(stream);
    chunksRef.current = [];
    recorder.ondataavailable = e => { if (e.data.size > 0) chunksRef.current.push(e.data); };
    recorder.start(100);
    mediaRecorderRef.current = recorder;
    setIsRecording(true);
    return stream;
  }, []);

  const stopCapture = useCallback(() => new Promise((resolve) => {
    const recorder = mediaRecorderRef.current;
    if (!recorder || recorder.state === 'inactive') { resolve(null); return; }
    recorder.onstop = async () => {
      const blob = new Blob(chunksRef.current, { type: 'audio/webm' });
      streamRef.current?.getTracks().forEach(t => t.stop());
      setIsRecording(false);
      // Decode and resample
      try {
        const arrayBuf = await blob.arrayBuffer();
        const ctx = new AudioContext();
        const audioBuf = await ctx.decodeAudioData(arrayBuf);
        await ctx.close();
        const wavBlob = await resampleTo16kMono(audioBuf);
        resolve(wavBlob);
      } catch {
        resolve(blob); // fallback: send raw
      }
    };
    recorder.stop();
  }), []);

  return { startCapture, stopCapture, isRecording };
}
