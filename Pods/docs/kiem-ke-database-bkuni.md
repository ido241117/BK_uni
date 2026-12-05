# Kiểm kê database BK_uni cho Pods

Schema: `bk_uni` · Bảng: 25 · Chỉ đọc metadata và đếm dòng.

> Số liệu là ảnh chụp tại thời điểm chạy, không chứa nội dung bản ghi.

## advisor_sessions

Số dòng: 18

| Cột | Kiểu | Có thể trống |
| --- | --- | --- |
| id | uuid | Không |
| created_at | timestamp with time zone | Không |
| updated_at | timestamp with time zone | Không |
| updated_by | uuid | Có |
| user_id | uuid | Không |
| title | character varying | Không |
| snapshot | jsonb | Có |
| snapshot_hash | character varying | Có |
| model | character varying | Không |

Liên kết:
- `user_id` → `bk_uni.users.id`

## advisor_steps

Số dòng: 301

| Cột | Kiểu | Có thể trống |
| --- | --- | --- |
| id | uuid | Không |
| created_at | timestamp with time zone | Không |
| updated_at | timestamp with time zone | Không |
| updated_by | uuid | Có |
| session_id | uuid | Không |
| turn | integer | Không |
| seq | integer | Không |
| role | character varying | Không |
| content | text | Có |
| reasoning | text | Có |
| tool_calls | jsonb | Có |
| tool_call_id | character varying | Có |
| tool_name | character varying | Có |
| tool_args | jsonb | Có |
| data | jsonb | Có |
| prompt_tokens | integer | Có |
| completion_tokens | integer | Có |
| cache_hit_tokens | integer | Có |
| duration_ms | integer | Có |

Liên kết:
- `session_id` → `bk_uni.advisor_sessions.id`

## audit_log

Số dòng: 29960

| Cột | Kiểu | Có thể trống |
| --- | --- | --- |
| id | bigint | Không |
| occurred_at | timestamp with time zone | Không |
| txid | bigint | Không |
| table_name | character varying | Không |
| operation | character varying | Không |
| row_id | uuid | Có |
| old_data | jsonb | Có |
| new_data | jsonb | Có |
| actor | uuid | Có |
| db_user | character varying | Không |
| application_name | character varying | Có |

## auth_sessions

Số dòng: 213

| Cột | Kiểu | Có thể trống |
| --- | --- | --- |
| id | uuid | Không |
| created_at | timestamp with time zone | Không |
| updated_at | timestamp with time zone | Không |
| updated_by | uuid | Có |
| user_id | uuid | Không |
| expires_at | timestamp with time zone | Không |

Liên kết:
- `user_id` → `bk_uni.users.id`

## course_categories

Số dòng: 1898

| Cột | Kiểu | Có thể trống |
| --- | --- | --- |
| id | uuid | Không |
| created_at | timestamp with time zone | Không |
| updated_at | timestamp with time zone | Không |
| updated_by | uuid | Có |
| curriculum_id | uuid | Không |
| name | character varying | Không |

Liên kết:
- `curriculum_id` → `bk_uni.curricula.id`

## course_category_members

Số dòng: 9060

| Cột | Kiểu | Có thể trống |
| --- | --- | --- |
| id | uuid | Không |
| created_at | timestamp with time zone | Không |
| updated_at | timestamp with time zone | Không |
| updated_by | uuid | Có |
| curriculum_id | uuid | Không |
| category_id | uuid | Không |
| course_id | uuid | Không |

Liên kết:
- `category_id` → `bk_uni.course_categories.id`
- `course_id` → `bk_uni.curriculum_courses.course_id`
- `curriculum_id` → `bk_uni.course_categories.curriculum_id`
- `curriculum_id` → `bk_uni.curriculum_courses.curriculum_id`

## course_group_members

Số dòng: 3552

