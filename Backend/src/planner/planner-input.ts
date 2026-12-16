import { PlanningPolicy } from './graduation-policy';
/**
 * Ghép đầu vào cho bộ giải Python (`pipeline/planner/cli.py`) từ dữ liệu database.
 *
 * Hàm thuần, không đọc database, để test được. Quy tắc đổi từ database sang đầu vào bộ giải
 * giống `pipeline/planner/fetch_curriculum.py` (blackbox):
 * - Môn bắt buộc = môn của chương trình không thuộc khối tự chọn gốc nào.
 * - Khối con theo chuyên ngành giữ `parent`, `specialization`; khối `any` giữ nguyên.
 * - Loại khối trong dữ liệu xác định học phần tốt nghiệp và điều kiện ngoài lịch học.
 * - Danh sách mã môn loại khỏi kỳ hè lấy từ cấu hình.
 * Không đưa tên, MSSV của sinh viên vào đầu vào. Điểm từng môn và điều kiện tốt nghiệp (đều lấy từ `student_course_results`)
 * có đưa vào (`student.scores`, `student.graduation_conditions`) để engine ASP tính GPA và điều kiện tốt nghiệp;
 * CP-SAT bỏ qua hai trường này.
 */
import { currentSemester } from '../common/semester';
import type { SolvePlanDto } from './dto/solve-plan.dto';

export type PlannerCourse = { id: string; code: string; name: string; credits: number };
export type PlannerSource = {
  policy: PlanningPolicy;
  curriculum: { code: string; name: string; cohort: number; duration_years: number;
    min_semester_credits: number; max_semester_credits: number };
  items: { course: PlannerCourse; recommended_year: number | null; recommended_term: number | null }[];
  groups: { id: string; name: string; kind: string; required_count: number | null; required_credits: number | null;
    pool_scope: string; pool_course_credits: number | null; specialization_id: string | null;
    parent_group_id: string | null; member_course_ids: string[] }[];
  relations: { course_id: string; related_course_id: string; type: string }[];
  categories: { name: string; kind?: string; member_course_ids: string[] }[];
  specializations: { id: string; code: string }[];
  openedSemesters: { course_id: string; semester_code: string }[];
  profile: {
    admission_year: number | null;
    target_specialization_id: string | null;
    /** Học kỳ hiện tại sinh viên khai ở nút Hiệu chỉnh; null thì tính theo ngày. */
    current_semester?: string | null;
  };
  /** Bảng `student_course_results`: nguồn duy nhất về tiến độ của sinh viên. */
  studentCourses: PlannerStudentCourse[];
  /** Môn sinh viên gõ mã vào ô tự chọn tự do, backend đã tra trong bảng `courses`. */
  freeCourses?: PlannerCourse[];
};

export type PlannerStudentCourse = {
  course: PlannerCourse;
  status: string;
  /** Điểm hệ 10 và điểm chữ như myBK ghi (lấy khi nhập file); engine ASP dùng tính GPA. */
  score?: string | null;
  letter_grade?: string | null;
  /** Đã từng đạt. Môn này mà đang "Đang học" là học cải thiện (đã đạt, rớt vẫn giữ điểm cũ). */
  passed_before?: boolean;
  /** Khối sinh viên chọn để tính môn vào: id khối, `REQUIRED_BLOCK`, hoặc null = theo chương trình. */
  counted_block?: string | null;
};

/** Khối "Bắt buộc" do backend suy ra (không có dòng trong course_groups); id cố định cho API và frontend. */
export const REQUIRED_BLOCK = 'required';
const REQUIRED_GROUP_NAME = 'Bat buoc (suy ra)';

export const PLANNER_RULES = {
  course_level: true,
  summer_credits_max: 12,
  preferred_load: [15, 18],
  summer_preferred_load: [6, 9],
  // Ghim tuyệt đối; năm học theo TC tích lũy (QĐ 285 Đ24); lịch sử mở lớp là mềm.
  pins_absolute: true,
  year_by_credits: [28, 56, 84],
  offering_soft: true,
};
const MAIN_SEMESTERS = 12; // QĐ 285 Điều 5.2: chính quy tối đa 12 kỳ chính

