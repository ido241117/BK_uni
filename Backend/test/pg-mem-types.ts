import type { IMemoryDb } from 'pg-mem';

/**
 * pg-mem không trả `pg_type`, nên khi `synchronize` TypeORM tạo lại enum dùng chung giữa hai bảng
 * (ví dụ `relation_type` ở `course_relations` và `course_outline_relations`) và lỗi "already exists".
 * Bỏ qua lần `CREATE TYPE` thứ hai cùng tên. Database thật không dùng `synchronize`.
 */
export function skipDuplicateTypes(db: IMemoryDb): void {
  const created = new Set<string>();
  db.public.interceptQueries(sql => {
    const name = /^\s*CREATE TYPE\s+(\S+)/i.exec(sql)?.[1];
    if (!name) return null;
    if (created.has(name)) return [];
    created.add(name);
    return null;
  });
}
