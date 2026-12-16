import { policy } from './planning-policy';
import {
  AnalyticsInput, AnalyticsStudentCourse, computeAnalytics, letterOf, outlineFacts, semesterCodeOf,
} from '../src/analytics/analytics-compute';
import { officialGpa } from '../src/analytics/analytics.service';
import { BlockGroup } from '../src/analytics/curriculum-blocks';

// Dữ liệu bịa; không có dữ liệu sinh viên thật.
const course = (id: string, credits = 3, extra: Partial<{ recommended_year: number; recommended_term: number }> = {}) => ({
  course_id: id, code: id.toUpperCase(), name: `Môn ${id}`, credits,
  recommended_year: extra.recommended_year ?? null, recommended_term: extra.recommended_term ?? null,
});
const taken = (id: string, status: AnalyticsStudentCourse['status'], score: string | null = null, credits = 3,
  over: Partial<AnalyticsStudentCourse> = {}): AnalyticsStudentCourse => ({
  course_id: id, code: id.toUpperCase(), name: `Môn ${id}`, credits, status, score, letter_grade: null,
  passed_before: false, ...over,
});

const group = (id: string, name: string, over: Partial<BlockGroup> = {}): BlockGroup => ({
  id, name, specialization_id: null, pool_scope: 'listed', pool_course_credits: null, required_count: null,
  required_credits: null, members: [], ...over,
});

const base = (over: Partial<AnalyticsInput> = {}): AnalyticsInput => ({
  policy,
  curriculum: { code: 'XX-2023', name: 'Ngành bịa', total_credits: 20, cohort: 2023 },
  admission_year: 2023,
  current_semester: '242',
  curriculum_courses: [
    course('a1', 3, { recommended_year: 1, recommended_term: 1 }),
    course('a2', 3, { recommended_year: 1, recommended_term: 2 }),
    course('b1', 4, { recommended_year: 2, recommended_term: 1 }),
    course('c1', 4, { recommended_year: 2, recommended_term: 2 }),
    course('d1', 3),
    { ...course('intern', 2), code: 'CO3335', name: 'Thực tập tốt nghiệp' },
    { ...course('thesis', 6), code: 'CO4337', name: 'Luận văn tốt nghiệp' },
    course('eng', 0),
    { ...course('qp', 3), code: 'MI1003' },
  ],
  categories: [
    { name: 'Học phần tốt nghiệp', kind: 'graduation', course_ids: ['intern', 'thesis'] },
    { name: 'Điều kiện tốt nghiệp', kind: 'graduation_condition', course_ids: ['eng'] },
    { name: 'Giáo dục quốc phòng', kind: 'graduation_condition', course_ids: ['qp'] },
  ],
  relations: [
    { course_id: 'b1', related_course_id: 'a2', type: 'prerequisite' },
    { course_id: 'c1', related_course_id: 'b1', type: 'prior' },
    { course_id: 'd1', related_course_id: 'b1', type: 'recommended' },
  ],
  student_courses: [
    taken('a1', 'completed', '9.6'),
    taken('a2', 'failed', '3.0'),
    taken('qp', 'completed', '10', 3, { code: 'MI1003' }),
    taken('d1', 'in-progress', null, 3, { passed_before: true }),
    taken('eng', 'completed', null, 0),
  ],
  outlines: new Map(),
  official: null,
  ...over,
});