/** Các kỳ từ năm vào trường, đủ 12 kỳ chính và luôn chứa kỳ hiện tại cùng ít nhất 6 kỳ chính sau nó. */
export function semestersFor(cohort: number, current: string): string[] {
  const out: string[] = [];
  let yy = cohort % 100;
  const mains = () => out.filter((s) => !s.endsWith('3')).length;
  const mainsAfterCurrent = () => (out.includes(current)
    ? out.slice(out.indexOf(current) + 1).filter((s) => !s.endsWith('3')).length : 0);
  while (mains() < MAIN_SEMESTERS || mainsAfterCurrent() < 6) {
    out.push(`${yy}1`, `${yy}2`, `${yy}3`);
    yy += 1;
    if (yy > cohort % 100 + 20) break; // chặn vòng lặp khi kỳ hiện tại trước năm vào trường
  }
  return out;
}

/** `english_grad_reading` theo trạng thái môn điều kiện tiếng Anh; không có dòng nào thì không đặt. */
export function englishFlag(studentCourses: PlannerSource['studentCourses']): { english_grad_reading?: boolean } {
  const eng = studentCourses.filter((sc) => sc.course.code.startsWith('ENG_GC'));
  if (!eng.length) return {};
  return { english_grad_reading: eng.some((sc) => sc.status === 'completed') };
}

