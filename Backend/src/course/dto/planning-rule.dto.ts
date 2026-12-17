import { ApiProperty, ApiPropertyOptional } from '@nestjs/swagger';
import { IsBoolean, IsIn, IsOptional, IsString, ValidateIf } from 'class-validator';

export const GRADUATION_KINDS = ['internship', 'specialized_project', 'thesis'] as const;
export type GraduationKind = (typeof GRADUATION_KINDS)[number];

/**
 * Quy tắc xếp lịch của một môn: loại học phần tốt nghiệp (mốc tín chỉ QĐ 285 khi đăng ký)
 * và môn không học được ở học kỳ hè. Môn thuộc khối Tốt nghiệp của CTĐT bắt buộc có loại.
 */
export class UpdatePlanningRuleDto {
  @ApiProperty({ enum: GRADUATION_KINDS, nullable: true, description: '`null` nếu không phải học phần tốt nghiệp' })
  @ValidateIf((_dto, value) => value !== null)
  @IsIn(GRADUATION_KINDS)
  graduation_kind!: GraduationKind | null;

  @ApiProperty({ description: 'Môn không mở ở học kỳ hè' })
  @IsBoolean()
  summer_excluded!: boolean;
}

export class PlanningRuleQueryDto {
  @ApiPropertyOptional({ example: 'CO3335,CO4337', description: 'Mã môn, cách nhau bằng dấu phẩy (tối đa 500)' })
  @IsOptional()
  @IsString()
  codes?: string;
}
