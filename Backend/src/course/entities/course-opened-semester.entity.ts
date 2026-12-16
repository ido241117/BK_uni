import { Entity, JoinColumn, ManyToOne, PrimaryColumn } from 'typeorm';
import { Course } from './course.entity';

@Entity('course_offerings')
export class CourseOpenedSemester {
  @PrimaryColumn({ type: 'uuid' })
  course_id!: string;

  @ManyToOne(() => Course, { onDelete: 'CASCADE' })
  @JoinColumn({ name: 'course_id', foreignKeyConstraintName: 'FK_opened_semester_course' })
  course!: Course;

  @PrimaryColumn({
    name: 'semester',
    type: 'smallint',
    transformer: {
      to: (value: string | undefined) => value === undefined ? undefined : Number(value),
      from: (value: number) => String(value),
    },
  })
  semester_code!: string;
}