| Cột | Kiểu | Có thể trống |
| --- | --- | --- |
| id | uuid | Không |
| created_at | timestamp with time zone | Không |
| updated_at | timestamp with time zone | Không |
| updated_by | uuid | Có |
| curriculum_id | uuid | Không |
| group_id | uuid | Không |
| course_id | uuid | Không |

Liên kết:
- `course_id` → `bk_uni.curriculum_courses.course_id`
- `curriculum_id` → `bk_uni.course_groups.curriculum_id`
- `curriculum_id` → `bk_uni.curriculum_courses.curriculum_id`
- `group_id` → `bk_uni.course_groups.id`

## course_groups

Số dòng: 584

| Cột | Kiểu | Có thể trống |
| --- | --- | --- |
| id | uuid | Không |
| created_at | timestamp with time zone | Không |
| updated_at | timestamp with time zone | Không |
| updated_by | uuid | Có |
| curriculum_id | uuid | Không |
| name | character varying | Không |
| kind | USER-DEFINED | Không |
| required_count | integer | Có |
| required_credits | integer | Có |
| pool_scope | character varying | Không |
| pool_course_credits | integer | Có |
| specialization_id | uuid | Có |
| parent_group_id | uuid | Có |
| recommended_year | integer | Có |
| recommended_term | integer | Có |

Liên kết:
- `curriculum_id` → `bk_uni.course_groups.curriculum_id`
- `curriculum_id` → `bk_uni.curricula.id`
- `curriculum_id` → `bk_uni.curriculum_specializations.curriculum_id`
- `parent_group_id` → `bk_uni.course_groups.id`
- `specialization_id` → `bk_uni.curriculum_specializations.id`

## course_opened_semesters

Số dòng: 27347

| Cột | Kiểu | Có thể trống |
| --- | --- | --- |
| id | uuid | Không |
| created_at | timestamp with time zone | Không |
| updated_at | timestamp with time zone | Không |
| updated_by | uuid | Có |
| course_id | uuid | Không |
| semester_code | character varying | Không |

Liên kết:
- `course_id` → `bk_uni.courses.id`

## course_outline_imports

Số dòng: 36

| Cột | Kiểu | Có thể trống |
| --- | --- | --- |
| id | uuid | Không |
| created_at | timestamp with time zone | Không |
| updated_at | timestamp with time zone | Không |
| updated_by | uuid | Có |
| created_by | uuid | Có |
| channel | character varying | Không |
| format_version | integer | Không |
| source | character varying | Có |
| generated_at | timestamp with time zone | Có |
| part | integer | Có |
| parts | integer | Có |
| received | integer | Không |
| created | integer | Không |
| updated | integer | Không |
| unchanged | integer | Không |
| skipped | integer | Không |
| issues | jsonb | Không |

Liên kết:
- `created_by` → `bk_uni.users.id`

## course_outline_prerequisites

Số dòng: 1935

| Cột | Kiểu | Có thể trống |
| --- | --- | --- |
| id | uuid | Không |
| created_at | timestamp with time zone | Không |
| updated_at | timestamp with time zone | Không |
| updated_by | uuid | Có |
| outline_id | uuid | Không |
| type | character varying | Có |
| type_raw | character varying | Có |
| related_course_code | character varying | Không |

Liên kết:
- `outline_id` → `bk_uni.course_outlines.id`

## course_outlines

Số dòng: 2742

| Cột | Kiểu | Có thể trống |
| --- | --- | --- |
| id | uuid | Không |
| created_at | timestamp with time zone | Không |
| updated_at | timestamp with time zone | Không |
| updated_by | uuid | Có |
| course_code | character varying | Không |
| version | character varying | Không |
| applies_from | character varying | Có |
| source_id | character varying | Có |
| source_code | character varying | Có |
| source_updated_at | timestamp with time zone | Có |
| name_vi | character varying | Có |
| name_en | character varying | Có |
| credits | double precision | Có |
| level_code | character varying | Có |
| course_type_code | character varying | Có |
| faculty_code | character varying | Có |
| content | jsonb | Không |
| content_hash | character varying | Không |
| import_id | uuid | Có |

