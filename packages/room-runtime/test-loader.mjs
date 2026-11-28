// Lets Node run the extensionless TS imports of room-runtime (no new dependency).
import { register } from 'node:module';
register('data:text/javascript,' + encodeURIComponent(`
export async function resolve(s, ctx, next) {
  try { return await next(s, ctx); } catch (e) {
    if ((s.startsWith('.') || s.startsWith('/')) && !/\.[cm]?[jt]s$/.test(s)) { try { return await next(s + '.ts', ctx); } catch { return next(s + '/index.ts', ctx); } }
    throw e;
  }
}
export async function load(u, ctx, next) {
  if (u.endsWith('.json')) return next(u, { ...ctx, importAttributes: { type: 'json' } });
  return next(u, ctx);
}`));
