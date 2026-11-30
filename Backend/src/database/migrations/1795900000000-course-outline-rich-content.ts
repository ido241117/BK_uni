import { MigrationInterface, QueryRunner } from 'typeorm';

/**
 * Đề cương có định dạng (30/11): thêm `course_outlines.content_rich`, cùng cấu trúc với `content` nhưng văn bản giữ
 * in đậm / in nghiêng của myBK dưới dạng `**đậm**`, `*nghiêng*` (converter của Scraper sinh). `content` vẫn là chữ
 * thuần cho pipeline Python. `NULL` = chưa có bản định dạng, trang Môn học dùng `content`.
 *
 * Cột này cố ý KHÔNG khai báo trong entity `CourseOutline`: backend kiểm cột có tồn tại rồi mới đọc/ghi bằng SQL
 * riêng (`OutlineRichContent`), để database chưa chạy migration này (Supabase) vẫn chạy đúng.
 */
export class CourseOutlineRichContent1795900000000 implements MigrationInterface {
  name = 'CourseOutlineRichContent1795900000000';

  public async up(queryRunner: QueryRunner): Promise<void> {
    await queryRunner.query(`ALTER TABLE ${this.table(queryRunner)} ADD COLUMN "content_rich" jsonb`);
  }

  public async down(queryRunner: QueryRunner): Promise<void> {
    await queryRunner.query(`ALTER TABLE ${this.table(queryRunner)} DROP COLUMN "content_rich"`);
  }

  private table(queryRunner: QueryRunner): string {
    const options = queryRunner.connection.options;
    const schema = 'schema' in options ? options.schema ?? 'public' : 'public';
    if (!/^[a-z_][a-z0-9_]{0,62}$/.test(schema)) throw new Error('Invalid database schema');
    return `"${schema}"."course_outlines"`;
  }
}
