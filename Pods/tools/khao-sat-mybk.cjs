// Đọc cấu trúc API myBK từ một token do chủ tài khoản cung cấp cục bộ.
// Không in token, nội dung hồ sơ hoặc bảng điểm; không ghi dữ liệu sinh viên.
const fs = require('fs');
const path = require('path');
const { createRequire } = require('module');
const root = path.resolve(__dirname, '..');
const req = createRequire(path.resolve(root, '../Backend/package.json'));
const envPath = path.join(root, '.env.mybk.local');
let student, headers;
async function request(label, pathname, method='GET', body) {
  const response = await fetch(`https://mybk.hcmut.edu.vn${pathname}`, {method, headers, ...(body === undefined ? {} : {body: JSON.stringify(body)}), signal: AbortSignal.timeout(20000)});
  if (!response.ok) {console.log(`${label}: HTTP ${response.status}`); return null;}
  const result = await response.json();
  const data = result.data;
  console.log(`${label}: code=${String(result.code)}; ${Array.isArray(data) ? `danh sách ${data.length} dòng` : data && typeof data === 'object' ? `object có ${Object.keys(data).length} trường` : 'không có object/danh sách'}`);
  if (data && typeof data === 'object' && !Array.isArray(data)) console.log(`  Các trường: ${Object.keys(data).sort().join(', ')}`);
  if (Array.isArray(data) && data.length && typeof data[0] === 'object') console.log(`  Trường dòng đầu: ${Object.keys(data[0]).sort().join(', ')}`);
  return result;
}
async function main() {
  let value = '';
  if (process.argv.includes('--stdin')) {
    const readline = require('readline');
    const reader = readline.createInterface({input:process.stdin,terminal:false});
    for await (const line of reader) {value=line;break;}
    reader.close();
  } else if (fs.existsSync(envPath)) value = req('dotenv').parse(fs.readFileSync(envPath)).MYBK_TOKEN;
  const token = String(value || '').trim().replace(/^Bearer\s+/i, '');
  if (!token) throw new Error('Thiếu token');
  let payload;
  try {payload=JSON.parse(Buffer.from(token.split('.')[1], 'base64url').toString('utf8'));}
  catch {throw new Error('Token không đúng định dạng JWT');}
  student=String(payload.sub || '').trim();
  if (!student) throw new Error('Token không có mã sinh viên');
  headers={accept:'application/json',authorization:token,'content-type':'application/json','accept-language':'vi'};
  const info = await request('Thông tin sinh viên', '/api/v1/student/get-student-info?null');
  await request('Thông tin chương trình', '/api/share/ket-qua-hoc-tap/thong-tin-mo-ta-ctdt/v2?tuychon=VIEWONLINE', 'POST', 'MYSEF');
  for (const mode of ['BANGDIEM_HOCKY','BANGDIEM_MONHOC']) await request(mode, `/api/share/ket-qua-hoc-tap/danh-sach-diem-hoc-ky-mon-hoc/v2?tuychon=${mode}`, 'POST', student);
  const progress=await request('Môn và khối tiến độ CTĐT', '/api/share/ket-qua-hoc-tap/danh-sach-mon-hoc-ctdt/v2', 'POST', student);
  if (Array.isArray(progress?.data)) {
    const rows=progress.data;
    const groups=new Map();
    for(const row of rows){const key=String(row.khoikienthucid??'');if(key&&!groups.has(key))groups.set(key,{name:String(row.tenkhoikienthuc||''),type:String(row.loaikhoikienthuc||'').replace(/<[^>]*>/g,''),credits:row.tcyeucau});}
    console.log(`  Số khối phân biệt: ${groups.size}; số mã môn phân biệt: ${new Set(rows.map(x=>x.mamonhoc).filter(Boolean)).size}`);
    for(const g of groups.values())console.log(`  Khối: ${g.name} | ${g.type} | tín chỉ yêu cầu: ${g.credits}`);
  }
  await request('Môn ngoài CTĐT', '/api/share/ket-qua-hoc-tap/danh-sach-mon-hoc-ngoai-/v2?tuychon=VIEW_CTDT_SINHVIEN', 'POST', student);
  const arg=process.argv.find(x=>x.startsWith('--semester='));
  if(arg && info?.data?.id){const semester=arg.slice('--semester='.length);if(!/^\d{5}$/.test(semester))throw new Error('Mã kỳ không hợp lệ');await request('Thời khóa biểu kỳ được chọn',`/api/v1/student/schedule?studentId=${encodeURIComponent(info.data.id)}&semesterYear=${semester}&null`);}
}
main().catch(e=>{console.error('Không gọi được myBK:',e.name);process.exitCode=1});
