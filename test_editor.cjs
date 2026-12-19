const fs=require('node:fs'),vm=require('node:vm'),path=require('node:path'),assert=require('node:assert/strict');
const read=name=>fs.readFileSync(path.join(__dirname,name),'utf8');
class Tag{
 constructor(tag){this.tag=tag;this.children=[];this.style={setProperty(){}};this.value=''}
 append(...es){this.children.push(...es)}
 prepend(e){this.children.unshift(e)}
 replaceChildren(){this.children=[]}
 setAttribute(){}
 focus(){}
 showModal(){}
 close(){}
 remove(){}
 click(){if(this.onclick)this.onclick()}
 get outerHTML(){return '<'+this.tag+'>'+(this.textContent||'')+this.children.map(e=>e.outerHTML).join('')+'</'+this.tag+'>'}
}
const saved=new Map(),exported=[];
function boot(){
 const ids=Object.fromEntries([...read('music.html').matchAll(/id="([^"]+)"/g)].map(m=>[m[1],new Tag('div')]));
 const ctx={document:{body:new Tag('body'),getElementById:k=>ids[k],createElement:t=>new Tag(t)},window:{},location:{hostname:'local'},localStorage:{getItem:k=>saved.get(k),setItem:(k,v)=>saved.set(k,v)},confirm:()=>true,URL,Blob:class extends Blob{constructor(parts,o){super(parts,o);exported.push(parts.join(''))}},setTimeout:fn=>fn()};
 for(const file of ['catalog.js','albums.js','app.js'])vm.runInNewContext(read(file),ctx);
 return ids
}
const e=boot(),ev={preventDefault(){}};
e.add.click();
assert.equal(e.choices.children.length,10);
e.choices.children[1].click();
e.songs.children[3].children[0].children[0].onchange();
const picked=e.trackTitle.value;
e.details.onsubmit(ev);
const u=boot();
assert.equal(u.rows.children.length,3);
u.rows.children[1].children[3].children[0].click();
assert.equal(u.trackTitle.value,picked);
u.songs.children[0].children[0].children[0].onchange();
u.details.onsubmit(ev);
u.rows.children[1].children[3].children[1].click();
assert.match(u.feature.outerHTML,/安泊猜想/);
u.share.click();
assert.match(exported[0],/粗糙/);
u.rows.children[0].children[3].children[3].click();
u.deploy.click();
const c={window:{}};
vm.runInNewContext(exported[1],c);
assert.equal(c.window.INITIAL_ALBUMS.length,1);
assert.equal(c.window.INITIAL_ALBUMS[0].trackTitle,'在流水平静之前');
console.log('OK select, save, reload, edit, move, export, remove and deploy')
