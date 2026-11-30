import { Column, Entity, JoinColumn, ManyToOne, Unique } from 'typeorm';
import { BaseEntityCustom } from '../../common/entities/base-custom.entity';
import { Course } from '../../course/entities/course.entity';
import { CourseGroup } from '../../curriculum/entities/course-group.entity';
import { User } from '../../user/entities/user.entity';
import { StudentCourseStatus } from '../enum/student-course-status';

/**
 * Một môn của một sinh viên: nguồn dữ liệu duy nhất về tiến độ (trang Môn học, trang Gợi ý, bộ giải đều đọc từ đây).
 * Nhập file myBK chỉ là một cách ghi vào bảng này (trạng thái, điểm); sinh viên sửa ở nút Hiệu chỉnh.
 */
@Entity('student_courses')
@Unique('UQ_student_course', ['user_id', 'course_id'])
export class StudentCourse extends BaseEntityCustom {
  @Column({ type: 'uuid' })
  user_id!: string;

  @ManyToOne(() => User, { onDelete: 'CASCADE' })
  @JoinColumn({ name: 'user_id', foreignKeyConstraintName: 'FK_student_course_user' })
  user!: User;

  @Column({ type: 'uuid' })
  course_id!: string;

  @ManyToOne(() => Course, { onDelete: 'CASCADE' })
  @JoinColumn({ name: 'course_id', foreignKeyConstraintName: 'FK_student_course_course' })
  course!: Course;

  @Column({ type: 'enum', enum: StudentCourseStatus, enumName: 'student_course_status_enum', default: StudentCourseStatus.NOT_STARTED })
  status!: StudentCourseStatus;

  /** Ghi chú riêng của sinh viên cho môn này (22/11). */
  @Column({ type: 'text', nullable: true })
  note!: string | null;

  /**
   * T46 (22/11): khối sinh viên chọn để tính môn này vào; null = theo chương trình.
   * Khối "Bắt buộc" do backend suy ra (không có dòng trong course_groups) dùng `counted_as_required`.
   */
  @Column({ type: 'uuid', nullable: true })
  counted_group_id!: string | null;

  @ManyToOne(() => CourseGroup, { nullable: true, onDelete: 'SET NULL' })
  @JoinColumn({ name: 'counted_group_id', foreignKeyConstraintName: 'FK_student_course_counted_group' })
  counted_group!: CourseGroup | null;

  @Column({ type: 'boolean', default: false })
  counted_as_required!: boolean;

  /** Điểm hệ 10 như myBK ghi (vd "8.5"; "12" miễn, "21" đạt), lấy khi nhập file myBK. */
  @Column({ type: 'varchar', length: 10, nullable: true })
  score!: string | null;

  /** Điểm chữ như myBK ghi (vd "B+"). */
  @Column({ type: 'varchar', length: 5, nullable: true })
  letter_grade!: string | null;

  /**
   * Đã từng đạt môn này (file myBK ghi đạt, hoặc sinh viên khai Đã hoàn thành). Môn này mà đang "Đang học" là
   * học cải thiện: bộ giải coi như đã đạt, rớt vẫn giữ điểm cũ (24/11).
   */
  @Column({ type: 'boolean', default: false })
  passed_before!: boolean;
}