Liên kết:
- `import_id` → `bk_uni.course_outline_imports.id`

## course_relations

Số dòng: 5474

| Cột | Kiểu | Có thể trống |
| --- | --- | --- |
| id | uuid | Không |
| created_at | timestamp with time zone | Không |
| updated_at | timestamp with time zone | Không |
| updated_by | uuid | Có |
| curriculum_id | uuid | Không |
| course_id | uuid | Không |
| related_course_id | uuid | Không |
| type | USER-DEFINED | Không |

Liên kết:
- `course_id` → `bk_uni.curriculum_courses.course_id`
- `curriculum_id` → `bk_uni.curriculum_courses.curriculum_id`
- `curriculum_id` → `bk_uni.curriculum_courses.curriculum_id`
- `related_course_id` → `bk_uni.curriculum_courses.course_id`

## courses

Số dòng: 5675

| Cột | Kiểu | Có thể trống |
| --- | --- | --- |
| id | uuid | Không |
| created_at | timestamp with time zone | Không |
| updated_at | timestamp with time zone | Không |
| updated_by | uuid | Có |
| code | character varying | Không |
| name | character varying | Không |
| credits | integer | Không |
| description | character varying | Có |

## curricula

Số dòng: 132

| Cột | Kiểu | Có thể trống |
| --- | --- | --- |
| id | uuid | Không |
| created_at | timestamp with time zone | Không |
| updated_at | timestamp with time zone | Không |
| updated_by | uuid | Có |
| code | character varying | Không |
| name | character varying | Không |
| major | character varying | Không |
| faculty | character varying | Không |
| cohort | integer | Không |
| duration_years | integer | Không |
| min_semester_credits | integer | Không |
| max_semester_credits | integer | Không |
| description | text | Có |
| total_credits | integer | Có |
| specialization_required | boolean | Không |
| source_system | character varying | Có |
| source_code | character varying | Có |
| source_id | integer | Có |
| source_version | character varying | Có |
| name_en | character varying | Có |
| profile | jsonb | Có |
| profile_source_code | character varying | Có |
| source_synced_at | timestamp with time zone | Có |

## curriculum_courses

Số dòng: 8766

| Cột | Kiểu | Có thể trống |
| --- | --- | --- |
| id | uuid | Không |
| created_at | timestamp with time zone | Không |
| updated_at | timestamp with time zone | Không |
| updated_by | uuid | Có |
| curriculum_id | uuid | Không |
| course_id | uuid | Không |
| recommended_year | integer | Có |
| recommended_term | integer | Có |

Liên kết:
- `course_id` → `bk_uni.courses.id`
- `curriculum_id` → `bk_uni.curricula.id`

## curriculum_regulations

Số dòng: 526

| Cột | Kiểu | Có thể trống |
| --- | --- | --- |
| id | uuid | Không |
| created_at | timestamp with time zone | Không |
| updated_at | timestamp with time zone | Không |
| updated_by | uuid | Có |
| curriculum_id | uuid | Không |
| name | character varying | Không |
| detail | text | Có |

Liên kết:
- `curriculum_id` → `bk_uni.curricula.id`

## curriculum_specializations

Số dòng: 79

| Cột | Kiểu | Có thể trống |
| --- | --- | --- |
| id | uuid | Không |
| created_at | timestamp with time zone | Không |
| updated_at | timestamp with time zone | Không |
| updated_by | uuid | Có |
| curriculum_id | uuid | Không |
| code | character varying | Không |
| name | character varying | Không |
| description | character varying | Có |

Liên kết:
- `curriculum_id` → `bk_uni.curricula.id`

## migrations

Số dòng: 18

| Cột | Kiểu | Có thể trống |
| --- | --- | --- |
| id | integer | Không |
| timestamp | bigint | Không |
| name | character varying | Không |

