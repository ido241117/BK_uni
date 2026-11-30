import { Injectable } from '@nestjs/common';
import { DataSource, EntityManager } from 'typeorm';

const WRITE_CHUNK = 200;

/**
 * Đọc/ghi `course_outlines.content_rich` (đề cương có in đậm / in nghiêng, migration 1795900000000).
 *
 * Cột này không khai báo trong entity `CourseOutline`, vì khai báo thì TypeORM nhắc tới nó trong mọi câu
 * SELECT/INSERT và database chưa chạy migration (Supabase) sẽ lỗi. Ở đây kiểm cột có tồn tại (một lần mỗi tiến
 * trình; chạy migration xong phải khởi động lại backend); không có thì đọc trả `null`, ghi bỏ qua, và trang
 * Môn học dùng `content` (chữ thuần).
 */
@Injectable()
export class OutlineRichContent {
  private available: Promise<boolean> | null = null;

  constructor(private readonly dataSource: DataSource) {}

  /** Bảng `course_outlines` có cột `content_rich` không. */
  isAvailable(): Promise<boolean> {
    this.available ??= this.dataSource
      .query(
        `SELECT 1 FROM information_schema.columns
          WHERE table_schema = $1 AND table_name = 'course_outlines' AND column_name = 'content_rich'`,
        [this.schema()],
      )
      .then((rows: unknown[]) => rows.length > 0)
      .catch(error => {
        this.available = null; // Lỗi kết nối: lần sau kiểm lại, không nhớ kết quả sai.
        throw error;
      });
    return this.available;
  }

  /** Bản có định dạng của một đề cương; `null` khi chưa có cột hoặc chưa có dữ liệu. */
  async read(outlineId: string): Promise<object | null> {
    if (!(await this.isAvailable())) return null;
    const rows: { content_rich: object | null }[] = await this.dataSource.query(
      `SELECT content_rich FROM ${this.table()} WHERE id = $1`,
      [outlineId],
    );
    return rows[0]?.content_rich ?? null;
  }

  /**
   * Ghi bản có định dạng cho các đề cương (chỉ dòng có giá trị khác). Chạy trong transaction của lần nhập.
   * Trả số dòng đã đổi; 0 khi chưa có cột.
   */
  async write(manager: EntityManager, items: { id: string; rich: object | null }[]): Promise<number> {
    if (!items.length || !(await this.isAvailable())) return 0;
    let changed = 0;
    for (let start = 0; start < items.length; start += WRITE_CHUNK) {
      const part = items.slice(start, start + WRITE_CHUNK);
      const result: [unknown[], number] = await manager.query(
        `UPDATE ${this.table()} AS o SET content_rich = v.rich
           FROM jsonb_to_recordset($1::jsonb) AS v(id uuid, rich jsonb)
          WHERE o.id = v.id AND o.content_rich IS DISTINCT FROM v.rich`,
        [JSON.stringify(part)],
      );
      changed += result[1];
    }
    return changed;
  }

  private schema(): string {
    const options = this.dataSource.options;
    const schema = 'schema' in options ? options.schema ?? 'public' : 'public';
    if (!/^[a-z_][a-z0-9_]{0,62}$/.test(schema)) throw new Error('Invalid database schema');
    return schema;
  }

  private table(): string {
    return `"${this.schema()}"."course_outlines"`;
  }
}
