// Tải chi tiết CTĐT công khai, tuần tự và có thể tiếp tục sau gián đoạn.
// Không sử dụng tài khoản sinh viên, không lưu token hoặc cookie.
const fs=require('fs'),path=require('path');
const root=path.resolve(__dirname,'..'),base='https://mybk.hcmut.edu.vn';
const input=JSON.parse(fs.readFileSync(path.join(root,'data/mybk-daihoc-chinhquy.json'),'utf8'));
const out=path.join(root,'data/mybk-chi-tiet');fs.mkdirSync(out,{recursive:true});
const wait=ms=>new Promise(r=>setTimeout(r,ms));
async function guest(){const cookies=new Map();let url=base+'/app/public/de-cuong-mon-hoc';for(let i=0;i<10;i++){const r=await fetch(url,{redirect:'manual',headers:{'user-agent':'Mozilla/5.0',cookie:[...cookies].map(([k,v])=>`${k}=${v}`).join('; ')},signal:AbortSignal.timeout(20000)});for(const h of r.headers.getSetCookie()){const p=h.split(';')[0],k=p.indexOf('=');if(k>0)cookies.set(p.slice(0,k),p.slice(k+1));}const loc=r.headers.get('location');if(r.status>=300&&r.status<400&&loc){url=new URL(loc,url).toString();continue}const html=await r.text(),token=html.match(/id="hid_Token"\s+value="([^"]+)"/)?.[1];if(!token)throw Error('Không lấy được token khách');return token}throw Error('Redirect quá nhiều lần')}
async function main(){
 let token=await guest(),done=0,failed=[];const started=Date.now();
 for(const entry of input.items){
  if(!Number.isSafeInteger(entry.id)||entry.id<=0){failed.push({id:entry.id,error:'id_invalid'});continue}
  const filename=path.join(out,`${entry.id}.json`);
  if(fs.existsSync(filename)){try{const saved=JSON.parse(fs.readFileSync(filename,'utf8'));if(saved.data?.id===entry.id){done++;continue}}catch{}}
  let data=null,lastError='unknown';
  for(let attempt=0;attempt<4;attempt++){
   try{
    const r=await fetch(`${base}/api/v1/curriculum/${entry.id}`,{headers:{authorization:token,accept:'application/json','accept-language':'vi'},signal:AbortSignal.timeout(25000)});
    if(r.status===401||r.status===403){token=await guest();lastError=`HTTP_${r.status}`;await wait(1000*(attempt+1));continue}
    if(r.status===429||r.status>=500){lastError=`HTTP_${r.status}`;await wait(Math.min(15000,2000*2**attempt));continue}
    if(!r.ok){lastError=`HTTP_${r.status}`;break}
    const json=await r.json();
    if(String(json.code)!=='200'||!json.data||json.data.id!==entry.id){lastError=`invalid_response_${String(json.code||'missing')}`;break}
    data=json.data;break;
   }catch(e){lastError=e.name;await wait(1000*(attempt+1));}
  }
  if(data){const tmp=filename+'.tmp';fs.writeFileSync(tmp,JSON.stringify({source:`${base}/api/v1/curriculum/${entry.id}`,fetched_at:new Date().toISOString(),data},null,2)+'\n','utf8');fs.renameSync(tmp,filename);done++;}
  else failed.push({id:entry.id,code:entry.code,error:lastError});
  if((done+failed.length)%25===0)console.log(`Đã xử lý ${done+failed.length}/${input.items.length}; thành công ${done}; chưa lấy được ${failed.length}.`);
  await wait(250);
 }
 const result={source:`${base}/api/v1/curriculum/{id}`,catalog_fetched_at:input.fetched_at,completed_at:new Date().toISOString(),catalog_count:input.items.length,success:done,failed,elapsed_seconds:Math.round((Date.now()-started)/1000)};
 fs.writeFileSync(path.join(out,'manifest.json'),JSON.stringify(result,null,2)+'\n','utf8');
 console.log(`Hoàn tất: ${done}/${input.items.length}; không lấy được ${failed.length}.`);if(failed.length)process.exitCode=2;
}
main().catch(e=>{console.error('Dừng tải:',e.message);process.exitCode=1});
