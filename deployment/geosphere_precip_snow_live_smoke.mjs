// Compatibility entry point for the current native precipitation/snow smoke.
process.env.TARGET_URL ||= 'https://building-climate-analyzer.streamlit.app/';
process.env.GEOSPHERE_SMOKE_REPORT ||= 'geosphere-precip-snow-live-smoke.json';
await import('./pr83_precip_snow_live_smoke.mjs');
