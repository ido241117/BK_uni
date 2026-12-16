BEGIN;

CREATE TABLE IF NOT EXISTS bk_uni.student_planner_settings (
  id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  user_id    uuid NOT NULL UNIQUE,
  settings   jsonb NOT NULL,
  CONSTRAINT "CHK_student_planner_settings_object" CHECK (jsonb_typeof(settings) = 'object'),
  CONSTRAINT "FK_student_planner_settings_user" FOREIGN KEY (user_id)
    REFERENCES bk_uni.users (id) ON DELETE CASCADE
);

COMMIT;
