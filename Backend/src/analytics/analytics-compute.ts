import {
  BlockCourse, BlockGroup, BlockProgress, byCourseId, computeCurriculumBlocks,
} from './curriculum-blocks';
import {
  GRADUATION_CONDITION_CODES, graduationKind, isCategory, NOT_SCHEDULED_CODES, PLANNER_RULES,
} from '../planner/planner-input';

/**
 * Trang Phân tích học tập: hàm thuần tính mọi chỉ số từ dữ liệu đã đọc (không đụng database).
 *
 * Trang này nhìn **quá khứ và hiện tại** của sinh viên (điểm, tín chỉ đã đạt, kỳ đang học, môn còn nợ).
 * Tương lai (lộ trình, kỳ ra trường, kỳ nặng nhất, học hè) thuộc trang Gợi ý học phần, không lặp ở đây.
 * Database không lưu học kỳ của từng môn nên không có chỉ số theo từng kỳ đã qua.
 */

export type AnalyticsCourse = { course_id: string; code: string; name: string; credits: number };

export type AnalyticsStudentCourse = AnalyticsCourse & {
  status: 'completed' | 'in-progress' | 'failed' | 'not-started';
  score: string | null;
  letter_grade: string | null;
  passed_before: boolean;
};

/** Phần cần dùng của `course_outlines.content` (JSON đề cương myBK). */
export type OutlineFacts = {
  course_type: { code: string; name: string } | null;
  hours: { theory: number; lab: number; self_study: number; other: number } | null;
  weights: Record<string, number> | null;
  final_exam: { format: string | null; minutes: number | null } | null;
};

export type AnalyticsInput = {
  curriculum: { code: string; name: string; total_credits: number | null; cohort: number } | null;
  admission_year: number | null;
  current_semester: string;
  curriculum_courses: (AnalyticsCourse & { recommended_year: number | null; recommended_term: number | null })[];
  categories: { name: string; course_ids: string[] }[];
  relations: { course_id: string; related_course_id: string; type: string }[];
  student_courses: AnalyticsStudentCourse[];
  outlines: Map<string, OutlineFacts>;
  official: { gpa_10: number | null; gpa_4: number | null; updated_at: string | null } | null;
  /** Chuyên ngành của chương trình (rỗng = ngành không chia chuyên ngành). */
  specializations?: { id: string; code: string; name: string }[];
  /** Khối tự chọn có `specialization_id`: môn của khối là môn thuộc chuyên ngành đó. */
  specialization_groups?: { specialization_id: string; parent_name: string | null; required_credits: number | null;
    course_ids: string[] }[];
  target_specialization_id?: string | null;
  specialization_required?: boolean;
  /**
   * Khối của chương trình theo đúng thứ tự `GET /curricula/:id/groups` (xem `orderGroupsLikeApi`).
   * Dùng `computeCurriculumBlocks` như trang Môn học để tính tín chỉ tích lũy và số môn đã đạt.
   */
  block_groups?: BlockGroup[];
  /** Kiểu môn (đề cương) theo mã, cho cả môn của chương trình; thiếu thì dùng `outlines`. */
  course_types?: Map<string, { code: string; name: string }>;
};

const FREE_TYPE = { code: 'FREE', name: 'Tự chọn tự do' };
const UNKNOWN_TYPE = { code: '?', name: 'Chưa có đề cương' };

/**
 * Tiến độ theo chương trình **giống trang Môn học** (Frontend `curriculumProgressData` → `computeCurriculumBlocks`):
 * mọi môn Đã hoàn thành, theo course_id; môn ngoài chương trình chỉ vào khối tự chọn tự do; mỗi khối tính tối đa
 * đúng mức yêu cầu. Đổi chương trình ở Hồ sơ thì các số này đổi theo. Lần tính thứ hai cộng cả môn đang học
 * (như trang phân tích cũ "dự phóng") để biết phần đang học của từng khối.
 */
