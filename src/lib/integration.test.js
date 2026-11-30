import { describe, it, expect } from 'vitest';
import fs from 'node:fs';
import path from 'node:path';
import { CONFIG } from './config';
import { detectVoiceActivity } from './audio';

describe('L3 configuration & integration checks', () => {
  it('defaults L1 and L2 URLs to local proxies', () => {
    expect(CONFIG.L1_URL).toBe('/api/l1');
    expect(CONFIG.L2_URL).toBe('/api/l2');
    expect(CONFIG.DEFAULT_LANG).toBe('en');
  });

  it('detectVoiceActivity detects silence vs speech RMS energy', () => {
    const silence = new Float32Array(128).fill(0);
    const speech = new Float32Array(128).fill(0.2);
    expect(detectVoiceActivity(silence, 0.015)).toBe(false);
    expect(detectVoiceActivity(speech, 0.015)).toBe(true);
  });

  it('docker-compose and startup scripts point to existing service directories', () => {
    const root = path.resolve(import.meta.dirname, '../..');
    const compose = fs.readFileSync(path.join(root, 'docker-compose.yml'), 'utf8');
    const startPs1 = fs.readFileSync(path.join(root, 'start.ps1'), 'utf8');
    const startSh = fs.readFileSync(path.join(root, 'start.sh'), 'utf8');

    expect(compose).not.toContain('context: ./L3');
    expect(compose).toContain('context: ./L1');
    expect(compose).toContain('context: ./L2/app');
    expect(compose).toContain('context: .');

    expect(startPs1).not.toContain('$Root\\L3');
    expect(startSh).not.toContain('$ROOT_DIR/L3');
  });
});
