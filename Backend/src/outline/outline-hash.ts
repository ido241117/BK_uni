import { createHash } from 'crypto';

/**
 * Chuỗi giống hệt `value::jsonb::text` của Postgres: khóa object xếp theo độ dài byte rồi theo byte,
 * phân cách `", "` và `": "`. Nhờ vậy `content_hash` tính ở đây khớp `md5(content::text)` của dữ liệu đã chép
 * bằng SQL.
 */
export function jsonbText(value: unknown): string {
  if (value === null || typeof value !== 'object') return JSON.stringify(value) ?? 'null';
  if (Array.isArray(value)) return `[${value.map(item => jsonbText(item === undefined ? null : item)).join(', ')}]`;
  const keys = Object.keys(value)
    .filter(key => (value as Record<string, unknown>)[key] !== undefined)
    .map(key => ({ key, bytes: Buffer.from(key, 'utf8') }))
    .sort((a, b) => a.bytes.length - b.bytes.length || Buffer.compare(a.bytes, b.bytes));
  return `{${keys.map(({ key }) => `${JSON.stringify(key)}: ${jsonbText((value as Record<string, unknown>)[key])}`).join(', ')}}`;
}

/** `md5(content::text)` của Postgres. */
export const outlineHash = (content: unknown): string => createHash('md5').update(jsonbText(content), 'utf8').digest('hex');
