import { Workbook } from 'exceljs';
import { CourseResultStatus } from '../src/student/entities/student-course-result.entity';
import { MYBK_HEADERS, readMybkExcel } from '../src/student/mybk-excel';

async function createSheet(headers: readonly string[], rows: Record<string, string | number>[]) {
  const workbook = new Workbook();
  const sheet = workbook.addWorksheet('myBK');
  sheet.addRow([...headers]);
  for (const row of rows) sheet.addRow(headers.map(header => row[header] ?? ''));
  return Buffer.from(await workbook.xlsx.writeBuffer());
}

const entry = {
  'Mã sinh viên': 'synthetic',
  'Mã môn học': 'EX1001',
  'Khối kiến thức': '(16) DIEUKIEN_TOTNGHIEP',
  'Số tín chỉ': 0,
  'Số TC CTĐT': 132,
  'Điểm đạt': 1,
};

describe('myBK Excel template', () => {
  it('reads the columns by header and maps both special scores without retaining identifiers', async () => {
    const file = await createSheet([...MYBK_HEADERS].reverse(), [
      { ...entry, 'Điểm số': 12 },
      { ...entry, 'Mã môn học': 'EX1002', 'Điểm số': 21 },
      { ...entry, 'Mã môn học': 'EX1003', 'Điểm số': '3,5', 'Điểm đạt': 0, 'Điểm chữ': 'F' },
    ]);
    const result = await readMybkExcel(file);
    expect(result.totalCredits).toBe(132);
    expect(result.rows).toEqual([
      { code: 'EX1001', block: 'DIEUKIEN_TOTNGHIEP', credits: 0, status: CourseResultStatus.PASSED, score: null, letter_grade: null },
      { code: 'EX1002', block: 'DIEUKIEN_TOTNGHIEP', credits: 0, status: CourseResultStatus.PASSED, score: null, letter_grade: null },
      { code: 'EX1003', block: 'DIEUKIEN_TOTNGHIEP', credits: 0, status: CourseResultStatus.FAILED, score: '3.5', letter_grade: 'F' },
    ]);
  });

  it('rejects a missing or unknown template column', async () => {
    const file = await createSheet(MYBK_HEADERS.map(header => header === 'Điểm số' ? 'Khác' : header), [entry]);
    await expect(readMybkExcel(file)).rejects.toThrow('Thiếu cột: Điểm số');
  });
});
