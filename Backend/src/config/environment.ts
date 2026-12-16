export function validateEnvironment(env: Record<string, unknown>): Record<string, unknown> {
  for (const key of ['DB_HOST', 'DB_USERNAME', 'DB_PASSWORD', 'DB_NAME', 'SOLVER_URL', 'SOLVER_TOKEN', 'JWT_ACCESS_SECRET', 'CORS_ORIGINS']) {
    if (typeof env[key] !== 'string' || !env[key].trim()) {
      throw new Error(`Missing required environment variable: ${key}`);
    }
  }
  if (env.DB_NAME !== 'bk_uni_3' || (env.DB_SCHEMA ?? 'bk_uni') !== 'bk_uni') {
    throw new Error('Expected DB_NAME=bk_uni_3 and DB_SCHEMA=bk_uni');
  }
  const solver = new URL(String(env.SOLVER_URL));
  if (!['http:', 'https:'].includes(solver.protocol) || solver.username || solver.password ||
      solver.pathname !== '/' || solver.search || solver.hash) throw new Error('SOLVER_URL must be an HTTP origin');
  if (!/^[A-Za-z0-9_-]{32,}$/.test(String(env.SOLVER_TOKEN))) throw new Error('Invalid SOLVER_TOKEN');
  if ((env.JWT_ACCESS_SECRET as string).length < 32) {
    throw new Error('JWT_ACCESS_SECRET must have at least 32 characters');
  }
  for (const [key, fallback, max] of [
    ['SOLVER_TIMEOUT_MS', 65000, 600000],
    ['PORT', 3210, 65535],
    ['DB_PORT', 5432, 65535],
    ['SESSION_TTL_SECONDS', 86400, 2592000],
  ] as const) {
    const value = Number(env[key] ?? fallback);
    if (!Number.isInteger(value) || value < 1 || value > max) {
      throw new Error(`${key} must be an integer between 1 and ${max}`);
    }
    env[key] = value;
  }
  const origins = (env.CORS_ORIGINS as string).split(',').map((origin) => origin.trim());
  if (origins.some((origin) => {
    try {
      const url = new URL(origin);
      return url.origin !== origin || !['http:', 'https:'].includes(url.protocol) ||
        (env.NODE_ENV === 'production' && url.protocol !== 'https:');
    } catch {
      return true;
    }
  })) throw new Error('CORS_ORIGINS must contain valid origins (HTTPS in production)');
  if (env.NODE_ENV && !['development', 'test', 'production'].includes(String(env.NODE_ENV))) {
    throw new Error('Invalid NODE_ENV');
  }
  return env;
}