describe('analytics compute', () => {
  it('maps scores to QĐ 285 letters', () => {
    expect(letterOf({ score: '9.5', letter_grade: null })).toBe('A+');
    expect(letterOf({ score: '7.9', letter_grade: null })).toBe('B');
    expect(letterOf({ score: '3.9', letter_grade: null })).toBe('F');
    expect(letterOf({ score: '8', letter_grade: 'b+' })).toBe('B+');
    expect(letterOf({ score: 'abc', letter_grade: null })).toBeNull();
  });

  it('builds semester codes from cohort, year and term', () => {
    expect(semesterCodeOf(2023, 1, 1)).toBe('231');
    expect(semesterCodeOf(2023, 2, 2)).toBe('242');
  });

  it('counts credits and GPA without conditions, GDQP and 0-credit courses', () => {
    const r = computeAnalytics(base());
    // Tín chỉ tích lũy như trang Môn học: mọi môn Đã hoàn thành thuộc chương trình (a1 + MI1003 + eng 0 TC) = 6/28.
    expect(r.credits).toMatchObject({ completed: 6, in_progress: 3, failed: 3, required: 28 });
    // Môn rớt a2 (3.0, F) tính vào như myBK: (9.6·3 + 3·3) / 6 và (4·3 + 0·3) / 6.
    expect(r.gpa.gpa_10).toBe(6.3);
    expect(r.gpa.gpa_4).toBe(2);
    expect(r.gpa.ungraded_courses).toBe(0);
    expect(r.grades.find((g) => g.letter === 'F')).toMatchObject({ courses: 1, credits: 3 });
    expect(r.retakes.failed.map((f) => f.code)).toEqual(['A2']);
    expect(r.retakes.improving.map((f) => f.code)).toEqual(['D1']);
  });

  it('weights GPA by credits', () => {
    const r = computeAnalytics(base({ student_courses: [
      taken('a1', 'completed', '9.0', 3), taken('b1', 'completed', '6.0', 4),
    ] }));
    expect(r.gpa.gpa_10).toBe(7.29); // (27 + 24) / 7
    expect(r.gpa.gpa_4).toBe(2.86); // (3·4 + 4·2) / 7
  });

  it('lists backlog courses whose recommended semester has passed', () => {
    const r = computeAnalytics(base());
    // a2 (232) rớt và b1 (241) chưa học: trễ; c1 (242) là kỳ hiện tại nên chưa tính.
    expect(r.backlog.map((b) => [b.code, b.semester, b.status])).toEqual([['A2', '232', 'failed'], ['B1', '241', 'not-started']]);
  });

  it('ranks bottlenecks by transitive blocking prerequisite/prior relations', () => {
    const r = computeAnalytics(base());
    expect(r.bottlenecks[0]).toMatchObject({ code: 'A2', blocked_courses: 2, blocked_credits: 8, direct: ['B1'] });
    expect(r.bottlenecks[1]).toMatchObject({ code: 'B1', blocked_courses: 1, direct: ['C1'] });
  });

  it('computes graduation thresholds from total credits', () => {
    const r = computeAnalytics(base());
    // Tổng chương trình 28 TC: 65% → 19, 85% → 24.
    expect(r.graduation_thresholds.map((t) => [t.kind, t.needed_credits, t.met])).toEqual([
      ['internship', 19, false], ['thesis', 24, false],
    ]);
  });

  it('groups credits by outline course type and sums current workload hours', () => {
    const outlines = new Map([
      ['A1', outlineFacts({ course_type: { code: 'DC', name: { vi: 'Đại cương' } } })],
      ['D1', outlineFacts({
        course_type: { code: 'CN', name: { vi: 'Chuyên ngành' } },
        hours: { breakdown: { theory: 45, lab: 30, self_study: 90, other: 0 } },
        assessment: { weights: { midterm: 30, final_exam: 70, lab: null },
          final_exam: { format: { name: { vi: 'Tự luận' } }, duration_minutes: 90 } },
      })],
    ]);
    const r = computeAnalytics(base({ outlines }));
    expect(r.workload.hours).toEqual({ theory: 45, lab: 30, self_study: 90, other: 0 });
    expect(r.workload.courses[0]).toMatchObject({ weights: { midterm: 30, final_exam: 70 },
      final_exam: { format: 'Tự luận', minutes: 90 } });
  });

  it('compares credits per course type with what the programme requires', () => {
    const t = (code: string, name: string) => ({ code, name });
    const r = computeAnalytics(base({
      course_types: new Map([
        ['A1', t('DC', 'Đại cương')], ['A2', t('DC', 'Đại cương')], ['B1', t('CSN', 'Cơ sở ngành')],
        ['C1', t('CSN', 'Cơ sở ngành')], ['D1', t('CN', 'Chuyên ngành')], ['CO3335', t('TTNT', 'Thực tập')],
        ['CO4337', t('LV', 'Luận văn')],
      ]),
      block_groups: [
        group('g1', 'Khối A', { required_credits: 6, members: [{ course_id: 'd1', credits: 3 }] }),
        group('free', 'Tự chọn tự do', { pool_scope: 'any', required_credits: 9 }),
      ],
      student_courses: [
        taken('a1', 'completed', '9'), taken('a2', 'failed', '2'), taken('d1', 'in-progress'),
        taken('zz', 'completed', '8'), // ngoài chương trình → tự chọn tự do
      ],
    }));
    expect(r.by_type.map((x) => [x.code, x.required, x.completed, x.in_progress, x.remaining])).toEqual([
      ['DC', 6, 3, 0, 3], ['CSN', 8, 0, 0, 8], ['CN', 6, 0, 3, 3], ['TTNT', 2, 0, 0, 2], ['LV', 6, 0, 0, 6],
      ['FREE', 9, 3, 0, 6], ['?', 3, 0, 0, 3], // eng (0 TC), MI1003 không có đề cương
    ]);
    // Cùng các khối với thẻ tín chỉ: tổng yêu cầu = tổng chương trình, tổng đã đạt = tín chỉ tích lũy.
    expect(r.by_type.reduce((s, x) => s + x.required, 0)).toBe(r.credits.required);
    expect(r.by_type.reduce((s, x) => s + x.completed, 0)).toBe(r.credits.completed);
  });

  it('reports progress per specialization, target first', () => {
    const r = computeAnalytics(base({
      specializations: [{ id: 's1', code: 'AI', name: 'Trí tuệ' }, { id: 's2', code: 'SE', name: 'Phần mềm' }],
      specialization_groups: [
        { specialization_id: 's1', parent_name: 'Chuyên ngành - nhóm C', required_credits: 15, course_ids: ['a1', 'd1', 'c1'] },
        { specialization_id: 's2', parent_name: 'Chuyên ngành - nhóm C', required_credits: 15, course_ids: ['b1'] },
      ],
      target_specialization_id: 's2',
      specialization_required: true,
    }));
    expect(r.specialization.required).toBe(true);
    expect(r.specialization.items.map((s) => [s.code, s.is_target, s.completed, s.in_progress, s.required_credits]))
      .toEqual([['SE', true, 0, 0, 15], ['AI', false, 3, 3, 15]]);
    expect(r.specialization.items[1]).toMatchObject({ course_count: 3, taken: ['A1', 'D1'],
      group_name: 'Chuyên ngành - nhóm C' });
    expect(computeAnalytics(base()).specialization.items).toEqual([]);
  });

  it('counts credits and courses per block like the Courses page (cap, first group, free pool)', () => {
    const r = computeAnalytics(base({
      block_groups: [
        // 1 môn trong {c1, d1}: cần 1 môn, 4 TC (môn đầu theo course_id). d1 cũng ở Khối B nhưng tính cho khối đầu.
        // Thành viên theo course_id như API (service sắp bằng orderGroupsLikeApi).
        group('g1', 'Khối A', { required_count: 1, members: [{ course_id: 'c1', credits: 4 }, { course_id: 'd1', credits: 3 }] }),
        group('g2', 'Khối B', { required_credits: 3, members: [{ course_id: 'd1', credits: 3 }] }),
        group('free', 'Tự chọn tự do', { pool_scope: 'any', required_credits: 6, pool_course_credits: 3 }),
      ],
      student_courses: [
        taken('a1', 'completed', '8'), taken('qp', 'completed', '8', 3, { code: 'MI1003' }),
        taken('c1', 'completed', '8', 4), taken('d1', 'completed', '8'),
        taken('zz', 'completed', '8', 3), // ngoài chương trình, 3 TC → tự chọn tự do
        taken('yy', 'completed', '8', 2), // 2 TC ≠ pool 3 TC → không được tính
      ],
    }));
    // Bắt buộc (7 môn, 21 TC): đạt a1 + MI1003 = 2 môn, 6 TC. Khối A: 1/1 môn, 4/4 TC (d1 dư không tính).
    // Khối B: 0/1. Tự do: 1/2 môn, 3/6 TC.
    expect(r.credits.course_plan).toEqual({
      required_courses: 7, elective_courses: 4, total_courses: 11, completed_courses: 4,
      planned_credits: 34, completed_credits: 13,
    });
    expect(r.credits).toMatchObject({ completed: 13, required: 34 });
    expect(computeAnalytics(base({ curriculum: null })).credits.course_plan).toBeNull();
  });

  it('lists retakes only for courses of the selected programme', () => {
    const r = computeAnalytics(base({ student_courses: [
      taken('a2', 'failed', '3'), taken('zz', 'failed', '2'), // zz ngoài chương trình
      taken('d1', 'in-progress', null, 3, { passed_before: true }),
      taken('yy', 'in-progress', null, 3, { passed_before: true }), // ngoài chương trình
    ] }));
    expect(r.retakes.failed.map((c) => c.code)).toEqual(['A2']);
    expect(r.retakes.improving.map((c) => c.code)).toEqual(['D1']);
    const none = computeAnalytics(base({ curriculum: null, curriculum_courses: [], student_courses: [taken('a2', 'failed', '3')] }));
    expect(none.retakes.failed).toEqual([]);
  });

  it('reads official GPA from the myBK snapshot', () => {
    expect(officialGpa({ student: { gpa_10: '8,1', gpa_4: '3.3' }, updated_at: '2026-11-01' }))
      .toEqual({ gpa_10: 8.1, gpa_4: 3.3, updated_at: '2026-11-01' });
    expect(officialGpa({ student: { gpa_10: '7.25/10', gpa_4: '2.9/4.0' } }))
      .toEqual({ gpa_10: 7.25, gpa_4: 2.9, updated_at: null });
    expect(officialGpa({ student: { gpa_10: null } })).toBeNull();
    expect(officialGpa(undefined)).toBeNull();
  });
});
