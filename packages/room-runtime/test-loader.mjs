// Lets Node run the extensionless TS imports of room-runtime (no new dependency).
import { register } from 'node:module';
register('data:text/javascript,' + encodeURIComponent(`
export async function resolve(s, ctx, next) {
  try { return await next(s, ctx); } catch (e) {
    if ((s.startsWith('.') || s.startsWith('/')) && !/\.[cm]?[jt]s$/.test(s)) return next(s + '.ts', ctx);
    throw e;
  }
}`));