export function curriculumProgress(input: AnalyticsInput) {
  const courses: BlockCourse[] = input.curriculum_courses.map((c) => ({ course_id: c.course_id, credits: c.credits }));
  const groups = input.block_groups ?? [];
  const pick = (statuses: string[]) => input.student_courses.filter((r) => statuses.includes(r.status))
    .map((r) => ({ course_id: r.course_id, credits: r.credits })).sort(byCourseId);
  const done = computeCurriculumBlocks(courses, groups, pick(['completed']));
  const withCurrent = computeCurriculumBlocks(courses, groups, pick(['completed', 'in-progress']));
  const sum = (blocks: BlockProgress[], key: 'needCount' | 'needCredits' | 'doneCount' | 'doneCredits') =>
    blocks.reduce((total, b) => total + b[key], 0);
  return {
    done, withCurrent,
    plan: {
      required_courses: done[0].needCount,
      elective_courses: sum(done, 'needCount') - done[0].needCount,
      total_courses: sum(done, 'needCount'),
      completed_courses: sum(done, 'doneCount'),
      planned_credits: sum(done, 'needCredits'),
      completed_credits: sum(done, 'doneCredits'),
    },
  };
}

/** Thang điểm chữ QĐ 285 (giống `pipeline/planner/data/grading-policy.json`): điểm hệ 10 thấp nhất và điểm hệ 4. */
export const GRADE_SCALE: { letter: string; min10: number; point4: number }[] = [
  { letter: 'A+', min10: 9.5, point4: 4 },
  { letter: 'A', min10: 8.5, point4: 4 },
  { letter: 'B+', min10: 8, point4: 3.5 },
  { letter: 'B', min10: 7, point4: 3 },
  { letter: 'C+', min10: 6.5, point4: 2.5 },
  { letter: 'C', min10: 5.5, point4: 2 },
  { letter: 'D+', min10: 5, point4: 1.5 },
  { letter: 'D', min10: 4, point4: 1 },
  { letter: 'F', min10: 0, point4: 0 },
];

const GRADUATION_LABEL = {
  internship: 'Thực tập tốt nghiệp',
  specialized_project: 'Đồ án chuyên ngành',
  thesis: 'Luận văn / Đồ án tốt nghiệp',
} as const;

const PE_CODES = NOT_SCHEDULED_CODES.filter((c) => c.startsWith('PE'));
/** Quan hệ chặn đăng ký: tiên quyết (phải đạt) và học trước (phải đã học). */
const BLOCKING = new Set(['prerequisite', 'prior']);

const round = (n: number, digits = 2) => Math.round(n * 10 ** digits) / 10 ** digits;

export function parseScore(raw: string | null): number | null {
  if (raw == null) return null;
  const n = Number(String(raw).trim().replace(',', '.'));
  return Number.isFinite(n) && n >= 0 && n <= 10 ? n : null;
}

export function letterOf(sc: Pick<AnalyticsStudentCourse, 'score' | 'letter_grade'>): string | null {
  const letter = sc.letter_grade?.trim().toUpperCase();
  if (letter && GRADE_SCALE.some((g) => g.letter === letter)) return letter;
  const score = parseScore(sc.score);
  return score == null ? null : GRADE_SCALE.find((g) => score >= g.min10)!.letter;
}

/** Mã học kỳ myBK từ năm thứ y, kỳ t của kế hoạch giảng dạy: khóa 2023, năm 2, kỳ 1 → 241. */
export function semesterCodeOf(cohort: number, year: number, term: number): string {
  return `${String((cohort + year - 1) % 100).padStart(2, '0')}${term}`;
}

/** Thứ tự thanh theo mạch chương trình: đại cương → cơ sở ngành → chuyên ngành → tốt nghiệp; kiểu lạ đứng sau. */
const TYPE_ORDER = ['DC', 'CSN', 'CN', 'TK', 'DA', 'DACN', 'TTNT', 'TNg', 'LV', FREE_TYPE.code, UNKNOWN_TYPE.code];

