import { BadRequestException } from '@nestjs/common';
import { Workbook } from 'exceljs';
import { CourseResultStatus } from './entities/student-course-result.entity';

export const MYBK_HEADERS = [
  'Stt', 'Mã sinh viên', 'Mã lớp', 'Mã học kỳ', 'Số TC CTĐT', 'Số TCTL', 'Khối kiến thức',
  'BB/TC', 'Số TC Y/c', 'Số MH Y/c', 'Số TC Đạt', 'Số MH Đạt', 'Mã môn học', 'Tên môn học',
  'Số tín chỉ', 'Điểm số', 'Điểm chữ', 'Điểm đạt', 'Xét TCTD', 'Cập nhật cuối', 'Ghi chú',
] as const;

export interface MybkExcelRow {
  code: string;
  block: string;
  credits: number;
  status: CourseResultStatus.PASSED | CourseResultStatus.FAILED;
  score: string | null;
  letter_grade: string | null;
}

export async function readMybkExcel(file: Buffer): Promise<{ rows: MybkExcelRow[]; totalCredits: number | null }> {
  const workbook = new Workbook();
  try {
    await workbook.xlsx.load(new Uint8Array(file).buffer);
  } catch {
    throw new BadRequestException('Không đọc được tệp Excel .xlsx của myBK.');
  }
  const sheet = workbook.worksheets[0];
  if (!sheet || workbook.worksheets.length !== 1 || sheet.rowCount > 5000) {
    throw new BadRequestException('Tệp myBK phải có một trang tính với tối đa 5.000 dòng.');
  }
  const header = sheet.getRow(1);
  const columns = new Map<string, number>();
  const errors: string[] = [];
  header.eachCell((cell, column) => {
    const name = cell.text.trim().normalize('NFC');
    if (!MYBK_HEADERS.some(expected => expected === name)) errors.push('Cột không hợp lệ ở vị trí ' + column);
    else if (columns.has(name)) errors.push('Cột bị lặp: ' + name);
    else columns.set(name, column);
  });
  for (const name of MYBK_HEADERS) {
    if (!columns.has(name)) errors.push('Thiếu cột: ' + name);
  }
  if (errors.length) throw new BadRequestException(errors.join('. '));

  const rows: MybkExcelRow[] = [];
  const totals = new Set<number>();
  for (let index = 2; index <= sheet.rowCount; index++) {
    const row = sheet.getRow(index);
    const get = (name: typeof MYBK_HEADERS[number]) => row.getCell(columns.get(name)!).text.trim();
    const total = get('Số TC CTĐT');
    if (/^\d+(?:[.,]0+)?$/.test(total)) totals.add(Number(total.replace(',', '.')));
    const code = get('Mã môn học').toUpperCase();
    if (!code) continue;
    const block = /^\(\d+\)\s*([A-Z0-9_]+)\b/.exec(get('Khối kiến thức'))?.[1];
    const creditText = get('Số tín chỉ');
    const scoreText = get('Điểm số').replace(',', '.');
    const passed = get('Điểm đạt');
    if (!scoreText && !passed) continue;
    const credits = Number(creditText);
    const score = Number(scoreText);
    const special = score === 12 || score === 21;
    const letter = get('Điểm chữ');
    if (!/^[A-Z0-9_-]{1,20}$/.test(code) || !block || !/^\d+$/.test(creditText)
      || (!special && scoreText && (!/^\d+(\.\d{1,2})?$/.test(scoreText) || score > 10))
      || (!special && passed !== '0' && passed !== '1') || (!special && letter.length > 3)) {
      throw new BadRequestException('Dữ liệu môn học không hợp lệ ở dòng ' + index + '.');
    }
    if (!scoreText && passed === '0') continue;
    rows.push({
      code, block, credits,
      status: special || passed === '1' ? CourseResultStatus.PASSED : CourseResultStatus.FAILED,
      score: special || !scoreText ? null : String(score),
      letter_grade: special || !letter ? null : letter,
    });
  }
  if (!rows.length) throw new BadRequestException('Tệp không có kết quả học tập để nhập.');
  return { rows, totalCredits: totals.size === 1 ? [...totals][0] : null };
}

