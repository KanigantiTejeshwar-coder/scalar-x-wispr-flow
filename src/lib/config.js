export const CONFIG = {
  L1_URL: import.meta.env.VITE_L1_URL || '/api/l1',
  L2_URL: import.meta.env.VITE_L2_URL || '/api/l2',
  L1_ENABLED: !!import.meta.env.VITE_L1_URL || true, // proxy always available in dev
  L2_ENABLED: !!import.meta.env.VITE_L2_URL || true,
  LOW_BW_DEFAULT: import.meta.env.VITE_LOW_BANDWIDTH === 'true',
  APP_VERSION: '1.0.0',
};

export function checkKey(name) {
  return !!import.meta.env[name];
}