## student_courses

Số dòng: 505

| Cột | Kiểu | Có thể trống |
| --- | --- | --- |
| id | uuid | Không |
| created_at | timestamp with time zone | Không |
| updated_at | timestamp with time zone | Không |
| updated_by | uuid | Có |
| user_id | uuid | Không |
| course_id | uuid | Không |
| status | USER-DEFINED | Không |

Liên kết:
- `course_id` → `bk_uni.courses.id`
- `user_id` → `bk_uni.users.id`

## student_plan_courses

Số dòng: 1

| Cột | Kiểu | Có thể trống |
| --- | --- | --- |
| id | uuid | Không |
| created_at | timestamp with time zone | Không |
| updated_at | timestamp with time zone | Không |
| updated_by | uuid | Có |
| user_id | uuid | Không |
| curriculum_id | uuid | Không |
| course_id | uuid | Không |
| semester_code | character varying | Không |

Liên kết:
- `course_id` → `bk_uni.courses.id`
- `curriculum_id` → `bk_uni.curricula.id`
- `user_id` → `bk_uni.users.id`

## student_profiles

Số dòng: 7

| Cột | Kiểu | Có thể trống |
| --- | --- | --- |
| id | uuid | Không |
| created_at | timestamp with time zone | Không |
| updated_at | timestamp with time zone | Không |
| updated_by | uuid | Có |
| user_id | uuid | Không |
| full_name | character varying | Có |
| student_number | character varying | Có |
| phone | character varying | Có |
| birth_date | date | Có |
| admission_year | integer | Có |
| address | text | Có |
| curriculum_id | uuid | Có |
| credit_target | integer | Có |
| target_specialization_id | uuid | Có |

Liên kết:
- `curriculum_id` → `bk_uni.curricula.id`
- `target_specialization_id` → `bk_uni.curriculum_specializations.id`
- `user_id` → `bk_uni.users.id`

## student_progress_imports

Số dòng: 3

| Cột | Kiểu | Có thể trống |
| --- | --- | --- |
| id | uuid | Không |
| created_at | timestamp with time zone | Không |
| updated_at | timestamp with time zone | Không |
| updated_by | uuid | Có |
| user_id | uuid | Không |
| format | character varying | Không |
| official_program_code | character varying | Có |
| source_updated_at | date | Có |
| data | jsonb | Không |

Liên kết:
- `user_id` → `bk_uni.users.id`

## student_regulation_statuses

Số dòng: 7

| Cột | Kiểu | Có thể trống |
| --- | --- | --- |
| id | uuid | Không |
| created_at | timestamp with time zone | Không |
| updated_at | timestamp with time zone | Không |
| updated_by | uuid | Có |
| user_id | uuid | Không |
| regulation_id | uuid | Không |
| status | USER-DEFINED | Không |

Liên kết:
- `regulation_id` → `bk_uni.curriculum_regulations.id`
- `user_id` → `bk_uni.users.id`

## users

Số dòng: 10

| Cột | Kiểu | Có thể trống |
| --- | --- | --- |
| id | uuid | Không |
| created_at | timestamp with time zone | Không |
| updated_at | timestamp with time zone | Không |
| updated_by | uuid | Có |
| email | character varying | Không |
| password | character varying | Không |
| role | USER-DEFINED | Không |

## Thống kê dữ liệu phục vụ lộ trình

- Chương trình có mã nguồn: 132/132.
- Chương trình có tổng tín chỉ: 132/132.
- Chương trình đánh dấu cần chuyên ngành: 19.
- Liên kết môn–chương trình có đủ năm và kỳ khuyến nghị: 5318/8766.

Quan hệ môn theo loại:
- corequisite: 499
- prerequisite: 1440
- prior: 928
- recommended: 2607

Chương trình theo khóa:
- 2023: 46
- 2024: 40
- 2025: 2
- 2026: 44
