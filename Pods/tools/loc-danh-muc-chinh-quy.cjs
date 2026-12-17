// Lọc đúng bậc DH và hình thức CQ từ bản tải trực tiếp myBK; giữ nguyên program.
const fs=require('fs'),path=require('path');
const data=path.resolve(__dirname,'../data');
const raw=JSON.parse(fs.readFileSync(path.join(data,'mybk-curricula-catalog.json'),'utf8'));
const items=raw.items.filter(x=>x.trainingLevel?.code==='DH' && x.trainingType?.code==='CQ');
const counts={};for(const x of items){const k=x.program?.code||'UNKNOWN';counts[k]=(counts[k]||0)+1;}
const result={source:raw.source,fetched_at:raw.fetched_at,filter:{trainingLevel:'DH',trainingType:'CQ',note:'Giữ mọi program của hình thức chính quy; chưa khẳng định tất cả là chương trình đại học tiêu chuẩn CQ.'},count:items.length,program_counts:counts,items};
const output=path.join(data,'mybk-daihoc-chinhquy.json');fs.writeFileSync(output,JSON.stringify(result,null,2)+'\n','utf8');
console.log(`Đã lọc ${items.length} bản ghi danh mục: ${output}`);console.log('Loại chương trình:',JSON.stringify(counts));
