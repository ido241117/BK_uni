import { MigrationInterface, QueryRunner } from 'typeorm';

/**
 * Database là nguồn duy nhất cho dữ liệu sinh viên (30/11).
 *
 * Trước đây phần sinh viên khai trên web nằm ké trong JSON bản chụp file myBK (`student_progress_imports.data.web`),
 * nên chưa nhập file thì không lưu được gì, và bộ giải đọc điểm, cờ đạt thẳng từ file. Migration này:
 * - `student_courses`: thêm `note`, `counted_group_id` / `counted_as_required` (khối sinh viên chọn để tính môn),
 *   `score`, `letter_grade`, `passed_before` (đã từng đạt: học cải thiện).
 * - `student_profiles.current_semester`: học kỳ hiện tại sinh viên khai.
 * - Bảng `student_planner_settings`: trạng thái trang Gợi ý (mỗi tài khoản một dòng).
 * - Chuyển dữ liệu cũ từ `data.web` và từ điểm trong file sang các chỗ trên, rồi bỏ `data.web`. Bỏ cả các dòng
 *   `format = 'web'` (dòng giả "chưa có file" của bản sửa tạm trước đó).
 * `student_progress_imports` từ đây chỉ là bản chụp file của lần nhập gần nhất.
 */
export class StudentDataOutOfProgressJson1795800000000 implements MigrationInterface {
  name = 'StudentDataOutOfProgressJson1795800000000';

  public async up(queryRunner: QueryRunner): Promise<void> {
    const t = (name: string) => this.table(queryRunner, name);
    const sc = t('student_courses');
    const imports = t('student_progress_imports');

    await queryRunner.query(`
      ALTER TABLE ${sc}
        ADD COLUMN "note" text,
        ADD COLUMN "counted_group_id" uuid,
        ADD COLUMN "counted_as_required" boolean NOT NULL DEFAULT false,
        ADD COLUMN "score" character varying(10),
        ADD COLUMN "letter_grade" character varying(5),
        ADD COLUMN "passed_before" boolean NOT NULL DEFAULT false,
        ADD CONSTRAINT "FK_student_course_counted_group" FOREIGN KEY ("counted_group_id")
          REFERENCES ${t('course_groups')}("id") ON DELETE SET NULL,
        ADD CONSTRAINT "CHK_student_course_one_block" CHECK (NOT ("counted_as_required" AND "counted_group_id" IS NOT NULL))
    `);
    await queryRunner.query(`CREATE INDEX "IDX_student_course_counted_group" ON ${sc} ("counted_group_id")`);
    await queryRunner.query(`
      ALTER TABLE ${t('student_profiles')}
        ADD COLUMN "current_semester" character varying(3),
        ADD CONSTRAINT "CHK_student_profile_current_semester"
          CHECK ("current_semester" IS NULL OR "current_semester" ~ '^[0-9]{2}[123]$')
    `);
    await queryRunner.query(`
      CREATE TABLE ${t('student_planner_settings')} (
        "id" uuid NOT NULL DEFAULT gen_random_uuid(),
        "created_at" TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now(),
        "updated_at" TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now(),
        "updated_by" uuid,
        "user_id" uuid NOT NULL,
        "settings" jsonb NOT NULL,
        CONSTRAINT "PK_student_planner_settings" PRIMARY KEY ("id"),
        CONSTRAINT "UQ_student_planner_settings_user" UNIQUE ("user_id"),
        CONSTRAINT "CHK_student_planner_settings_object" CHECK (jsonb_typeof("settings") = 'object'),
        CONSTRAINT "FK_student_planner_settings_user" FOREIGN KEY ("user_id")
          REFERENCES ${t('users')}("id") ON DELETE CASCADE
      )
    `);

    /* ----------------------------- Chuyển dữ liệu cũ ----------------------------- */
    const SEMESTER = `'^[0-9]{2}[123]$'`;
    // Học kỳ hiện tại → hồ sơ (chưa có hồ sơ thì tạo).
    await queryRunner.query(`
      UPDATE ${t('student_profiles')} p SET "current_semester" = i."data"->'web'->>'current_semester'
      FROM ${imports} i
      WHERE i."user_id" = p."user_id" AND (i."data"->'web'->>'current_semester') ~ ${SEMESTER}
    `);
    await queryRunner.query(`
      INSERT INTO ${t('student_profiles')} ("user_id", "current_semester")
      SELECT i."user_id", i."data"->'web'->>'current_semester' FROM ${imports} i
      WHERE (i."data"->'web'->>'current_semester') ~ ${SEMESTER}
        AND NOT EXISTS (SELECT 1 FROM ${t('student_profiles')} p WHERE p."user_id" = i."user_id")
    `);
    // Cài đặt trang Gợi ý → bảng riêng.
    await queryRunner.query(`
      INSERT INTO ${t('student_planner_settings')} ("user_id", "settings")
      SELECT "user_id", "data"->'web'->'planner' FROM ${imports}
      WHERE jsonb_typeof("data"->'web'->'planner') = 'object'
    `);
    // Điểm, điểm chữ, cờ đạt từ file → các dòng student_courses đã có (lần nhập đã tạo dòng cho mọi môn của file).
    await queryRunner.query(`
      WITH file_rows AS (
        SELECT i."user_id", c->>'code' AS code,
          NULLIF(btrim(c->>'score'), '') AS score, NULLIF(btrim(c->>'letter'), '') AS letter,
          COALESCE(c->>'passed' = 'true', false) AS passed
        FROM ${imports} i
        CROSS JOIN LATERAL jsonb_array_elements(
          CASE WHEN jsonb_typeof(i."data"->'blocks') = 'array' THEN i."data"->'blocks' ELSE '[]'::jsonb END) b
        CROSS JOIN LATERAL jsonb_array_elements(
          CASE WHEN jsonb_typeof(b->'courses') = 'array' THEN b->'courses' ELSE '[]'::jsonb END) c
        WHERE i."format" <> 'web'
      ), agg AS (
        SELECT "user_id", code, max(score) AS score, max(letter) AS letter, bool_or(passed) AS passed
        FROM file_rows GROUP BY "user_id", code
      )
      UPDATE ${sc} s SET "score" = left(agg.score, 10), "letter_grade" = left(agg.letter, 5), "passed_before" = agg.passed
      FROM agg JOIN ${t('courses')} co ON co."code" = agg.code
      WHERE s."user_id" = agg."user_id" AND s."course_id" = co."id"
    `);
    // Ghi chú theo mã môn → cột note (dòng Giáo dục thể chất CCGDTC của file = PE1003 trên web).
    await queryRunner.query(`
      INSERT INTO ${sc} ("user_id", "course_id", "status", "note")
      SELECT DISTINCT ON (i."user_id", co."id") i."user_id", co."id", 'not-started', btrim(n.value)
      FROM ${imports} i
      CROSS JOIN LATERAL jsonb_each_text(
        CASE WHEN jsonb_typeof(i."data"->'web'->'notes') = 'object' THEN i."data"->'web'->'notes' ELSE '{}'::jsonb END) n
      JOIN ${t('courses')} co ON co."code" = CASE n.key WHEN 'CCGDTC' THEN 'PE1003' ELSE n.key END
      WHERE btrim(n.value) <> ''
      ORDER BY i."user_id", co."id", (n.key = 'CCGDTC')
      ON CONFLICT ("user_id", "course_id") DO UPDATE SET "note" = EXCLUDED."note"
    `);
    // Khối sinh viên chọn → counted_group_id / counted_as_required; khối không còn tồn tại thì bỏ.
    await queryRunner.query(`
      INSERT INTO ${sc} ("user_id", "course_id", "status", "counted_group_id", "counted_as_required")
      SELECT DISTINCT ON (i."user_id", co."id") i."user_id", co."id", 'not-started',
        CASE WHEN ch.value = 'required' THEN NULL ELSE g."id" END, ch.value = 'required'
      FROM ${imports} i
      CROSS JOIN LATERAL jsonb_each_text(
        CASE WHEN jsonb_typeof(i."data"->'web'->'block_choices') = 'object'
          THEN i."data"->'web'->'block_choices' ELSE '{}'::jsonb END) ch
      JOIN ${t('courses')} co ON co."code" = ch.key
      LEFT JOIN ${t('course_groups')} g ON g."id"::text = lower(ch.value)
      WHERE ch.value = 'required' OR g."id" IS NOT NULL
      ON CONFLICT ("user_id", "course_id") DO UPDATE
        SET "counted_group_id" = EXCLUDED."counted_group_id", "counted_as_required" = EXCLUDED."counted_as_required"
    `);
    await queryRunner.query(`UPDATE ${imports} SET "data" = "data" - 'web' WHERE "data" ? 'web'`);
    await queryRunner.query(`DELETE FROM ${imports} WHERE "format" = 'web'`);
  }

