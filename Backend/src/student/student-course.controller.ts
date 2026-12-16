import { BadRequestException, Body, Controller, Get, HttpCode, ParseUUIDPipe, Post, Put, Req, UploadedFile, UseInterceptors } from '@nestjs/common';
import { FileInterceptor } from '@nestjs/platform-express';
import { RateGroup } from '../auth/guards/identity-throttle.guard';
import { SignedIn } from '../auth/decorators/access.decorator';
import { AuthenticatedRequest } from '../auth/types/authenticated-request';
import { BulkUpsertStudentCoursesDto } from './dto/bulk-upsert-student-courses.dto';
import { StudentProgressService } from './student-progress.service';

const upload = () => FileInterceptor('file', { limits: { files: 1, fileSize: 5 * 1024 * 1024 } });
type ExcelUpload = { buffer: Buffer; originalname: string };

function fileBuffer(file?: ExcelUpload): Buffer {
  if (!file?.buffer?.length || !file.originalname.toLowerCase().endsWith('.xlsx')) {
    throw new BadRequestException('Hãy chọn một tệp .xlsx tải từ myBK.');
  }
  return file.buffer;
}

@Controller('student-courses')
export class StudentCourseController {
  constructor(private readonly progress: StudentProgressService) {}

  @Get('me')
  @SignedIn()
  list(@Req() req: AuthenticatedRequest) {
    return this.progress.list(req.user.id);
  }

  @Put('me')
  @SignedIn()
  adjust(@Req() req: AuthenticatedRequest, @Body() dto: BulkUpsertStudentCoursesDto) {
    return this.progress.adjust(req.user.id, dto);
  }

  @Post('me/mybk/preview')
  @HttpCode(200)
  @SignedIn()
  @RateGroup('excel')
  @UseInterceptors(upload())
  preview(@Req() req: AuthenticatedRequest, @UploadedFile() file?: ExcelUpload) {
    return this.progress.previewExcel(req.user.id, fileBuffer(file));
  }

  @Post('me/mybk/import')
  @HttpCode(200)
  @SignedIn()
  @RateGroup('excel')
  @UseInterceptors(upload())
  importExcel(
    @Req() req: AuthenticatedRequest,
    @Body('curriculum_id', ParseUUIDPipe) curriculumId: string,
    @UploadedFile() file?: ExcelUpload,
  ) {
    return this.progress.importExcel(req.user.id, fileBuffer(file), curriculumId);
  }
}
