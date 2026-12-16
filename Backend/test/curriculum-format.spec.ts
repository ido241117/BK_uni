import { parseCurriculumFile } from '../src/curriculum/curriculum-format';
import { CourseRelationType } from '../src/curriculum/enum/course-relation-type';

function validFile() {
  return {
    format: 'bkuni.curriculum',
    format_version: 1,
    curriculum: {
      code: 'TEST-2026', name: 'Chương trình thử', cohort: 2026, duration_years: 4,
      min_semester_credits: 11, max_semester_credits: 24,
    },
    courses: [
      { code: 'EX1001', name: 'Môn A', credits: 3 },
      { code: 'EX1002', name: 'Môn B', credits: 3 },
      { code: 'EX1003', name: 'Điều kiện', credits: 0 },
    ],
    knowledge_blocks: [
      { name: 'Cơ sở ngành A', code: 'COSONGANH', course_codes: ['EX1001'] },
      { name: 'Cơ sở ngành B', code: 'COSONGANH', course_codes: ['EX1002'] },
      { name: 'Điều kiện', code: 'DIEUKIEN_TOTNGHIEP', course_codes: ['EX1003'] },
    ],
    specializations: [],
    elective_groups: [{ name: 'Tự chọn', scope: 'listed', required_count: 1, course_codes: ['EX1002'] }],
    relations: [],
  };
}

function returnedErrors(document: unknown): string[] {
  try {
    parseCurriculumFile(document);
  } catch (error) {
    return (error as { getResponse(): { message: string[] } }).getResponse().message;
  }
  throw new Error('Expected validation to reject the document');
}

describe('bkuni.curriculum v1', () => {
  it('keeps repeated source block codes distinct and defaults optional fields', () => {
    const result = parseCurriculumFile(validFile());
    expect(result.knowledge_blocks.map(item => item.code)).toEqual(['COSONGANH', 'COSONGANH', 'DIEUKIEN_TOTNGHIEP']);
    expect(result.courses[0].recommended_year).toBeNull();
    expect(result.elective_groups[0].required_credits).toBeNull();
    expect(result.curriculum.specialization_required).toBe(false);
  });

  it('reports multiple independent content errors', () => {
    const file = validFile();
    file.knowledge_blocks[2].course_codes.push('EX1001', 'UNKNOWN');
    file.elective_groups[0].required_count = 3;
    const errors = returnedErrors(file);
    expect(errors).toEqual(expect.arrayContaining([
      expect.stringContaining('UNKNOWN'),
      expect.stringContaining('0 tín chỉ'),
      expect.stringContaining('không đủ môn'),
    ]));
  });

  it('permits parallel corequisites and rejects a cycle with a strict step', () => {
    const file = validFile();
    const relations = [
      { course_code: 'EX1001', related_course_code: 'EX1002', type: CourseRelationType.COREQUISITE },
      { course_code: 'EX1002', related_course_code: 'EX1001', type: CourseRelationType.COREQUISITE },
    ];
    expect(parseCurriculumFile({ ...file, relations }).relations).toEqual(relations);
    relations[0].type = CourseRelationType.PRIOR;
    expect(returnedErrors({ ...file, relations })).toEqual([expect.stringContaining('chu trình')]);
  });
});
