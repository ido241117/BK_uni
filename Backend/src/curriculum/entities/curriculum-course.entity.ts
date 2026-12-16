import { Column, Entity, JoinColumn, ManyToOne, PrimaryColumn } from 'typeorm';
import { Course } from '../../course/entities/course.entity';
import { Curriculum } from './curriculum.entity';

@Entity('curriculum_courses')
export class CurriculumCourse {
  @PrimaryColumn({ type: 'uuid' })
  curriculum_id!: string;

  @ManyToOne(() => Curriculum, { onDelete: 'CASCADE' })
  @JoinColumn({ name: 'curriculum_id', foreignKeyConstraintName: 'FK_curriculum_course_curriculum' })
  curriculum!: Curriculum;

  @PrimaryColumn({ type: 'uuid' })
  course_id!: string;

  @ManyToOne(() => Course, { onDelete: 'RESTRICT' })
  @JoinColumn({ name: 'course_id', foreignKeyConstraintName: 'FK_curriculum_course_course' })
  course!: Course;

  /** Năm khuyến nghị; `null` với môn trong pool tự chọn (không xếp kỳ cố định). */
  @Column({ type: 'smallint', nullable: true })
  recommended_year!: number | null;

  /** Học kỳ khuyến nghị; `null` với môn trong pool tự chọn. */
  @Column({ type: 'smallint', nullable: true })
  recommended_term!: number | null;
}
