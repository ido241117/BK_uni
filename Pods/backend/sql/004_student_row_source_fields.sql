-- Preserve per-row group metadata when myBK returns conflicting values.
ALTER TABLE pods_student.progress_row ADD COLUMN IF NOT EXISTS source_group_name text;
ALTER TABLE pods_student.progress_row ADD COLUMN IF NOT EXISTS source_group_type text;
ALTER TABLE pods_student.progress_row ADD COLUMN IF NOT EXISTS source_priority jsonb
  CHECK(source_priority IS NULL OR jsonb_typeof(source_priority) IN ('string','number','boolean','null'));
ALTER TABLE pods_student.schedule_course_candidate ADD COLUMN IF NOT EXISTS source_course_name text;
ALTER TABLE pods_student.schedule_course_candidate ADD COLUMN IF NOT EXISTS source_credits jsonb
  CHECK(source_credits IS NULL OR jsonb_typeof(source_credits) IN ('string','number','boolean','null'));

CREATE TABLE IF NOT EXISTS pods_student.sync_issue (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  sync_id uuid NOT NULL,
  owner_id uuid NOT NULL,
  source text NOT NULL CHECK(source IN ('student_info','progress','grades','schedule')),
  issue_code text NOT NULL,
  source_row_index integer CHECK(source_row_index IS NULL OR source_row_index >= 0),
  source_group_id text,
  course_code text,
  FOREIGN KEY(sync_id,owner_id) REFERENCES pods_student.sync_batch(id,owner_id) ON DELETE CASCADE
);
DROP TRIGGER IF EXISTS guard_snapshot_rows ON pods_student.sync_issue;
CREATE TRIGGER guard_snapshot_rows BEFORE INSERT OR UPDATE OR DELETE ON pods_student.sync_issue
FOR EACH ROW EXECUTE FUNCTION pods_student.guard_snapshot_rows();
