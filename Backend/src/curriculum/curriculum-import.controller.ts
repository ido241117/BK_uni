import { BadRequestException, Body, Controller, HttpCode, Post } from '@nestjs/common';
import { RateGroup } from '../auth/guards/identity-throttle.guard';
import { AdminOnly } from '../auth/decorators/access.decorator';
import { CurriculumImportService } from './curriculum-import.service';

export const CURRICULUM_IMPORT_PATH = 'curricula/import';

@Controller(CURRICULUM_IMPORT_PATH)
@AdminOnly()
@RateGroup('adminImport')
export class CurriculumImportController {
  constructor(private readonly importer: CurriculumImportService) {}

  @Post('preview')
  @HttpCode(200)
  preview(@Body() document: unknown) {
    return this.importer.preview(document);
  }

  @Post('commit')
  @HttpCode(200)
  commit(@Body() body: { document?: unknown; revision?: unknown } | undefined) {
    if (!body?.document) throw new BadRequestException('Thiếu tài liệu CTĐT.');
    return this.importer.import(body.document, body.revision);
  }
}
