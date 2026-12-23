let csrf='';
let language='en';
export function setApiLanguage(value:string){language=value}
const errors:Record<string,string>={
'Invalid username or password.':'Kullanıcı adı veya şifre hatalı.',
'Please sign in.':'Lütfen giriş yapın.',
'This action is unavailable for your role.':'Bu işlem için yetkiniz yok.',
'Result unavailable.':'Sonuç kullanılamıyor.',
'Patient unavailable.':'Hasta kaydına erişilemiyor.',
'Check the highlighted fields.':'İşaretli alanları kontrol edin.',
'Request verification failed. Refresh the page.':'İstek doğrulanamadı. Sayfayı yenileyin.',
'This preview was already imported.':'Bu önizleme zaten içe aktarıldı.',
'Preview expired or unavailable.':'Önizlemenin süresi doldu veya önizleme kullanılamıyor.',
'No valid rows to import.':'Aktarılacak geçerli satır yok.',
'Duplicate measurement already exists.':'Bu ölçüm zaten kayıtlı.',
'Release the result before exporting.':'Dışa aktarmadan önce sonucu yayımlayın.',
'Draft unavailable.':'Taslak kullanılamıyor.',
'Appointment already decided.':'Randevu için zaten karar verilmiş.',
'Conversation unavailable.':'Görüşmeye erişilemiyor.',
'Upload limit is 5 MB.':'Yükleme sınırı 5 MB.',
'Too many sign-in attempts. Try again in 15 minutes.':'Çok fazla giriş denemesi. 15 dakika sonra tekrar deneyin.',
'PDF extraction failed. Enter fields manually or upload a readable report.':'PDF okunamadı. Alanları elle girin veya okunabilir bir rapor yükleyin.',
'Configure an LLM provider or use the template option.':'Bir yapay zekâ sağlayıcısı yapılandırın veya şablon seçeneğini kullanın.'
};
export function localError(detail:string){
 if(language!=='tr')return detail;
 return errors[detail]||'İşlem tamamlanamadı. Alanları kontrol edin. '+detail;
}
export function setCSRF(value:string){csrf=value;}
export async function api(path:string,body?:unknown,method?:string){
 const headers:Record<string,string>={'X-CSRF-Token':csrf};
 if(body!==undefined && !(body instanceof FormData))headers['Content-Type']='application/json';
 const response=await fetch('/api/'+path,{method:method||(body===undefined?'GET':'POST'),headers,
  body:body===undefined?undefined:body instanceof FormData?body:JSON.stringify(body)});
 const data=await response.json();
 if(!response.ok){
  if(response.status===401)window.dispatchEvent(new Event('session-expired'));
  const detail=data.errors?.map((e:any)=>e.field+': '+e.message).join('\n')||data.detail||'Request failed';
  throw new Error(localError(typeof detail==='string'?detail:JSON.stringify(detail)));
 }
 return data;
}
export async function download(path:string,name:string){
 const response=await fetch('/api/'+path);
 if(!response.ok){const d=await response.json();throw Error(localError(d.detail))}
 const url=URL.createObjectURL(await response.blob());
 const a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),2000);
}