/**
 * Tín chỉ theo kiểu môn so với yêu cầu, dựng trên đúng các khối của `curriculumProgress` (03/12):
 *  - khối môn bắt buộc: từng môn vào kiểu trong đề cương của nó;
 *  - khối liệt kê: cả khối vào kiểu chiếm đa số trong các môn của khối;
 *  - khối `any` (tự chọn tự do): thanh riêng.
 * Vì cùng các khối nên tổng "yêu cầu" = tổng TC chương trình và tổng "đã đạt" = tín chỉ tích lũy của trang Môn học.
 */
export function typeProgress(input: AnalyticsInput, progress: ReturnType<typeof curriculumProgress>) {
  const typeOf = (code: string) => input.course_types?.get(code) ?? input.outlines.get(code)?.course_type ?? UNKNOWN_TYPE;
  const course = new Map(input.curriculum_courses.map((c) => [c.course_id, c]));
  const rows = new Map<string, { code: string; name: string; required: number; completed: number; in_progress: number }>();
  const add = (t: { code: string; name: string }, required: number, completed: number, inProgress: number) => {
    const r = rows.get(t.code) ?? { code: t.code, name: t.name, required: 0, completed: 0, in_progress: 0 };
    r.required += required; r.completed += completed; r.in_progress += inProgress;
    rows.set(t.code, r);
  };
  const dominant = (group: BlockGroup) => {
    const freq = new Map<string, { t: { code: string; name: string }; n: number }>();
    for (const m of group.members) {
      const t = typeOf(course.get(m.course_id)?.code ?? '');
      if (t.code !== UNKNOWN_TYPE.code) freq.set(t.code, { t, n: (freq.get(t.code)?.n ?? 0) + 1 });
    }
    return [...freq.values()].sort((a, b) => b.n - a.n)[0]?.t ?? UNKNOWN_TYPE;
  };

  progress.done.forEach((block, i) => {
    const current = progress.withCurrent[i];
    if (block.group) {
      const bucket = block.group.pool_scope === 'any' ? FREE_TYPE : dominant(block.group);
      add(bucket, block.needCredits, block.doneCredits, current.doneCredits - block.doneCredits);
      return;
    }
    const doneIds = new Set(block.countedCourseIds);
    const currentIds = new Set(current.countedCourseIds);
    const listed = new Set((input.block_groups ?? []).filter((g) => g.specialization_id === null && g.pool_scope === 'listed')
      .flatMap((g) => g.members.map((m) => m.course_id)));
    for (const c of input.curriculum_courses.filter((cc) => !listed.has(cc.course_id))) {
      add(typeOf(c.code), c.credits, doneIds.has(c.course_id) ? c.credits : 0,
        !doneIds.has(c.course_id) && currentIds.has(c.course_id) ? c.credits : 0);
    }
  });
  const rank = (code: string) => (TYPE_ORDER.includes(code) ? TYPE_ORDER.indexOf(code) : TYPE_ORDER.length - 2);
  return [...rows.values()]
    .filter((r) => r.required > 0 || r.completed + r.in_progress > 0)
    .map((r) => ({ ...r, remaining: Math.max(0, r.required - r.completed - r.in_progress) }))
    .sort((a, b) => rank(a.code) - rank(b.code) || b.required - a.required);
}