export function buildPlannerInput(src: PlannerSource, dto: SolvePlanDto, today = new Date()) {
  const codeOf = new Map(src.items.map((it) => [it.course.id, it.course.code]));
  const inCurriculum = new Set(codeOf.values());

  const categoryCodes = (kind: 'graduation' | 'graduation_condition') => src.categories
    .filter(category => category.kind === kind)
    .flatMap(category => category.member_course_ids.map(id => codeOf.get(id)))
    .filter((code): code is string => code !== undefined);
  // Điều kiện có nhóm lựa chọn (ví dụ GDTC) được xếp lịch theo nhóm.
  const groupedIds = new Set(src.groups.flatMap(group => group.member_course_ids));
  const groupedCodes = new Set([...groupedIds].map(id => codeOf.get(id)));
  const conditions = [...new Set(categoryCodes('graduation_condition').filter(code => !groupedCodes.has(code)))].sort();
  const graduation: Record<string, string[]> = {};
  for (const code of new Set(categoryCodes('graduation'))) {
    const kind = src.policy.graduationKind(code);
    (graduation[kind] ??= []).push(code);
  }

  const groupName = new Map(src.groups.map((g) => [g.id, g.name]));
  const specCode = new Map(src.specializations.map((s) => [s.id, s.code]));
  const inRoot = new Set<string>();
  const groups: Record<string, unknown>[] = src.groups.map((g) => {
    const members = g.member_course_ids.map((id) => codeOf.get(id)).filter((c): c is string => !!c).sort();
    const entry: Record<string, unknown> = {
      name: g.name, kind: g.kind, required_count: g.required_count, required_credits: g.required_credits,
      pool_scope: g.pool_scope, pool_course_credits: g.pool_course_credits, members,
    };
    if (g.parent_group_id) {
      entry.parent = groupName.get(g.parent_group_id);
      entry.specialization = g.specialization_id ? specCode.get(g.specialization_id) ?? null : null;
    } else if (g.pool_scope === 'listed') {
      members.forEach((c) => inRoot.add(c));
    }
    return entry;
  });
  const required = [...inCurriculum].filter((c) => !inRoot.has(c) && !conditions.includes(c)).sort();
  groups.unshift({ name: REQUIRED_GROUP_NAME, kind: 'required', required_count: null, required_credits: null,
    pool_scope: 'listed', members: required });

  const relations = src.relations
    .map((r) => ({ course_code: codeOf.get(r.course_id), related_course_code: codeOf.get(r.related_course_id),
      type: r.type, source: 'curriculum' }))
    .filter((r) => r.course_code && r.related_course_code);

  const internships = graduation.internship ?? [];
  const summerExcluded = [...inCurriculum]
    .filter((c) => src.policy.summerExclusions.has(c) && !internships.includes(c)).sort();
  const openedByCode: Record<string, string[]> = {};
  for (const o of src.openedSemesters) {
    const code = codeOf.get(o.course_id);
    if (code) (openedByCode[code] ??= []).push(o.semester_code);
  }
  for (const code of Object.keys(openedByCode)) openedByCode[code] = [...new Set(openedByCode[code])].sort();
  // Loại kỳ (1, 2, 3 = hè) môn từng mở; bộ giải ưu tiên mềm theo đây.
  const offeringHistory: Record<string, string[]> = {};
  for (const [code, sems] of Object.entries(openedByCode)) offeringHistory[code] = [...new Set(sems.map((s) => s.slice(-1)))].sort();
  const summerHistory = [...new Set(src.openedSemesters
    .filter((o) => o.semester_code.endsWith('3') && codeOf.has(o.course_id))
    .map((o) => codeOf.get(o.course_id) as string))].sort();

  // Kỳ sinh viên khai (môn "Đang học" là môn của kỳ này); chưa khai thì tính theo ngày.
  const current = src.profile.current_semester ?? currentSemester(today);
  const cohort = src.profile.admission_year ?? src.curriculum.cohort;

  // Môn ngoài chương trình sinh viên đã khai: cần có trong `courses` (tính vào tự chọn tự do).
  const allCourses = new Map(src.items.map((it) => [it.course.code, it.course]));
  for (const sc of src.studentCourses) if (!allCourses.has(sc.course.code)) allCourses.set(sc.course.code, sc.course);
  // Học cải thiện: môn Đang học mà đã từng đạt thì gửi bộ giải là đã đạt,
  // dù kịch bản chọn đậu hay rớt (rớt lần học lại vẫn giữ điểm cũ), nên không bị xếp lại.
  const studentCourses = src.studentCourses
    .filter((sc) => sc.status !== 'not-started')
    .map((sc) => ({ course_code: sc.course.code,
      status: sc.status === 'in-progress' && sc.passed_before ? 'completed' : sc.status }));
  // Môn điều kiện (ENG_GC, ...) bị bộ giải bỏ khỏi chương trình nên không cần giả định đậu/rớt.
  const inProgress = studentCourses
    .filter((sc) => sc.status === 'in-progress' && !conditions.includes(sc.course_code))
    .map((sc) => sc.course_code);
  const results: Record<string, string> = {};
  for (const code of inProgress) results[code] = dto.in_progress_results?.[code] ?? 'pass';

  // Khối sinh viên tự chọn cho môn, gửi theo tên khối; khối không còn trong chương trình thì bỏ qua.
  const blockOverrides: Record<string, string> = {};
  for (const sc of src.studentCourses) {
    if (!sc.counted_block) continue;
    const code = sc.course.code;
    const name = sc.counted_block === REQUIRED_BLOCK ? REQUIRED_GROUP_NAME : groupName.get(sc.counted_block);
    if (name && allCourses.has(code) && !conditions.includes(code)) blockOverrides[code] = name;
  }
  // Engine ASP: điểm từng môn và điều kiện tốt nghiệp (ENG_GC_600, SA4001...) đạt hay chưa, theo `student_course_results`.
  const conditionCodes = new Set(conditions);
  const scores = src.studentCourses
    .filter((sc) => sc.score || sc.letter_grade)
    .map((sc) => ({ code: sc.course.code, score: sc.score ?? null, letter: sc.letter_grade ?? null }))
    .sort((a, b) => a.code.localeCompare(b.code));
  const graduationConditions = src.studentCourses
    .filter((sc) => conditionCodes.has(sc.course.code))
    .map((sc) => ({ code: sc.course.code, passed: sc.status === 'completed' }))
    .sort((a, b) => a.code.localeCompare(b.code));

  const scenario: Record<string, unknown> = { id: 'request', label: 'Yeu cau tu trang Goi y', in_progress_results: results };
  for (const key of ['max_credits', 'semester_limits', 'graduate_by', 'locked', 'not_offered', 'summer_opt_in',
    'preferences', 'use_inferred_relations', 'skip_semesters', 'frozen_semesters', 'semester_targets',
    'assumed_fail', 'offered'] as const) {
    if (dto[key] !== undefined && dto[key] !== null) scenario[key] = dto[key];
  }

  const semesters = semestersFor(cohort, current);
  if (dto.target_semester_credits != null) {
    const defaults = semesters.slice(semesters.indexOf(current) + 1)
      .filter(term => !term.endsWith('3') && !dto.skip_semesters?.includes(term))
      .map(term => [term, dto.target_semester_credits]);
    scenario.semester_targets = { ...Object.fromEntries(defaults), ...dto.semester_targets };
  }

  // Môn gõ vào ô tự chọn tự do = ghim môn đó vào kỳ của ô. Môn ngoài chương trình thêm vào
  // `courses` và `student.free_choices` (bộ giải trừ vào tự chọn tự do); môn trong chương trình chỉ cần ghim.
  const freeChoices: string[] = [];
  const known = new Map((src.freeCourses ?? []).map((c) => [c.code, c]));
  const locked = [...((scenario.locked as { course_code: string; semester_code: string }[] | undefined) ?? [])];
  for (const item of dto.free_choices ?? []) {
    const course = known.get(item.course_code);
    if (!course || conditions.includes(course.code)) continue;
    if (!allCourses.has(course.code)) allCourses.set(course.code, course);
    if (!inCurriculum.has(course.code)) freeChoices.push(course.code);
    if (!locked.some((l) => l.course_code === course.code)) {
      locked.push({ course_code: course.code, semester_code: item.semester_code });
    }
  }
  if (locked.length) scenario.locked = locked;

  return {
    schema_version: 1,
    curriculum: { ...src.curriculum, cohort },
    rules: {
      ...PLANNER_RULES,
      graduation_thresholds: src.policy.thresholds,
      credits_min: src.curriculum.min_semester_credits,
      credits_max: src.curriculum.max_semester_credits,
      summer_courses: internships,
    },
    semesters,
    courses: [...allCourses.values()].map((c) => ({ code: c.code, name: c.name, credits: c.credits }))
      .sort((a, b) => a.code.localeCompare(b.code)),
    curriculum_courses: src.items.map((it) => ({ course_code: it.course.code, recommended_year: it.recommended_year,
      recommended_term: it.recommended_term })).sort((a, b) => a.course_code.localeCompare(b.course_code)),
    course_relations: relations,
    course_groups: groups,
    conditions,
    graduation_courses: graduation,
    summer_history: summerHistory,
    offering_history: offeringHistory,
    // Lịch sử mở lớp đầy đủ theo môn: engine ASP dùng làm mục tiêu mềm "đúng kỳ thường mở lớp".
    opened_semesters: openedByCode,
    summer_excluded: summerExcluded,
    offerings: { unknown_policy: 'assume-open', records: [] },
    student: {
      current_semester: current,
      source: 'student_courses',
      target_specialization: src.profile.target_specialization_id
        ? specCode.get(src.profile.target_specialization_id) ?? null : null,
      // Chuẩn tiếng Anh lấy từ trạng thái ENG_GC/ENG_GC_600 sinh viên sửa ở Hiệu chỉnh.
      flags: { ...(dto.student_flags ?? {}), ...englishFlag(src.studentCourses) },
      student_courses: studentCourses,
      block_overrides: blockOverrides,
      free_choices: freeChoices,
      scores,
      graduation_conditions: graduationConditions,
    },
    scenario,
    previous_plan: dto.previous_plan ?? undefined,
  };
}
