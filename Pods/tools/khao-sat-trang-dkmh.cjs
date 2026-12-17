// Chỉ đọc trang đăng ký và mã JS cùng máy chủ; không gọi API đăng ký hay POST.
const fs=require('fs'),path=require('path'),{createRequire}=require('module');
const root=path.resolve(__dirname,'..'),req=createRequire(path.resolve(root,'../Backend/package.json'));
const config=path.join(root,'.env.dkmh.local');
if(!fs.existsSync(config))throw Error('Thiếu cấu hình phiên cục bộ');
const session=String(req('dotenv').parse(fs.readFileSync(config)).DKMH_SESSION||'').trim();
if(!/^[A-Za-z0-9_-]+$/.test(session))throw Error('Định dạng phiên không hợp lệ');
const base='https://mybk.hcmut.edu.vn';
async function main(){
 const r=await fetch(base+'/dkmh/dangKyMonHocForm.action',{redirect:'manual',headers:{cookie:`JSESSIONID=${session}`,'user-agent':'Mozilla/5.0'},signal:AbortSignal.timeout(20000)});
 const loc=r.headers.get('location');console.log('GET trang đăng ký: HTTP',r.status,'chuyển hướng đăng nhập:',Boolean(loc&&/sso|login/i.test(loc)));
 if(!r.ok||loc){console.log('Không có trang hợp lệ trong phiên này.');return}
 const html=await r.text();const scripts=[...html.matchAll(/<script[^>]+src=["']([^"']+)["']/gi)].map(m=>new URL(m[1],base)).filter(u=>u.origin===base).map(u=>u.pathname);
 console.log('Số script cùng myBK:',scripts.length);console.log('Đường dẫn script:',[...new Set(scripts)].join(', '));
 const endpoints=new Set();for(const m of html.matchAll(/["']([^"'<>\s]{1,160}\.action(?:\?[^"'<>\s]{0,80})?)["']/gi)){const p=m[1];if(!/JSESSIONID|token|password|session/i.test(p))endpoints.add(p.split('?')[0]);}console.log('Đường dẫn action xuất hiện trong HTML:',[...endpoints].join(', '));
 console.log('Có biểu mẫu/chuỗi liên quan môn điều kiện:',/tiên quyết|song hành|tienquyet|songhanh|dieu.?kien/i.test(html));
 for(const action of ['getCTDTHocVien.action','getDanhSachMonHocDangKy.action','getThongTinNhomLopMonHoc.action','searchMonHocDangKy.action','getKetQuaDangKy.action','dangKy.action']){
  const pos=html.indexOf(action);if(pos<0)continue;
  const part=html.slice(Math.max(0,pos-300),Math.min(html.length,pos+700));
  const methods=[...part.matchAll(/(?:type|method)\s*:\s*["'](GET|POST)["']/gi)].map(x=>x[1].toUpperCase());
  const keys=[...part.matchAll(/data\s*:\s*\{([^}]{0,400})\}/gi)].flatMap(m=>[...m[1].matchAll(/(?:^|,)\s*([\w$]+)\s*:/g)].map(x=>x[1]));
  console.log('Phân tích cú pháp tĩnh:',action,'phương thức gần đó:',methods.join('/')||'không rõ','tên tham số:',[...new Set(keys)].join(',')||'không rõ');
  if(action.startsWith('getCTDT')||action.startsWith('getDanhSachMonHoc')||action.startsWith('getThongTinNhom')||action==='dangKy.action'){
   const scripts=[...html.matchAll(/<script(?:\s[^>]*)?>([\s\S]*?)<\/script>/gi)].map(x=>x[1]);
   for(const script of scripts){const ls=script.split(/\r?\n/);for(let i=0;i<ls.length;i++)if(ls[i].includes(action)){console.log('Ngữ cảnh mã trang cho',action);console.log(ls.slice(Math.max(0,i-3),Math.min(ls.length,i+10)).map(s=>s.replace(/[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/g,'[email]').replace(/\b\d{7,}\b/g,'[số]').slice(0,250)).join('\n'));}}
  }
 }
}
main().catch(e=>{console.error('Không đọc được trang:',e.name);process.exitCode=1});