export function computeAnalytics(input: AnalyticsInput) {
  const conditionIds = new Set(input.categories
    .filter((c) => isCategory(c.name, 'conditions') || c.name.toLowerCase().includes('quốc phòng'))
    .flatMap((c) => c.course_ids));
  /** Môn tính tín chỉ và điểm trung bình: bỏ điều kiện tốt nghiệp, GDTC, GDQP, môn 0 TC. */
  const counted = (c: AnalyticsCourse) => c.credits > 0 && !conditionIds.has(c.course_id)
    && !GRADUATION_CONDITION_CODES.includes(c.code) && !PE_CODES.includes(c.code);

  const rows = input.student_courses.filter(counted);
  const sumCredits = (list: AnalyticsCourse[]) => list.reduce((s, c) => s + c.credits, 0);
  const byStatus = (status: AnalyticsStudentCourse['status']) => rows.filter((r) => r.status === status);
  const completed = byStatus('completed');
  const inProgress = byStatus('in-progress');
  const failed = byStatus('failed');
  const progress = input.curriculum ? curriculumProgress(input) : null;
  /** Tín chỉ tích lũy: theo chương trình như trang Môn học; chưa chọn chương trình thì cộng mọi môn đã đạt. */
  const earned = progress ? progress.plan.completed_credits : sumCredits(completed);

  // GPA tích lũy, trọng số theo tín chỉ. Môn rớt chưa học lại tính điểm F như myBK (đối chiếu DB local 03/12:
  // bỏ môn rớt thì lệch myBK ~0,5; tính vào thì khớp).
  const graded = [...completed, ...failed].map((r) => ({ ...r, letter: letterOf(r), score10: parseScore(r.score) }))
    .filter((r) => r.letter);
  const with10 = graded.filter((r) => r.score10 != null);
  const credits10 = sumCredits(with10);
  const credits4 = sumCredits(graded);
  const point4 = (letter: string) => GRADE_SCALE.find((g) => g.letter === letter)!.point4;

  const grades = GRADE_SCALE.map(({ letter }) => {
    const list = [...completed, ...failed].filter((r) => letterOf(r) === letter);
    return { letter, courses: list.length, credits: sumCredits(list) };
  });

  const byType = progress ? typeProgress(input, progress) : [];

  // Mốc tín chỉ để được đăng ký học phần tốt nghiệp (QĐ 285, cùng ngưỡng với bộ giải).
  const total = progress ? progress.plan.planned_credits : null;
  const graduationIds = new Set(input.categories.filter((c) => isCategory(c.name, 'graduation'))
    .flatMap((c) => c.course_ids));
  const kinds = new Map<keyof typeof GRADUATION_LABEL, string[]>();
  for (const c of input.curriculum_courses.filter((cc) => graduationIds.has(cc.course_id))) {
    const kind = graduationKind(c.name);
    if (kind) kinds.set(kind, [...(kinds.get(kind) ?? []), c.code]);
  }
  const thresholds = total ? [...kinds.entries()].map(([kind, codes]) => {
    const ratio = PLANNER_RULES.graduation_thresholds[kind];
    const needed = Math.ceil(ratio * total);
    return { kind, label: GRADUATION_LABEL[kind], ratio, needed_credits: needed, met: earned >= needed,
      missing_credits: Math.max(0, needed - earned), course_codes: codes.sort() };
  }).sort((a, b) => a.ratio - b.ratio) : [];

  // Kỳ đang học: khối lượng theo số tiết và cách đánh giá trong đề cương.
  const workload = input.student_courses.filter((r) => r.status === 'in-progress').map((r) => {
    const o = input.outlines.get(r.code);
    return { code: r.code, name: r.name, credits: r.credits, course_type: o?.course_type?.name ?? null,
      hours: o?.hours ?? null, weights: o?.weights ?? null, final_exam: o?.final_exam ?? null };
  });
  const hourTotals = { theory: 0, lab: 0, self_study: 0, other: 0 };
  for (const w of workload) {
    for (const k of Object.keys(hourTotals) as (keyof typeof hourTotals)[]) hourTotals[k] += w.hours?.[k] ?? 0;
  }

  // Môn còn nợ so với kế hoạch giảng dạy: kỳ khuyến nghị đã qua mà chưa đạt, chưa đang học.
  const statusOf = new Map(input.student_courses.map((r) => [r.course_id, r.status]));
  const cohort = input.admission_year ?? input.curriculum?.cohort ?? null;
  const backlog = cohort == null ? [] : input.curriculum_courses
    .filter((c) => counted(c) && c.recommended_year && c.recommended_term)
    .map((c) => ({ ...c, semester: semesterCodeOf(cohort, c.recommended_year!, c.recommended_term!) }))
    .filter((c) => c.semester < input.current_semester)
    .filter((c) => !['completed', 'in-progress'].includes(statusOf.get(c.course_id) ?? 'not-started'))
    .map((c) => ({ code: c.code, name: c.name, credits: c.credits, semester: c.semester,
      status: statusOf.get(c.course_id) ?? 'not-started' }))
    .sort((a, b) => a.semester.localeCompare(b.semester) || a.code.localeCompare(b.code));

  // Môn "nút thắt": chưa đạt và chặn (trực tiếp hoặc qua chuỗi) nhiều môn chưa đạt khác.
  const inCurriculum = new Map(input.curriculum_courses.map((c) => [c.course_id, c]));
  const open = (id: string) => statusOf.get(id) !== 'completed';
  const unlocks = new Map<string, string[]>();
  for (const r of input.relations) {
    if (!BLOCKING.has(r.type) || !inCurriculum.has(r.course_id) || !inCurriculum.has(r.related_course_id)) continue;
    unlocks.set(r.related_course_id, [...(unlocks.get(r.related_course_id) ?? []), r.course_id]);
  }
  const downstream = (start: string) => {
    const seen = new Set<string>();
    const stack = [...(unlocks.get(start) ?? [])];
    while (stack.length) {
      const id = stack.pop()!;
      if (seen.has(id) || id === start || !open(id)) continue;
      seen.add(id);
      stack.push(...(unlocks.get(id) ?? []));
    }
    return seen;
  };
  const bottlenecks = input.curriculum_courses.filter((c) => counted(c) && open(c.course_id))
    .map((c) => {
      const blocked = downstream(c.course_id);
      const direct = [...new Set(unlocks.get(c.course_id) ?? [])].filter(open)
        .map((id) => inCurriculum.get(id)!.code).sort();
      return { code: c.code, name: c.name, credits: c.credits, status: statusOf.get(c.course_id) ?? 'not-started',
        blocked_courses: blocked.size, blocked_credits: [...blocked].reduce((s, id) => s + inCurriculum.get(id)!.credits, 0),
        direct };
    })
    .filter((b) => b.blocked_courses > 0)
    .sort((a, b) => b.blocked_courses - a.blocked_courses || b.blocked_credits - a.blocked_credits
      || a.code.localeCompare(b.code))
    .slice(0, 8);

  // Tiến độ từng chuyên ngành: tín chỉ đã đạt / đang học của môn thuộc khối chuyên ngành so với số TC khối yêu cầu.
  const courseOf = new Map([...input.curriculum_courses, ...input.student_courses].map((c) => [c.course_id, c]));
  const specializations = (input.specializations ?? []).map((s) => {
    const groups = (input.specialization_groups ?? []).filter((g) => g.specialization_id === s.id);
    const ids = [...new Set(groups.flatMap((g) => g.course_ids))];
    const credit = (status: string) => ids.filter((id) => statusOf.get(id) === status)
      .reduce((sum, id) => sum + (courseOf.get(id)?.credits ?? 0), 0);
    const requiredList = groups.map((g) => g.required_credits).filter((n): n is number => n != null);
    return {
      code: s.code, name: s.name, is_target: s.id === input.target_specialization_id,
      group_name: groups.find((g) => g.parent_name)?.parent_name ?? null,
      required_credits: requiredList.length ? requiredList.reduce((a, b) => a + b, 0) : null,
      completed: credit('completed'), in_progress: credit('in-progress'),
      course_count: ids.length,
      taken: ids.filter((id) => ['completed', 'in-progress'].includes(statusOf.get(id) ?? ''))
        .map((id) => courseOf.get(id)?.code).filter((c): c is string => !!c).sort(),
    };
  }).sort((a, b) => Number(b.is_target) - Number(a.is_target)
    || b.completed + b.in_progress - a.completed - a.in_progress || a.name.localeCompare(b.name));

  return {
    curriculum: input.curriculum ? { code: input.curriculum.code, name: input.curriculum.name } : null,
    specialization: { required: input.specialization_required ?? false, items: specializations },
    current_semester: input.current_semester,
    has_courses: input.student_courses.length > 0,
    credits: {
      required: total, completed: earned, in_progress: sumCredits(inProgress), failed: sumCredits(failed),
      /** Số môn đã đạt cộng thẳng (không theo chương trình); thẻ "Môn đã đạt" dùng `course_plan`. */
      completed_courses: completed.length, in_progress_courses: inProgress.length, failed_courses: failed.length,
      course_plan: progress?.plan ?? null,
    },
    gpa: {
      gpa_10: credits10 ? round(with10.reduce((s, r) => s + r.score10! * r.credits, 0) / credits10) : null,
      gpa_4: credits4 ? round(graded.reduce((s, r) => s + point4(r.letter!) * r.credits, 0) / credits4) : null,
      graded_credits: credits4,
      ungraded_courses: completed.length + failed.length - graded.length,
      official: input.official,
    },
    grades,
    by_type: byType,
    graduation_thresholds: thresholds,
    workload: { courses: workload, hours: hourTotals },
    // Chỉ môn thuộc chương trình đang chọn (môn ngoài chương trình không phải học lại để tốt nghiệp).
    retakes: {
      failed: failed.filter((r) => inCurriculum.has(r.course_id))
        .map((r) => ({ code: r.code, name: r.name, credits: r.credits })),
      improving: rows.filter((r) => r.passed_before && r.status === 'in-progress' && inCurriculum.has(r.course_id))
        .map((r) => ({ code: r.code, name: r.name, credits: r.credits })),
    },
    backlog,
    bottlenecks,
  };
}

