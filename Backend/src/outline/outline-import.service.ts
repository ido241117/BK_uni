import { BadRequestException, Injectable } from '@nestjs/common';
import { DataSource, EntityManager, In } from 'typeorm';
import { Course } from '../course/entities/course.entity';
import { CourseRelationType } from '../curriculum/enum/course-relation-type';
import { CourseOutlineRelation } from './entities/course-outline-relation.entity';
import { CourseOutline } from './entities/course-outline.entity';
import { outlineHash } from './outline-hash';
import { validateDocumentHeader, validateOutline, type OutlineDocument, type ValidOutline } from './outline-format';

/** Một đề cương bị bỏ qua (hoặc bị bỏ bớt quan hệ) và lý do. */
export interface OutlineImportIssue {
  index: number;
  course_code: string | null;
  version: string | null;
  errors: string[];
}

/** Kết quả chỉ trả về lúc nhập, không lưu (quyết định 09/12/2026). */
export interface OutlineImportResult {
  received: number;
  created: number;
  updated: number;
  unchanged: number;
  skipped: number;
  issues: OutlineImportIssue[];
}

const CHUNK = 200;
/** Khóa advisory (số cố định) dành riêng cho việc nhập đề cương. */
export const OUTLINE_IMPORT_LOCK = 7_420_001;

const chunks = <T>(list: T[], size: number): T[][] =>
  Array.from({ length: Math.ceil(list.length / size) }, (_, index) => list.slice(index * size, (index + 1) * size));

type Entry = {
  index: number;
  outline: ValidOutline;
  courseId: string;
  content: object;
  hash: string;
  relations: { related_course_id: string; type: CourseRelationType }[];
};

/**
 * Nhập tệp `bkuni.course-outlines` (UC12). Dùng chung cho API (Admin) và dòng lệnh.
 *
 * - Khóa của một đề cương là (môn, version): chưa có thì tạo, nội dung khác thì cập nhật, giống hệt thì giữ nguyên.
 * - Chỉ thêm/cập nhật; không xóa đề cương vắng mặt trong tệp, không sửa `courses` hay `course_relations`.
 * - Đề cương không hợp lệ hoặc có mã môn chưa có trong danh mục bị bỏ qua và ghi lý do vào `issues`.
 *   Điều kiện môn trỏ tới môn chưa có, hoặc không rõ loại, bị bỏ và cũng ghi vào `issues`.
 * - `content` lưu bản có định dạng nếu tệp có (`content_rich`), không thì bản thường.
 * - Cả tệp chạy trong một giao dịch.
 */
@Injectable()
export class OutlineImportService {
  constructor(private readonly dataSource: DataSource) {}

