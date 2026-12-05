// Tóm tắt độ bao phủ; không suy diễn chương trình nào áp dụng cho sinh viên.
const fs=require('fs'),path=require('path');
const root=path.resolve(__dirname,'..'),dir=path.join(root,'data/mybk-chi-tiet');
const source=JSON.parse(fs.readFileSync(path.join(root,'data/mybk-daihoc-chinhquy.json'),'utf8'));
const files=fs.readdirSync(dir).filter(x=>/^\d+\.json$/.test(x));const records=files.map(f=>JSON.parse(fs.readFileSync(path.join(dir,f),'utf8')).data);
const noGroups=records.filter(x=>!Array.isArray(x.subjectGroups)||x.subjectGroups.length===0);
const groups=records.flatMap(x=>x.subjectGroups||[]),rows=groups.flatMap(x=>x.details||[]);
const noCourse=records.filter(x=>!(x.subjectGroups||[]).some(g=>(g.details||[]).some(d=>d.subject?.code)));
const noPlan=records.filter(x=>!Array.isArray(x.teachingPlans)||x.teachingPlans.length===0);
const lines=['# Độ bao phủ CTĐT trực tiếp từ myBK','','Đếm dữ liệu nguồn; thiếu dữ liệu API không có nghĩa chương trình không tồn tại.','',`- Danh mục mục tiêu: ${source.items.length}.`,`- Bản chi tiết đã tải: ${records.length}.`,`- Bản chưa tải được: ${source.items.length-records.length}.`,`- Bản không có khối trong response: ${noGroups.length}.`,`- Bản không có môn trong các khối trong response: ${noCourse.length}.`,`- Bản không có kế hoạch học trong response: ${noPlan.length}.`,`- Tổng số khối trong response: ${groups.length}.`,`- Tổng số dòng môn trong các khối: ${rows.length}.`,'','## Các bản không có môn trong khối','','| ID nguồn | Mã chương trình | Năm |','| ---: | --- | ---: |',...noCourse.map(x=>`| ${x.id} | ${x.code||'—'} | ${x.applyForYear??'—'} |`),'','Dữ liệu trên là tập đang được tải; chạy lại công cụ sau khi tải xong để có kết quả cuối. Chưa đánh giá đúng sai các quy tắc hoặc đối chiếu API khác.'];
fs.writeFileSync(path.join(root,'docs/bao-cao-chi-tiet-mybk.md'),lines.join('\n')+'\n','utf8');
console.log(`Đã báo cáo ${records.length}/${source.items.length} bản; không có môn trong khối ${noCourse.length}, không có kế hoạch ${noPlan.length}.`);
