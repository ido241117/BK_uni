import { Injectable, NotFoundException } from '@nestjs/common';
import { InjectRepository } from '@nestjs/typeorm';
import { In, Repository } from 'typeorm';
import { currentSemester } from '../common/semester';
import { Course } from '../course/entities/course.entity';
import { CourseRelation } from '../curriculum/entities/course-relation.entity';
import { CurriculumCourse } from '../curriculum/entities/curriculum-course.entity';
import { Curriculum } from '../curriculum/entities/curriculum.entity';
import { CourseOutlineRelation } from './entities/course-outline-relation.entity';
import { CourseOutline } from './entities/course-outline.entity';
import { pickOutlineForSemester } from './outline-format';

/** Thông tin một phiên bản (không kèm nội dung); các trường mô tả đọc từ `content`. */
export interface OutlineVersion {
  id: string;
  course_code: string;
  version: string;
  applies_from: string | null;
  source_id: string | null;
  source_code: string | null;
  source_updated_at: string | null;
  name_vi: string | null;
  name_en: string | null;
  credits: number | null;
  level_code: string | null;
  course_type_code: string | null;
  faculty_code: string | null;
}

export interface RelationDiff {
  related_course_code: string;
  outline_type: string | null;
  curriculum_type: string | null;
}

@Injectable()
export class OutlineService {
  constructor(
    @InjectRepository(CourseOutline) private readonly outlines: Repository<CourseOutline>,
    @InjectRepository(CourseOutlineRelation) private readonly outlineRelations: Repository<CourseOutlineRelation>,
    @InjectRepository(Course) private readonly courses: Repository<Course>,
    @InjectRepository(Curriculum) private readonly curricula: Repository<Curriculum>,
    @InjectRepository(CurriculumCourse) private readonly curriculumCourses: Repository<CurriculumCourse>,
    @InjectRepository(CourseRelation) private readonly relations: Repository<CourseRelation>,
  ) {}

  /** Các phiên bản đề cương, lọc theo id đề cương hoặc id môn. */
  private async versions(where: { id?: string; course_id?: string }): Promise<OutlineVersion[]> {
    const text = (path: string) => {
      const keys = path.split(',').map(key => `'${key}'`);
      return ['o.content', ...keys.slice(0, -1)].join(' -> ') + ` ->> ${keys.at(-1)}`;
    };
    const query = this.outlines.createQueryBuilder('o')
      .innerJoin('o.course', 'c')
      .select('o.id', 'id')
      .addSelect('c.code', 'course_code')
      .addSelect('o.version', 'version')
      .addSelect('o.applies_from::text', 'applies_from')
      .addSelect(text('source_id'), 'source_id')
      .addSelect(text('source_code'), 'source_code')
      .addSelect(text('updated_at'), 'source_updated_at')
      .addSelect(text('name,vi'), 'name_vi')
      .addSelect(text('name,en'), 'name_en')
      .addSelect(text('credits'), 'credits')
      .addSelect(text('level,code'), 'level_code')
      .addSelect(text('course_type,code'), 'course_type_code')
      .addSelect(text('faculty,code'), 'faculty_code');
    if (where.id) query.where('o.id = :id', { id: where.id });
    else query.where('o.course_id = :courseId', { courseId: where.course_id });
    const rows = await query.orderBy('o.applies_from', 'ASC', 'NULLS FIRST').addOrderBy('o.version', 'ASC')
      .getRawMany<Omit<OutlineVersion, 'credits'> & { credits: string | null }>();
    return rows.map(row => {
      const credits = row.credits === null ? NaN : Number(row.credits);
      return { ...row, credits: Number.isFinite(credits) ? credits : null };
    });
  }

  /** Nội dung và điều kiện môn theo đề cương của một phiên bản. */
  private async detail(version: OutlineVersion) {
    const [full, relations] = await Promise.all([
      this.outlines.createQueryBuilder('o').addSelect('o.content').where('o.id = :id', { id: version.id }).getOneOrFail(),
      this.outlineRelations.find({ where: { outline_id: version.id }, relations: { related_course: true } }),
    ]);
    const prerequisites = relations
      .map(item => ({ type: item.type, related_course_code: item.related_course.code }))
      .sort((a, b) => a.related_course_code.localeCompare(b.related_course_code));
    return { ...version, content: full.content, prerequisites };
  }

  /**
   * Đề cương của một môn: danh sách mọi phiên bản + bản áp dụng cho `semester` (mặc định học kỳ hiện tại)
   * kèm nội dung đầy đủ và điều kiện môn theo đề cương.
   */
  async findByCode(code: string, semester?: string) {
    const courseCode = code.trim().toUpperCase();
    const target = semester ?? currentSemester();
    const course = await this.courses.findOne({ where: { code: courseCode }, select: { id: true } });
    const versions = course ? await this.versions({ course_id: course.id }) : [];
    if (!versions.length) throw new NotFoundException(`Chưa có đề cương của môn ${courseCode}`);
    const picked = pickOutlineForSemester(versions, target);
    return { course_code: courseCode, semester: target, selected: picked ? await this.detail(picked) : null, versions };
  }

