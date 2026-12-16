import { Entity, JoinColumn, ManyToOne, PrimaryColumn } from 'typeorm';
import { CourseRelationType } from '../enum/course-relation-type';
import { CurriculumCourse } from './curriculum-course.entity';

@Entity('course_relations')
export class CourseRelation {
  @PrimaryColumn({ type: 'uuid' })
  curriculum_id!: string;

  @PrimaryColumn({ type: 'uuid' })
  course_id!: string;

  @PrimaryColumn({ type: 'uuid' })
  related_course_id!: string;

  @PrimaryColumn({ type: 'enum', enum: CourseRelationType, enumName: 'relation_type' })
  type!: CourseRelationType;

  @ManyToOne(() => CurriculumCourse, { onDelete: 'CASCADE' })
  @JoinColumn([
    { name: 'curriculum_id', referencedColumnName: 'curriculum_id', foreignKeyConstraintName: 'FK_course_relation_course' },
    { name: 'course_id', referencedColumnName: 'course_id', foreignKeyConstraintName: 'FK_course_relation_course' },
  ])
  curriculum_course!: CurriculumCourse;

  @ManyToOne(() => CurriculumCourse, { onDelete: 'CASCADE' })
  @JoinColumn([
    { name: 'curriculum_id', referencedColumnName: 'curriculum_id', foreignKeyConstraintName: 'FK_course_relation_related' },
    { name: 'related_course_id', referencedColumnName: 'course_id', foreignKeyConstraintName: 'FK_course_relation_related' },
  ])
  related_curriculum_course!: CurriculumCourse;
}