export type AnalyticsResult = ReturnType<typeof computeAnalytics>;

/** Rút phần cần dùng từ JSON đề cương; thiếu trường nào thì để null. */
export function outlineFacts(content: unknown): OutlineFacts {
  /** Đi theo đường dẫn khóa trong JSON; gặp chỗ không phải object thì trả undefined. */
  const at = (...keys: string[]): unknown => keys.reduce<unknown>((v, k) =>
    (v && typeof v === 'object' ? (v as Record<string, unknown>)[k] : undefined), content);
  const num = (v: unknown) => (typeof v === 'number' && Number.isFinite(v) ? v : 0);
  const text = (v: unknown) => (typeof v === 'string' || typeof v === 'number' ? String(v) : null);

  const typeCode = text(at('course_type', 'code'));
  const hasHours = at('hours', 'breakdown') && typeof at('hours', 'breakdown') === 'object';
  const rawWeights = at('assessment', 'weights');
  const weights = rawWeights && typeof rawWeights === 'object'
    ? Object.fromEntries(Object.entries(rawWeights).filter(([, v]) => typeof v === 'number' && v > 0) as [string, number][])
    : {};
  const hasExam = at('assessment', 'final_exam') && typeof at('assessment', 'final_exam') === 'object';
  const minutes = at('assessment', 'final_exam', 'duration_minutes');
  return {
    course_type: typeCode ? { code: typeCode, name: text(at('course_type', 'name', 'vi')) ?? typeCode } : null,
    hours: hasHours ? {
      theory: num(at('hours', 'breakdown', 'theory')), lab: num(at('hours', 'breakdown', 'lab')),
      self_study: num(at('hours', 'breakdown', 'self_study')), other: num(at('hours', 'breakdown', 'other')),
    } : null,
    weights: Object.keys(weights).length ? weights : null,
    final_exam: hasExam ? { format: text(at('assessment', 'final_exam', 'format', 'name', 'vi')),
      minutes: typeof minutes === 'number' ? minutes : null } : null,
  };
}