  async importDocument(document: OutlineDocument): Promise<OutlineImportResult> {
    const headerErrors = validateDocumentHeader(document);
    if (headerErrors.length) throw new BadRequestException(headerErrors.join('; '));

    const issues: OutlineImportIssue[] = [];
    const valid: { index: number; outline: ValidOutline }[] = [];
    const keys = new Set<string>();
    document.outlines.forEach((raw, index) => {
      const { outline, errors } = validateOutline(raw);
      const record = raw && typeof raw === 'object' ? raw as Record<string, unknown> : {};
      if (!outline) {
        issues.push({
          index,
          course_code: typeof record.course_code === 'string' ? record.course_code : null,
          version: typeof record.version === 'string' ? record.version : null,
          errors,
        });
        return;
      }
      const key = `${outline.course_code}@${outline.version}`;
      if (keys.has(key)) {
        issues.push({ index, course_code: outline.course_code, version: outline.version,
          errors: [`Trùng mã môn + version trong cùng tệp (${key}); giữ bản xuất hiện trước`] });
        return;
      }
      keys.add(key);
      valid.push({ index, outline });
    });

    return this.dataSource.transaction(async manager => {
      // Hai lần nhập song song cùng thấy "chưa có" rồi cùng INSERT một (môn, version): tuần tự hóa bằng khóa.
      await manager.query('SELECT pg_advisory_xact_lock($1)', [OUTLINE_IMPORT_LOCK]);
      const courseIds = await this.courseIds(manager, valid.flatMap(({ outline }) => [
        outline.course_code, ...outline.prerequisites.map(item => item.related_course_code),
      ]));

      const entries: Entry[] = [];
      for (const { index, outline } of valid) {
        const courseId = courseIds.get(outline.course_code);
        const issue = { index, course_code: outline.course_code, version: outline.version };
        if (!courseId) {
          issues.push({ ...issue, errors: ['Mã môn chưa có trong danh mục'] });
          continue;
        }
        const dropped: string[] = [];
        const relations = new Map<string, { related_course_id: string; type: CourseRelationType }>();
        for (const item of outline.prerequisites) {
          const relatedId = courseIds.get(item.related_course_code);
          if (!relatedId || !item.type || relatedId === courseId) {
            dropped.push(item.related_course_code);
            continue;
          }
          const type = item.type as CourseRelationType;
          relations.set(`${relatedId}:${type}`, { related_course_id: relatedId, type });
        }
        if (dropped.length) {
          issues.push({ ...issue, errors: [`Bỏ điều kiện môn không xác định được: ${[...new Set(dropped)].join(', ')}`] });
        }
        const content = outline.content_rich ?? outline.content;
        entries.push({ index, outline, courseId, content, hash: outlineHash(content), relations: [...relations.values()] });
      }

      const existing = await this.existing(manager, [...new Set(entries.map(entry => entry.courseId))]);
      const key = (entry: Entry) => `${entry.courseId}@${entry.outline.version}`;
      const toCreate = entries.filter(entry => !existing.has(key(entry)));
      const toUpdate = entries
        .map(entry => ({ entry, current: existing.get(key(entry)) }))
        .filter((item): item is { entry: Entry; current: { id: string; content_hash: string } } =>
          !!item.current && item.current.content_hash !== item.entry.hash);

      const row = (entry: Entry) => ({
        course_id: entry.courseId,
        version: entry.outline.version,
        applies_from: entry.outline.applies_from,
        content: entry.content,
        content_hash: entry.hash,
      });
      const relations: { outline_id: string; related_course_id: string; type: CourseRelationType }[] = [];
      for (const part of chunks(toCreate, CHUNK)) {
        const result = await manager.insert(CourseOutline, part.map(row));
        part.forEach((entry, index) => {
          const id = result.identifiers[index].id as string;
          entry.relations.forEach(item => relations.push({ ...item, outline_id: id }));
        });
      }
      for (const { entry, current } of toUpdate) {
        await manager.update(CourseOutline, { id: current.id }, row(entry));
        entry.relations.forEach(item => relations.push({ ...item, outline_id: current.id }));
      }
      for (const ids of chunks(toUpdate.map(item => item.current.id), 1000)) {
        await manager.delete(CourseOutlineRelation, { outline_id: In(ids) });
      }
      for (const part of chunks(relations, 500)) await manager.insert(CourseOutlineRelation, part);

      return {
        received: document.outlines.length,
        created: toCreate.length,
        updated: toUpdate.length,
        unchanged: entries.length - toCreate.length - toUpdate.length,
        skipped: document.outlines.length - entries.length,
        issues: issues.sort((a, b) => a.index - b.index),
      };
    });
  }

  /** Mã môn (viết hoa) -> id trong danh mục. */
  private async courseIds(manager: EntityManager, codes: string[]) {
    const result = new Map<string, string>();
    for (const part of chunks([...new Set(codes)], 1000)) {
      const rows = await manager.find(Course, { where: { code: In(part) }, select: { id: true, code: true } });
      rows.forEach(course => result.set(course.code.toUpperCase(), course.id));
    }
    return result;
  }

  /** (course_id@version) -> bản đang có. */
  private async existing(manager: EntityManager, courseIds: string[]) {
    const result = new Map<string, { id: string; content_hash: string }>();
    for (const part of chunks(courseIds, 1000)) {
      const rows = await manager.find(CourseOutline, {
        where: { course_id: In(part) },
        select: { id: true, course_id: true, version: true, content_hash: true },
      });
      rows.forEach(item => result.set(`${item.course_id}@${item.version}`, { id: item.id, content_hash: item.content_hash }));
    }
    return result;
  }
}
