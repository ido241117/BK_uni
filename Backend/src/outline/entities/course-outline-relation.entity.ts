import { Entity, JoinColumn, ManyToOne, PrimaryColumn } from 'typeorm';
import { Course } from '../../course/entities/course.entity';
import { CourseRelationType } from '../../curriculum/enum/course-relation-type';
import { CourseOutline } from './course-outline.entity';

/** Điều kiện môn do đề cương khai, để đối chiếu với quan hệ môn của CTĐT. Hai nguồn không ghi đè nhau. */
@Entity('course_outline_relations')
export class CourseOutlineRelation {
  @PrimaryColumn({ type: 'uuid' })
  outline_id!: string;

  @ManyToOne(() => CourseOutline, outline => outline.relations, { onDelete: 'CASCADE' })
  @JoinColumn({ name: 'outline_id' })
  outline!: CourseOutline;

  @PrimaryColumn({ type: 'uuid' })
  related_course_id!: string;

  @ManyToOne(() => Course, { onDelete: 'CASCADE' })
  @JoinColumn({ name: 'related_course_id' })
  related_course!: Course;

  @PrimaryColumn({ type: 'enum', enum: CourseRelationType, enumName: 'relation_type' })
  type!: CourseRelationType;
}