  /** Một phiên bản cụ thể (kèm nội dung và điều kiện môn), để xem lại bản cũ. */
  async findById(id: string) {
    const [version] = await this.versions({ id });
    if (!version) throw new NotFoundException('Không tìm thấy đề cương');
    return this.detail(version);
  }

  /**
   * Đối chiếu điều kiện môn của chương trình (`course_relations`) với điều kiện trong đề cương áp dụng cho
   * `semester`. Chỉ đọc: không sửa bên nào. Trả về các môn có khác biệt và các môn chưa có đề cương.
   */
  async discrepancies(curriculumId: string, semester?: string) {
    const curriculum = await this.curricula.findOne({ where: { id: curriculumId } });
    if (!curriculum) throw new NotFoundException('Không tìm thấy chương trình đào tạo');
    const target = semester ?? currentSemester();

    const courses = await this.curriculumCourses.find({ where: { curriculum_id: curriculumId }, relations: { course: true } });
    const codeById = new Map(courses.map(item => [item.course_id, item.course.code.trim().toUpperCase()]));
    const codes = [...new Set(codeById.values())];

    const relations = await this.relations.find({ where: { curriculum_id: curriculumId } });
    const curriculumMap = new Map<string, Map<string, string>>();
    relations.forEach(relation => {
      const course = codeById.get(relation.course_id);
      const related = codeById.get(relation.related_course_id);
      if (!course || !related) return;
      const map = curriculumMap.get(course) ?? new Map<string, string>();
      map.set(related, relation.type);
      curriculumMap.set(course, map);
    });

    const courseIds = [...codeById.keys()];
    const versions = courseIds.length
      ? await this.outlines.find({ where: { course_id: In(courseIds) }, select: { id: true, course_id: true, version: true, applies_from: true } })
      : [];
    const pickedByCode = new Map<string, CourseOutline>();
    for (const [courseId, code] of codeById) {
      const picked = pickOutlineForSemester(versions.filter(item => item.course_id === courseId), target);
      if (picked) pickedByCode.set(code, picked);
    }
    const pickedIds = [...pickedByCode.values()].map(item => item.id);
    const outlinePrerequisites = pickedIds.length
      ? (await this.outlineRelations.find({ where: { outline_id: In(pickedIds) }, relations: { related_course: true } }))
        .map(item => ({ outline_id: item.outline_id, type: item.type as string, related_course_code: item.related_course.code.toUpperCase() }))
      : [];

    const items: {
      course_code: string;
      outline: { id: string; version: string; applies_from: string | null };
      only_in_outline: RelationDiff[];
      only_in_curriculum: RelationDiff[];
      type_mismatch: RelationDiff[];
    }[] = [];
    let matching = 0;
    for (const code of codes.sort()) {
      const outline = pickedByCode.get(code);
      if (!outline) continue;
      const fromOutline = new Map<string, string>();
      outlinePrerequisites
        .filter(item => item.outline_id === outline.id)
        .forEach(item => { if (!fromOutline.has(item.related_course_code)) fromOutline.set(item.related_course_code, item.type); });
      const fromCurriculum = curriculumMap.get(code) ?? new Map<string, string>();

      const onlyInOutline: RelationDiff[] = [];
      const typeMismatch: RelationDiff[] = [];
      fromOutline.forEach((type, related) => {
        if (!fromCurriculum.has(related)) onlyInOutline.push({ related_course_code: related, outline_type: type, curriculum_type: null });
        else if (fromCurriculum.get(related) !== type) {
          typeMismatch.push({ related_course_code: related, outline_type: type, curriculum_type: fromCurriculum.get(related)! });
        }
      });
      const onlyInCurriculum: RelationDiff[] = [...fromCurriculum.entries()]
        .filter(([related]) => !fromOutline.has(related))
        .map(([related, type]) => ({ related_course_code: related, outline_type: null, curriculum_type: type }));

      if (onlyInOutline.length || onlyInCurriculum.length || typeMismatch.length) {
        items.push({
          course_code: code,
          outline: { id: outline.id, version: outline.version, applies_from: outline.applies_from },
          only_in_outline: onlyInOutline,
          only_in_curriculum: onlyInCurriculum,
          type_mismatch: typeMismatch,
        });
      } else {
        matching += 1;
      }
    }

    return {
      curriculum: { id: curriculum.id, code: curriculum.code },
      semester: target,
      summary: {
        courses: codes.length,
        with_outline: pickedByCode.size,
        matching,
        different: items.length,
      },
      courses_without_outline: codes.filter(code => !pickedByCode.has(code)).sort(),
      items,
    };
  }
}
