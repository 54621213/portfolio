(()=>{
'use strict';
const $=id=>document.getElementById(id), lib=window.CATALOG;
const key='tingjian:2026:editor:2',online=['localhost','127.0.0.1'].includes(location.hostname)&&location.port==='8769';
const fields=['title','artist','trackTitle','albumUrl','trackUrl','genre','note','coverUrl','releaseDate'];
let picks=window.INITIAL_ALBUMS, idx=-1, draft={}, epoch=0;
const el=(tag,txt='',cl='')=>{const e=document.createElement(tag);e.className=cl;e.textContent=txt;return e};
const button=(label,fn,cl='')=>{const b=el('button',label,cl);b.type='button';b.onclick=fn;return b};
function url(v){try{const u=new URL((String(v).match(/https:\/\/[^\s，。》）]+/)||[])[0]);return u.protocol==='https:'&&!u.username&&!u.password?u.href:''}catch{return ''}}
function song(id){return 'https://music.163.com/#/song?id='+id}
function link(label,target,cl=''){const a=el('a',label,cl);a.href=url(target);a.target='_blank';a.rel='noopener noreferrer';return a}
function validate(arr){
 if(!Array.isArray(arr)||arr.some(a=>!a||!['title','artist','trackTitle'].every(k=>typeof a[k]==='string'&&a[k].trim())||!url(a.albumUrl)||!url(a.trackUrl)||a.tracks&&(!Array.isArray(a.tracks)||!a.tracks.every(t=>t&&/^\d+$/.test(t.id)&&typeof t.title==='string'))))throw Error('请使用本页导出的 JSON 清单');
 return arr.map(a=>({...Object.fromEntries(fields.map(k=>[k,String(a[k]||'')])),color:Number(a.color)||0,tracks:(a.tracks||[]).map(t=>({id:String(t.id),title:t.title,ms:Number(t.ms)||0,by:String(t.by||'')}))}))
}
try{const saved=localStorage.getItem(key);if(saved)picks=validate(JSON.parse(saved))}catch{$('status').textContent='暂时无法读取本机草稿，可导入备份。'}
function save(){
 try{localStorage.setItem(key,JSON.stringify(picks));$('status').textContent='已保存到当前浏览器 · '+new Date().toLocaleTimeString()}
 catch{$('status').textContent='本机存储不可用，请先备份清单。'}
 $('filter').value='';render()
}
function art(a){
 const box=el('div',Array.from(a.title)[0],'art');box.style.setProperty('--h',(Number(a.color)||0)*32+'deg');
 if(url(a.coverUrl)){const img=el('img');img.alt='';img.referrerPolicy='no-referrer';img.onerror=()=>img.remove();img.src=url(a.coverUrl);box.append(img)}
 return box
}
function render(){
 $('count').textContent='已选 '+picks.length+' / 10 张';
 const a=picks[0], feature=$('feature');feature.replaceChildren();feature.hidden=!a;
 if(a){
  const copy=el('article'),play=link('',a.trackUrl,'play'),s=el('span',a.trackTitle);
  s.prepend(el('small','本张试听曲　/　打开音乐平台'));play.append(el('b','▶'),s,el('b','↗'));
  copy.append(el('div','01　 /　 本期首推','eyebrow'),el('h1',a.title),el('strong',[a.artist,a.releaseDate,a.genre].filter(Boolean).join('　·　')),el('p',a.note),play,link('打开整张专辑 ↗',a.albumUrl,'more'));
  feature.append(art(a),copy)
 }
 const q=$('filter').value.trim().toLowerCase(),rows=$('rows');rows.replaceChildren();
 picks.forEach((a,i)=>{
  if(![a.artist,a.title,a.trackTitle,a.genre].join(' ').toLowerCase().includes(q))return;
  const r=el('div','','row'),m=el('div','','meta'),act=el('div','','actions');
  m.append(el('strong',a.title),el('small',a.artist),link('▶　'+a.trackTitle+' ↗',a.trackUrl));
  act.append(button('编辑 / 换歌',()=>{idx=i;details(a);$('edit').showModal()}));
  for(const d of [-1,1]){
   const b=button(d<0?'↑':'↓',()=>{[picks[i],picks[i+d]]=[picks[i+d],picks[i]];save()});
   b.disabled=!picks[i+d];b.setAttribute('aria-label',(d<0?'上移':'下移')+a.title);act.append(b)
  }
  act.append(button('移除',()=>{if(confirm('从推荐中移除《'+a.title+'》？')){picks.splice(i,1);save()}}));
  r.append(el('span',String(i+1).padStart(2,'0'),'number'),art(a),m,act);rows.append(r)
 });
 if(!rows.children.length&&q)rows.append(el('p','没有符合条件的专辑。'));
 rows.append(button(picks.length<10?'＋ 选第 '+(picks.length+1)+' 张专辑':'＋ 继续添加专辑',start))
}
function start(){idx=-1;picker();$('edit').showModal();$('query').focus()}
function picker(){
 epoch++;$('heading').textContent=idx<0?'挑一张专辑':'更换专辑';$('details').hidden=true;$('pick').hidden=false;$('query').value='';
 choices(lib);$('info').textContent=online?'下方为候选专辑，输入关键词可在线搜索网易云。':'从 10 张候选专辑中挑选，也可以手动添加音乐链接。'
}
function choices(arr){
 $('choices').replaceChildren();
 arr.forEach((a,i)=>{
  const j=picks.findIndex(p=>p.albumUrl===a.albumUrl);
  const b=button('',async()=>{
   if(j>=0&&j!==idx){if(idx>=0){$('info').textContent='这张已在清单中，请另选一张。';return}idx=j;details(picks[j]);return}
   if(a.tracks?.length){details(a);return}
   const stamp=++epoch;$('info').textContent='正在读取曲目…';
   try{const [full]=await lookup(a.albumUrl);if(epoch===stamp&&full?.tracks?.length){details({...full,color:i});return}}catch{}
   if(epoch===stamp){details(a);$('err').textContent='暂时无法读取曲目，可手动填写试听歌名和链接。'}
  },'choice');
  const desc=el('span',a.title);desc.append(el('small',[a.artist,a.releaseDate?.slice(0,4),j>=0?'已选':null].filter(Boolean).join(' · ')));
  b.append(art(a),desc);$('choices').append(b)
 })
}
async function lookup(q){
 const res=await fetch('/lookup?q='+encodeURIComponent(q),{signal:AbortSignal.timeout(13000)});
 if(!res.ok)throw Error('网络暂不可用');return res.json()
}
$('search').onsubmit=async e=>{
 e.preventDefault();const q=$('query').value.trim();if(!q)return picker();
 const stamp=++epoch,matched=lib.filter(a=>[a.title,a.artist,a.albumUrl].join(' ').toLowerCase().includes(q.toLowerCase()));
 choices(matched);$('info').textContent=online?'正在搜索网易云…':'候选库匹配 '+matched.length+' 张，可在下方手动添加。';
 if(!online)return;
 try{
  const more=await lookup(q);if(epoch!==stamp)return;
  const all=Array.from(new Map([...more,...matched].map(a=>[a.albumUrl,a])).values());
  choices(all);$('info').textContent=all.length?'共 '+all.length+' 张，请选择专辑，再点选试听曲。':'没有找到结果，可换个关键词或手动添加。'
 }catch{if(stamp===epoch)$('info').textContent='在线搜索暂不可用，可从本地曲库挑选或手动添加。'}
};
function preview(){
 const v=url($('trackUrl').value);$('preview').hidden=!v;
 if(v){$('preview').href=v;$('preview').textContent='试听所选歌曲 ↗'}
}
function details(a){
 epoch++;draft={...a};$('pick').hidden=true;$('details').hidden=false;$('heading').textContent=a.title||'手动添加';
 $('err').textContent='';$('submit').textContent=idx<0?'加入推荐':'保存修改';
 fields.forEach(k=>$(k).value=a[k]||'');preview();$('songs').replaceChildren();
 (a.tracks||[]).forEach((t,i)=>{
  const r=el('div','','song'),l=el('label'),radio=el('input'),caption=el('span',String(i+1).padStart(2,'0')+'　'+t.title);
  radio.type='radio';radio.name='sample';radio.checked=a.trackUrl===song(t.id);
  radio.onchange=()=>{$('trackTitle').value=t.title;$('trackUrl').value=song(t.id);preview()};
  l.append(radio,caption);r.append(l,link('试听 ↗',song(t.id)));$('songs').append(r)
 });
 $('edit').scrollTop=0;$('songs').scrollTop=0
}
$('details').onsubmit=e=>{
 e.preventDefault();const a={...draft};fields.forEach(k=>a[k]=$(k).value.trim());
 for(const k of ['albumUrl','trackUrl','coverUrl'])if(a[k]){a[k]=url(a[k]);if(!a[k]){$('err').textContent='请检查专辑、试听或封面的 HTTPS 链接。';return}}
 if(picks.some((p,i)=>i!==idx&&p.albumUrl===a.albumUrl)){$('err').textContent='这张专辑已在清单中。';return}
 if(draft.albumUrl!==a.albumUrl)a.tracks=[];
 try{const [entry]=validate([a]);picks[idx<0?picks.length:idx]=entry}catch{$('err').textContent='请补全专辑、歌手、试听曲和链接。';return}
 save();$('edit').close()
};
$('trackUrl').oninput=()=>{document.querySelectorAll('#songs input').forEach(r=>r.checked=false);preview()};
$('filter').oninput=render;$('back').onclick=picker;$('manual').onclick=()=>details({color:picks.length});
$('close').onclick=()=>$('edit').close();$('edit').onclose=()=>epoch++;$('add').onclick=start;
function download(name,text,type){
 const a=el('a');a.href=URL.createObjectURL(new Blob([text],{type}));a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),3000)
}
$('backup').onclick=()=>download('听见-2026.json',JSON.stringify(picks,null,2),'application/json');
$('deploy').onclick=()=>download('albums.js','window.INITIAL_ALBUMS = '+JSON.stringify(picks,null,2)+';\n','text/javascript');
$('load').onclick=()=>$('file').click();
$('file').onchange=async e=>{
 const f=e.target.files[0];if(!f)return;
 try{const data=validate(JSON.parse(await f.text()));if(confirm('用这 '+data.length+' 张专辑替换当前清单？')){picks=data;save()}}
 catch{$('status').textContent='文件格式有误，当前清单已保留。'}finally{e.target.value=''}
};
$('share').onclick=()=>{
 if(!picks.length){start();return}
 const main=el('main');main.append(el('h2','听见　/　李新宇的 2026 年度选辑'));
 picks.forEach((a,i)=>{
  const row=el('article','','row'),m=el('div','','meta');m.append(el('small',String(i+1).padStart(2,'0')+'　'+a.artist),el('h2',a.title),el('p',a.note),link('▶　'+a.trackTitle+' ↗',a.trackUrl),link('打开专辑 ↗',a.albumUrl));row.append(art(a),m);main.append(row)
 });
 download('听见-年度推荐.html','<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>听见 · 2026</title><style>body{max-width:780px;margin:auto;padding:36px 6%;background:#f6f5ee;color:#183f34;font:16px/1.7 system-ui}.row{border-top:1px solid #bdcec2;padding:26px 0;overflow-wrap:anywhere}h2{margin:5px 0 20px}.art{float:right;margin:0 0 10px 10px;display:grid;place-items:center;width:88px;height:88px;color:white;background:linear-gradient(160deg,#e9b785,#276455);border-radius:6px;font-size:28px;position:relative;overflow:hidden}.art img{position:absolute;width:100%;height:100%;object-fit:cover}a{display:inline-block;background:#17463a;color:white;padding:8px 13px;border-radius:8px;text-decoration:none;margin:4px 9px 0 0}a+a{color:#164537;background:transparent}p{white-space:pre-wrap}</style></head><body>'+main.outerHTML+'</body></html>','text/html')
};
render();
})();
