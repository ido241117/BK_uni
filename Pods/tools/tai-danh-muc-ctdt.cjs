// Tải danh mục CTĐT từ API công khai myBK bằng phiên khách.
// Không ghi cookie hoặc token vào file; không ghi dữ liệu sinh viên.
const fs=require('fs');
const path=require('path');
const base='https://mybk.hcmut.edu.vn';
async function guestPage(url){
 const cookies=new Map();
 for(let i=0;i<10;i++){
  const response=await fetch(url,{redirect:'manual',headers:{'user-agent':'Mozilla/5.0',cookie:[...cookies].map(([k,v])=>`${k}=${v}`).join('; ')},signal:AbortSignal.timeout(20000)});
  for(const line of response.headers.getSetCookie()){const part=line.split(';')[0],idx=part.indexOf('=');if(idx>0)cookies.set(part.slice(0,idx),part.slice(idx+1));}
  const location=response.headers.get('location');
  if(response.status>=300&&response.status<400&&location){url=new URL(location,url).toString();continue;}
  if(!response.ok)throw Error(`Trang khách HTTP ${response.status}`);
  return response.text();
 }
 throw Error('Trang khách redirect quá nhiều lần');
}
async function main(){
 const html=await guestPage(`${base}/app/public/de-cuong-mon-hoc`);
 const publicScripts=[...html.matchAll(/<script[^>]+src=["']([^"']+)["']/gi)].map(m=>m[1]);
 console.log(`Trang công khai có ${publicScripts.length} script: ${publicScripts.map(x=>x.split('?')[0]).join(', ')}`);
 const token=html.match(/id="hid_Token"\s+value="([^"]+)"/)?.[1];
 if(!token)throw Error('Không lấy được phiên khách cho API CTĐT');
 const items=[];let page=0;let last=false;
 while(!last){
  const r=await fetch(`${base}/api/v2/curriculums?page=${page}&size=500`,{headers:{'user-agent':'Mozilla/5.0',authorization:`Bearer ${token}`},signal:AbortSignal.timeout(30000)});
  if(!r.ok)throw Error(`API danh mục HTTP ${r.status}`);
  const body=await r.json();if(String(body.code)!=='200'||!Array.isArray(body.data?.content))throw Error('API danh mục trả dữ liệu không đúng cấu trúc');
  items.push(...body.data.content);last=body.data.last===true || body.data.content.length===0;page++;
  if(page>100)throw Error('Vượt giới hạn phân trang an toàn');
  if(!last)await new Promise(r=>setTimeout(r,300));
 }
 const dest=path.resolve(__dirname,'../data/mybk-curricula-catalog.json');fs.mkdirSync(path.dirname(dest),{recursive:true});
 fs.writeFileSync(dest,JSON.stringify({source:`${base}/api/v2/curriculums`,fetched_at:new Date().toISOString(),count:items.length,items},null,2)+'\n','utf8');
 const years={};for(const item of items){const y=String(item.applyForYear??'không rõ');years[y]=(years[y]||0)+1;}
 console.log(`Đã tải ${items.length} mục danh mục CTĐT. Theo năm áp dụng: ${JSON.stringify(years)}`);
 console.log(`Trường danh mục: ${items.length?Object.keys(items[0]).sort().join(', '):'(trống)'}`);
 try{const pageHtml=await guestPage(`${base}/app/he-thong-quan-ly-dao-tao/ctdt`);const scripts=[...pageHtml.matchAll(/<script[^>]+src=["']([^"']+)["']/gi)].map(m=>m[1]);console.log(`Trang CTĐT: ${scripts.length} script; các đường dẫn: ${scripts.map(x=>x.split('?')[0]).join(', ')}`)}catch(e){console.log(`Chưa đọc được trang CTĐT: ${e.message}`)}
}
main().catch(e=>{console.error('Không hoàn tất:',e.message);process.exitCode=1});
