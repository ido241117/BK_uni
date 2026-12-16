import { Column, Entity, JoinColumn, ManyToOne, PrimaryColumn } from 'typeorm';
import { Course } from '../../course/entities/course.entity';
import { StudentProfile } from './student-profile.entity';

export enum CourseResultStatus {
  IN_PROGRESS = 'in_progress',
  PASSED = 'passed',
  FAILED = 'failed',
}

@Entity('student_course_results')
export class StudentCourseResult {
  @PrimaryColumn({ type: 'uuid' })
  user_id!: string;

  @ManyToOne(() => StudentProfile, { onDelete: 'CASCADE' })
  @JoinColumn({ name: 'user_id' })
  profile!: StudentProfile;

  @PrimaryColumn({ type: 'uuid' })
  course_id!: string;

  @ManyToOne(() => Course, { onDelete: 'RESTRICT' })
  @JoinColumn({ name: 'course_id' })
  course!: Course;

  @Column({ type: 'enum', enum: CourseResultStatus, enumName: 'course_status' })
  status!: CourseResultStatus;

  @Column({ type: 'numeric', precision: 4, scale: 2, nullable: true,
    transformer: { to: (value: string | null) => value, from: (value: string | number | null) => value == null ? null : String(Number(value)) },
  })
  score!: string | null;

  @Column({ type: 'varchar', length: 3, nullable: true })
  letter_grade!: string | null;
}