  /** Trả dữ liệu về `data.web` của bản chụp file (chỉ tài khoản có bản chụp), rồi bỏ cấu trúc mới. */
  public async down(queryRunner: QueryRunner): Promise<void> {
    const t = (name: string) => this.table(queryRunner, name);
    const sc = t('student_courses');
    await queryRunner.query(`
      UPDATE ${t('student_progress_imports')} i SET "data" = i."data" || jsonb_build_object('web', jsonb_strip_nulls(jsonb_build_object(
        'current_semester', (SELECT p."current_semester" FROM ${t('student_profiles')} p WHERE p."user_id" = i."user_id"),
        'notes', (SELECT jsonb_object_agg(co."code", s."note") FROM ${sc} s JOIN ${t('courses')} co ON co."id" = s."course_id"
          WHERE s."user_id" = i."user_id" AND s."note" IS NOT NULL),
        'block_choices', (SELECT jsonb_object_agg(co."code",
            CASE WHEN s."counted_as_required" THEN 'required' ELSE s."counted_group_id"::text END)
          FROM ${sc} s JOIN ${t('courses')} co ON co."id" = s."course_id"
          WHERE s."user_id" = i."user_id" AND (s."counted_as_required" OR s."counted_group_id" IS NOT NULL)),
        'planner', (SELECT ps."settings" FROM ${t('student_planner_settings')} ps WHERE ps."user_id" = i."user_id")
      )))
    `);
    await queryRunner.query(`DROP TABLE ${t('student_planner_settings')}`);
    await queryRunner.query(`
      ALTER TABLE ${t('student_profiles')}
        DROP CONSTRAINT "CHK_student_profile_current_semester",
        DROP COLUMN "current_semester"
    `);
    await queryRunner.query(`DROP INDEX ${this.table(queryRunner, 'IDX_student_course_counted_group')}`);
    await queryRunner.query(`
      ALTER TABLE ${sc}
        DROP CONSTRAINT "CHK_student_course_one_block",
        DROP CONSTRAINT "FK_student_course_counted_group",
        DROP COLUMN "passed_before",
        DROP COLUMN "letter_grade",
        DROP COLUMN "score",
        DROP COLUMN "counted_as_required",
        DROP COLUMN "counted_group_id",
        DROP COLUMN "note"
    `);
  }

  private table(queryRunner: QueryRunner, name: string): string {
    const options = queryRunner.connection.options;
    const schema = 'schema' in options ? options.schema ?? 'public' : 'public';
    if (!/^[a-z_][a-z0-9_]{0,62}$/.test(schema)) throw new Error('Invalid database schema');
    return `"${schema}"."${name}"`;
  }
}
