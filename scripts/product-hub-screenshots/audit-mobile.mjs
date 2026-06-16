/**
 * Mobile viewport UI audit (390×844).
 * Usage: node audit-mobile.mjs
 */
process.env.IVAP_VIEWPORT_WIDTH = process.env.IVAP_VIEWPORT_WIDTH || '390';
process.env.IVAP_VIEWPORT_HEIGHT = process.env.IVAP_VIEWPORT_HEIGHT || '844';

await import('./ui-audit.mjs');
