export const CONFIG = {
  L1_URL: import.meta.env.VITE_L1_URL || '/api/l1',
  L2_URL: import.meta.env.VITE_L2_URL || '/api/l2',
  L1_ENABLED: true, // proxy /api/l1 or explicit VITE_L1_URL
  L2_ENABLED: true, // proxy /api/l2 or explicit VITE_L2_URL
  LOW_BW_DEFAULT: import.meta.env.VITE_LOW_BANDWIDTH === 'true',
  DEFAULT_LANG: import.meta.env.VITE_DEFAULT_LANG || 'en',
  SESSION_STORAGE_KEY: 'l3_session_id',
  APP_VERSION: '1.0.0',
};

export function checkKey(name) {
  return !!import.meta.env[name];
}
