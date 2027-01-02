// Self-contained Home Assistant custom panel. No external scripts, fonts or network calls.
const esc = value => String(value ?? "").replace(/[&<>"']/g, c => ({
  "&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"
}[c]));
const stockTotal = item => item.spots.reduce((n,s)=>n+s.qty,0);
const isLow = item => item.consumable && item.spots.every(s=>s.qty!=null) && stockTotal(item)<=(item.minimum??0);
const quantity = (item,spot) => spot.qty==null?"":"× "+spot.qty+(item.unit?" "+item.unit:"");
const splitNames = value => value.split(",").map(s=>s.trim().replace(/\s+/g," ")).filter(Boolean);
const descriptionText = item => (item.description||"").replace(/\s+/g," ");
const descriptionPreview = (text,query) => {
  if(!text)return "";
  // Keep a match deep in a long description visible in the two-line preview.
  const hit=query?text.toLowerCase().indexOf(query):-1;
  const start=hit>28?hit:0;
  const preview=(start?"… ":"")+text.slice(start);
  return `<span class="sub item-description">${esc(preview)}</span>`;
};
const tagChoices = items => {
  const tags=new Map();
  for(const item of Object.values(items))for(const tag of item.tags||[]){
    const key=tag.toLowerCase();
    if(!tags.has(key))tags.set(key,tag);
  }
  return [...tags.values()].sort((a,b)=>a.localeCompare(b));
};
const cellCode = place => {
  const pattern=/^(?:(?:drawer|cupboard|shelf|box|compartment) )?([A-Z])([1-9]\d?)$/i;
  return [place.name,...(place.aliases||[])].map(value=>pattern.exec(value)).find(Boolean);
};
const address = (r,c,across) => String.fromCharCode(65+(across?c:r))+((across?r:c)+1);

// Only complete rectangles can be displayed or reused as a grid.
const gridLayout = (places,parent,ids) => {
  const cells=new Map();
  let rows=0,columns=0;
  for(const id of ids){
    const m=cellCode(places[id]);
    if(!m)continue;
    const r=m[1].toUpperCase().charCodeAt(0)-64,c=Number(m[2]);
    const code=m[1].toUpperCase()+c;
    if(c>26||cells.has(code))return null;
    rows=Math.max(rows,r);columns=Math.max(columns,c);
    cells.set(code,id);
  }
  if(!cells.size||cells.size!==rows*columns)return null;
  const across=!!places[parent].letters_across;
  if(across)[rows,columns]=[columns,rows];
  return {rows,columns,across,cells};
};
const placeTitle = p => p.compartment_label ? p.name+" · "+p.compartment_label : p.name;
const displayTitle = p => placeTitle(p)+(p.display_alias?" ["+p.display_alias+"]":"");
const scanHeading = (place,parent) => {
  const title=placeTitle(place),path=parent||"Home";
  return `<span>${esc(place.display_alias?path+" / "+title:path)}</span><h1>${esc(place.display_alias||title)}</h1>`;
};
const aliasChoice = `<label>Display alias (optional)<select name="display_alias"></select>
  <small>Choose a name for the inventory, printed labels, QR scans and voice replies. All aliases still work for searches.</small></label>`;
// Keep the choice in sync with comma-separated names, including unsaved additions.
function bindAliasChoice(form,input,record,editing){
  const select=form.elements.display_alias;
  if(!select)return;
  let selected=record.display_alias||"";
  let follow=!!editing&&selected===editing;
  const update=()=>{
    const names=splitNames(input.value);
    const saved=(record.aliases||[]).filter(n=>n!==editing);
    const choices=[...new Set([...saved,...names])];
    select.innerHTML='<option value="">No display alias</option>'+choices.map(n=>
      `<option value="${esc(n)}">${esc(n)}</option>`).join("");
    select.value=(follow?names[0]:choices.find(n=>n.toLowerCase()===selected.toLowerCase()))||"";
  };
  select.onchange=()=>{
    selected=select.value;
    follow=!!editing&&!!selected&&selected===input.value.trim();
  };
  input.addEventListener("input",update);
  update();
}
// Also match the spoken form of a saved name or path without editing the record.
const searchKey = text => text.toLowerCase().replace(/\s+\/\s+/g," ")
  .replace(/\b[a-z]{4,}\b/g,word=>word.replace(/([a-z])\1+/g,"$1").replace(/^c(?=[aou])/,"k"));
const matchesQuery = query => {
  const folded=searchKey(query);
  return text=>!query||text.toLowerCase().includes(query)||searchKey(text).includes(folded);
};
const matchesLocation = query => {
  const terms=query.toLowerCase().split(/[\s/·\[\]]+/).filter(Boolean).map(matchesQuery);
  return text=>terms.every(match=>match(text));
};
const glyph = name => `<ha-icon icon="mdi:${name}" aria-hidden="true"></ha-icon>`;
const brand = `<svg width="33" height="33" viewBox="0 0 64 64" aria-hidden="true">
  <rect width="64" height="64" rx="16" fill="#165449"/>
  <path d="M11 29 32 12 53 29V50H11Z" fill="#fff5df"/>
  <path d="M18 32H46V46H18Z" fill="#e78957"/>
  <rect x="26" y="35" width="12" height="4" rx="2" fill="#174e43"/>
</svg>`;
const art = `<svg class="art" viewBox="0 0 310 162" fill="none" aria-hidden="true">
  <ellipse cx="158" cy="149" rx="137" ry="7" fill="#acc5b5" opacity=".45"/>
  <g stroke="#27594f" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
    <path fill="#fff7e4" d="M57 49h181v93H57z"/><path fill="#f7cf92" d="M238 49h19v93h-19z"/>
    <path d="M62 143v6h12v-6m146 0v6h12v-6m9 0v6h10v-6M57 95h181M117 49v93m60-93v93"/>
    <path fill="#b8d7c6" d="M65 63h44v31H65z"/><path fill="#8db9a7" d="M63 60h48v8H63z"/>
    <path d="M82 76h10m-10 37h10m112-37h10"/>
    <path fill="#ee9665" d="M126 111h42v29h-42z"/><path fill="#f8b783" d="M124 107h46v7h-46z"/>
    <path d="M142 121h10"/>
    <path fill="#599687" d="M185 105h44v34h-44z"/><path fill="#fff7e4" d="M201 111h13v6h-13z"/>
    <path fill="#e28552" d="M126 64h10v30h-10z"/><path fill="#77aa96" d="M137 58h10v36h-10z"/>
    <path fill="#f8cb83" d="m149 63 9-3 10 31-9 3z"/><path d="M128 72h6m6-7h5m10 5 6-2"/>
    <path fill="#ffd791" d="M83 49 79 28h34l-5 21z"/>
    <path fill="#5a9d80" d="M96 28Q75 26 75 9q18 4 21 19Zm1 0q-3-18 16-24 3 16-16 24Z"/>
    <path fill="#fdf6df" d="M187 48V17h34v31z"/><path fill="#7aaf92" d="m191 43 9-10 5 4 6-6 6 12z"/>
    <circle cx="198" cy="26" r="3" fill="#eea266" stroke="none"/>
    <path fill="#efac72" d="M28 149v-34h56v34z"/><path fill="#ffd49c" d="M26 112h60v8H26z"/>
    <path fill="#fffbef" d="M48 127h16v8H48z"/>
    <path d="M267 46q1 12 12 12-11 1-12 12-1-11-12-12 11 0 12-12ZM34 60q0 7 7 7-7 0-7 7 0-7-7-7 7 0 7-7Z" fill="#f6b372"/>
  </g></svg>`;

const styles=`
:host{
  display:block;height:100%;overflow:auto;color-scheme:light dark;
  --page:var(--primary-background-color,light-dark(#f8f9f6,#111));
  --surface:var(--card-background-color,light-dark(white,#1c1c1c));
  --line:var(--divider-color,light-dark(#dce4df,#ffffff26));
  --ink:var(--primary-text-color,light-dark(#193e36,#e1e1e1));
  --muted:var(--secondary-text-color,light-dark(#596e68,#adb7b5));
  --accent:var(--primary-color,light-dark(#165449,#69cebc));
  --on-accent:var(--text-primary-color,light-dark(white,#082820));
  --accent-ink:color-mix(in srgb,var(--ink) 53%,var(--accent));
  --tint:color-mix(in srgb,var(--accent) 11%,var(--surface));
  --hover:color-mix(in srgb,var(--accent) 8%,var(--surface));
  --subtle:color-mix(in srgb,var(--ink) 5%,var(--surface));
  --warn:var(--warning-color,#ed9446);
  --warn-ink:color-mix(in srgb,var(--ink) 52%,var(--warn));
  --warn-bg:color-mix(in srgb,var(--warn) 14%,var(--surface));
  --mdc-icon-size:21px;background:var(--page);color:var(--ink);
  font:15px/1.5 var(--primary-font-family,system-ui,sans-serif);
}
@supports (color:contrast-color(blue)){
  :host{--on-accent:contrast-color(var(--accent))}
}
:host([data-mode="dark"]){color-scheme:dark}
:host([data-mode="light"]){color-scheme:light}
input::placeholder,textarea::placeholder{color:var(--muted);opacity:1}
option{background:var(--surface);color:var(--ink)}
input,textarea,select,button,dialog{color-scheme:inherit}
*{box-sizing:border-box}
button,input,textarea,select{font:inherit;color:inherit}
button{display:inline-flex;align-items:center;justify-content:center;gap:8px;cursor:pointer;border:0;background:none;border-radius:10px;padding:10px 14px;font-weight:600}
button:hover{background:var(--hover)}
button:disabled{opacity:.6;cursor:default}
:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
header,.row,.bar,.title,.spot,.top{display:flex;align-items:center;gap:12px}
header{padding:14px clamp(12px,4vw,60px);border-bottom:1px solid var(--line);background:var(--surface);font-size:18px;font-weight:680;letter-spacing:-.5px}
header .actions{margin-left:auto;display:flex;gap:4px}
header button,.icon{padding:9px}
main{container-type:inline-size;width:min(1120px,94%);margin:30px auto 60px}
.hero{background:var(--tint);border-radius:22px;display:flex;align-items:center;justify-content:space-between;gap:12px;padding:26px 36px;position:relative;overflow:hidden}
.art{width:30%;max-height:176px;align-self:flex-end}
h1,h2,p{margin:0}
h1{font-size:clamp(26px,3.25vw,38px);line-height:1.15;letter-spacing:-1.45px;font-weight:700}
.hero .row{margin:8px 0 19px;flex-wrap:wrap;gap:6px 16px;color:var(--ink)}
.hero .row button{padding:0;text-decoration:underline;text-underline-offset:3px;font-weight:500}
.intro{flex:1;min-width:0}
#speech,.search{background:var(--surface);border:1px solid var(--line);border-radius:13px;display:flex;align-items:center;padding:3px 6px 3px 14px;gap:9px}
#speech{max-width:600px;box-shadow:0 2px 4px rgb(0 0 0 / .08)}
#speech input,.search input{border:0;background:none;padding:10px 0;min-width:0;width:100%;outline:none}
#speech:focus-within,.search:focus-within{border-color:var(--accent);box-shadow:0 0 0 2px color-mix(in srgb,var(--accent) 24%,transparent)}
#speech button{background:var(--accent);color:var(--on-accent);border-radius:9px}
#reply{margin-top:9px;font-weight:550;overflow-wrap:anywhere}
#reply:empty{display:none}
nav{display:flex;gap:26px;align-items:center;flex-wrap:wrap;margin:24px 0 17px;border-bottom:1px solid var(--line)}
nav button{border-radius:0;font-size:16px;border-bottom:3px solid transparent;color:var(--muted);padding:10px 2px 13px}
nav button.active{color:var(--accent-ink);border-color:var(--accent)}
.bar{justify-content:space-between;flex-wrap:wrap;margin-bottom:18px;gap:10px}
.search{width:min(340px,100%);font-size:14px}
.bar .row{gap:8px;flex-wrap:wrap}
button.primary{background:var(--accent);color:var(--on-accent)}
button.primary:hover,#speech button:hover{background:color-mix(in srgb,var(--accent) 87%,black)}
.secondary{border:1px solid var(--line);background:var(--surface)}
select,input.field,textarea.field{border:1px solid var(--line);border-radius:10px;background:var(--surface);padding:10px 12px;min-width:0}
#scope{max-width:230px;font-weight:500}
#list{border:1px solid var(--line);background:var(--surface);border-radius:17px;overflow:hidden}
.record,.head{display:grid;grid-template-columns:minmax(0,1fr) 104px minmax(0,2.3fr) 22px;gap:16px;width:100%;padding:16px 22px;align-items:center;text-align:left;font-weight:450;overflow-wrap:anywhere;border-radius:0}
.record+.record{border-top:1px solid var(--line)}
.record:hover{background:var(--hover)}
.head{padding:12px 22px;color:var(--muted);font-size:12px;font-weight:650;background:var(--subtle);letter-spacing:.4px}
h2{font-size:22px;line-height:1.25;letter-spacing:-.6px}
.title{font-weight:650}
.thumb{height:42px;width:42px;object-fit:cover;display:inline-grid;place-items:center;flex:none;border-radius:12px;background:var(--tint);color:var(--accent-ink)}
.thumb.peach{background:var(--warn-bg);color:var(--warn-ink)}
small,.muted,.sub{color:var(--muted);font-size:13px;font-weight:450}
.sub{display:block}
.record[data-id]{position:relative}
.record[data-id] .title{min-width:0;padding:0;text-align:left;justify-content:start;overflow-wrap:anywhere;background:none}
.record[data-id] .title>span:last-child{min-width:0}
.item-description{display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:2;overflow:hidden;overflow-wrap:anywhere;margin-top:2px}
.place .title>span:last-child{min-width:0}
.description-label{display:flex;align-items:baseline;justify-content:space-between;gap:6px}
textarea[name="description"]{field-sizing:content;width:100%;resize:vertical;min-height:4.5em;max-height:12em;font-weight:400}
.record[data-id] .title:after{content:"";position:absolute;inset:0}
.batch{display:grid;grid-template-columns:minmax(0,1.3fr) 146px minmax(0,1fr);gap:16px;align-items:center}
.batch+.batch{border-top:1px solid var(--line);margin-top:8px;padding-top:8px}
.count,.stock-steps{text-align:center;font-variant-numeric:tabular-nums}
.stock-steps{display:grid;align-items:center;grid-template-columns:42px minmax(0,1fr) 42px;gap:3px}
.stock-steps small{display:block;font-size:12px}
.stock-steps.wide{grid-template-columns:1fr 1fr;gap:4px}
.stock-steps.wide b{grid-area:1/1/2/3}
.stock-step{position:relative;padding:0;height:42px;font:500 24px/1 sans-serif;touch-action:manipulation;color:var(--accent-ink);background:var(--tint)}
.stock-step:hover:not(:disabled),.tag[aria-pressed=true]{background:color-mix(in srgb,var(--accent) 21%,var(--surface));color:var(--accent-ink)}
.stock-step:disabled{opacity:.35}
.tags,#tag-choices{display:flex;flex-wrap:wrap;gap:5px;margin-top:5px}
.tag{font-size:12px;font-weight:500;line-height:1.45;border-radius:6px;padding:2px 7px;color:var(--muted);border:1px solid var(--line);overflow-wrap:anywhere}
#tag-hint{display:block;margin-top:-8px}
#tag-choices{max-height:106px;overflow:auto}
#tag-choices button{font-size:13px;padding:6px 10px}
.tag[aria-pressed=true]{border-color:var(--accent)}
.item-type{justify-self:start;font-size:13px;font-weight:550;padding:3px 9px;border-radius:8px;color:var(--muted);background:var(--subtle)}
.item-type.consumable{color:var(--accent-ink);background:var(--tint)}
.flag,.stock-badge{color:var(--warn-ink);background:var(--warn-bg);padding:3px 8px;border-radius:8px;display:inline-block;font-size:13px;font-weight:550}
.empty{text-align:center;padding:48px 16px;max-width:500px;margin:auto}
.empty p{margin:8px auto 18px;color:var(--muted)}
.empty .thumb{margin-bottom:12px;width:54px;height:54px}
.event{display:flex;align-items:flex-start;gap:14px;padding:17px 21px;overflow-wrap:anywhere}
.event+.event{border-top:1px solid var(--line)}
.event .thumb{width:36px;height:36px}
footer{display:flex;justify-content:space-between;align-items:center;margin-top:12px;color:var(--muted);font-size:13px}
dialog{border:0;border-radius:20px;box-shadow:0 16px 70px rgb(0 0 0 / .28);color:var(--ink);background:var(--surface);padding:24px;width:min(600px,94vw);max-height:92dvh}
dialog::backdrop{background:rgb(0 0 0 / .52)}
#stock-card{font:13px/1.45 monospace;width:100%;height:86px;padding:12px;resize:vertical;white-space:pre;border:1px solid var(--line);border-radius:10px;background:var(--subtle)}
#card-feedback{font-size:14px;color:var(--muted)}
#copy-card{white-space:nowrap}
#card-help{line-height:1.5;margin:10px 0 14px}
#card-help ol{padding-left:22px;margin:10px 0}
.top{justify-content:space-between}
label{display:flex;flex-direction:column;font-size:14px;font-weight:550;gap:5px;margin:12px 0}
label input,label select{font-weight:400}
.spot{background:var(--subtle);border-radius:12px;padding:8px 10px;gap:6px;align-items:flex-end;margin:6px 0}
.spot label,.grid label{flex:1;min-width:0;margin:0}
.spot label:nth-child(3){max-width:80px}
.spot .icon{margin-bottom:3px}
#stock-options[hidden],.step[hidden]{display:none}
#stock-options{border:0;border-radius:12px;padding:12px 14px;margin:8px 0;background:var(--tint);min-width:0}
#stock-options .grid{margin:0 0 8px}
#stock-options .opt{flex-direction:row;align-items:center;gap:8px;margin:10px 0 4px}
#stock-options input[type=checkbox]{width:18px;height:18px;accent-color:var(--accent);margin:0}
#stock-options small{display:block;line-height:1.4}
.spot .step{padding:0;min-width:34px;height:38px;font-size:21px;margin-bottom:1px}
.spot .step:disabled{opacity:.45}
.spot.supply{flex-wrap:wrap}
.spot.supply label:nth-child(-n+2){flex:1 1 calc(50% - 3px)}
.spot.supply label:nth-child(3){order:2;max-width:140px;flex:1}
.spot.supply .less{order:1}
.spot.supply .more{order:3}
.spot.supply .icon{order:4;margin-left:auto}
.spot.supply .step{align-self:flex-end}
.spot.supply input{text-align:center}
#form .row:last-child{margin-top:14px;border-top:1px solid var(--line);padding-top:18px}
.danger,#error{color:color-mix(in srgb,var(--error-color,#db4030) 65%,var(--ink))}
#error{font-weight:550;margin-top:8px;overflow-wrap:anywhere}
#delete-review{overflow-wrap:anywhere;line-height:1.5}
#delete-review~:not(#error){display:none}
#delete-review p{margin-top:12px}
.rescue{margin-top:16px;border-radius:12px;padding:16px;background:var(--tint)}
.rescue p{font-size:14px}
#confirm-delete{background:color-mix(in srgb,currentColor 10%,var(--surface))}
.push{margin-left:auto}
#notice{display:none;pointer-events:none;position:fixed;bottom:24px;left:50%;transform:translateX(-50%);background:var(--ink);color:var(--surface);border-radius:12px;box-shadow:0 6px 28px rgb(0 0 0 / .26);padding:12px 20px;z-index:10;max-width:85vw}
#notice.show{display:block}
.grid{margin:14px 0}
.nested{flex-wrap:wrap;gap:6px}.nested button{padding:9px 10px}
input[readonly]{background:var(--subtle)}
.photo{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin:15px 0}
@media(max-width:780px){
main{margin-top:16px}.hero{padding:20px}.art{display:none}.bar .search{width:100%}.bar .row{width:100%;justify-content:space-between}
.head{display:none}.record{grid-template-columns:minmax(0,1fr) 20px;gap:5px;padding:16px}
.record>ha-icon{grid-column:2;grid-row:1/4}.spot{flex-wrap:wrap}.spot label:first-child,.spot label:nth-child(2){min-width:46%}.spot label:nth-child(3){max-width:none;flex-basis:60%}.spot .icon{margin-left:auto}.spot select,.spot input{width:100%}.flag:before{content:"Home · "}
#scope{max-width:50%}nav{margin-top:12px;gap:20px}nav button{font-size:14px}
header{gap:7px;font-size:16px;padding:8px}header button{padding:7px}header svg{width:28px}.hero .row{font-size:13px}
dialog{padding:16px}#form .row:last-child{gap:4px}#form .row:last-child button{padding:9px}
}
.branch{display:flex;align-items:center;gap:6px;flex-wrap:wrap;padding:13px 16px;background:var(--subtle);border-bottom:1px solid var(--line)}
.trail{display:flex;align-items:center;gap:5px;flex-wrap:wrap;flex:1;min-width:200px;overflow-wrap:anywhere}
.trail button{color:var(--accent-ink);padding:6px;text-decoration:underline;text-underline-offset:3px}
.trail strong{padding:6px;font-size:17px}
.trail ha-icon{--mdc-icon-size:17px;color:var(--muted)}
.branch button{font-size:14px}
.group{padding:12px 22px;background:var(--subtle);color:var(--muted);font-size:13px;font-weight:650}
.branch+.group{background:var(--surface)}
.place{grid-template-columns:minmax(0,1fr) auto 22px}
.place .title{min-width:0}
.place .detail{text-align:right;color:var(--muted);font-size:14px}
.place:focus-visible{outline-offset:-3px}
.shelf{display:grid;grid-template-columns:repeat(var(--columns),minmax(82px,1fr));gap:9px;padding:4px 20px 20px;overflow:auto}
.slot{display:flex;flex-direction:column;align-items:flex-start;justify-content:flex-start;gap:6px;min-height:82px;background:var(--subtle);border:1px solid var(--line);padding:12px 14px;text-align:left}
.slot.full{background:var(--tint);border-color:color-mix(in srgb,var(--accent) 40%,var(--line))}
.slot:hover{border-color:var(--accent)}
.slot strong{font-size:18px;letter-spacing:-.5px}
.slot.full strong{color:var(--accent-ink)}
.slot span{display:block;overflow:hidden;white-space:nowrap;text-overflow:ellipsis;max-width:100%;font-size:14px;font-weight:450}
.slot:not(.full) span{color:var(--muted)}
.slot .slot-label{font-weight:650;font-size:13px}
.slot:has(.slot-label){gap:3px}
summary{cursor:pointer}
@media(max-width:780px){
.branch{padding:10px;gap:4px}.branch button{padding:8px;font-size:13px}.trail{flex-basis:100%;gap:0}
.place{grid-template-columns:minmax(0,1fr) 20px}.place .detail{grid-column:1;margin-left:54px;text-align:left}
.shelf{padding:4px 10px 14px;gap:6px;grid-template-columns:repeat(var(--columns),minmax(56px,1fr))}
.slot{padding:8px 4px;min-height:66px}
.slot span,.slot .slot-label{font-size:12px}
.slot strong{font-size:16px}
.slot .slot-label{white-space:normal;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}
.shelf{gap:4px;padding-inline:7px}
@media(max-width:420px){.slot span,.slot .slot-label{font-size:11px}}
#tools #scope{min-width:84px;flex:1;max-width:50%}.group{padding:10px 14px}
}
.alias-row{grid-template-columns:minmax(0,1fr) minmax(0,1.55fr) minmax(125px,.8fr) 190px;gap:16px}
.alias-entry{display:grid;padding:15px 22px;align-items:center;overflow-wrap:anywhere}
.alias-entry+.alias-entry{border-top:1px solid var(--line)}
.alias-name{font-size:16px;font-weight:650}
.alias-entry .title{min-width:0}
.alias-entry .thumb{width:38px;height:38px}
.alias-actions,.learned{display:flex;align-items:center}
.alias-actions{justify-content:flex-end;gap:3px}
.alias-actions button{padding:10px 9px;font-size:14px;gap:6px;--mdc-icon-size:18px}
.learned{color:var(--accent-ink);font-size:13px;font-weight:650;gap:5px;--mdc-icon-size:16px}
.alias-origin .sub{font-size:12px;margin-top:2px}
.alias-confirm,.alias-target{overflow-wrap:anywhere}
.alias-target{margin:18px 0;padding:13px;background:var(--subtle);border-radius:12px}
.alias-target .push{color:var(--accent-ink);font-size:14px}
textarea[name="alias"]{resize:vertical;font-weight:400;min-height:5em}
.alias-search{display:flex;gap:8px;margin:14px 0}
.alias-search input{flex:1}
#alias-options{max-height:min(40dvh,350px);overflow:auto;border:1px solid var(--line);border-radius:12px}
#alias-options button{width:100%;text-align:left;justify-content:flex-start;padding:12px;overflow-wrap:anywhere}
#alias-options button+button{border-top:1px solid var(--line);border-radius:0}
#alias-options button:focus-visible{outline-offset:-3px}
#alias-options p{padding:18px;text-align:center}
@media(max-width:780px){
  .alias-entry{padding:15px 16px;grid-template-columns:1fr auto;gap:10px 14px}
  .alias-entry>.title{grid-column:1/-1;grid-row:2;font-size:14px}
  .alias-origin{grid-column:2;grid-row:1;text-align:right}
  .alias-origin .learned{justify-content:flex-end}
  .alias-actions{grid-column:1/-1;justify-content:flex-end;margin:-4px -6px -9px 0;gap:10px}
  #tools:has(#alias-source){display:grid;grid-template-columns:1fr 1fr}
  #tools:has(#alias-source) select{width:100%;font-size:14px;padding:10px 6px}
  #add-alias{grid-column:1/-1}
  .alias-search{flex-wrap:wrap}
  .alias-search input{flex-basis:180px}
  .alias-search select{flex:auto}
  .alias-search input,.alias-search select,#form [name="alias"]{font-size:16px}
}
@media(max-width:395px){nav{justify-content:space-between;gap:5px}nav button{padding-inline:0}}
.type-heading{padding-block:6px}
.type-heading button{font-size:14px;color:var(--accent-ink);padding:8px 5px}
/* Quick setup shares the saved shelf's addressing and the active HA theme. */
dialog:has(.setup){width:min(870px,95vw);padding:0}
dialog:has(.type-edit){width:min(610px,95vw)}
.setup.type-edit{grid-template-columns:minmax(0,1fr);gap:8px}
.type-edit>p{overflow-wrap:anywhere}
#form:has(.setup)>.top{padding:19px 24px;border-bottom:1px solid var(--line)}
.setup{display:grid;grid-template-columns:minmax(0,.84fr) minmax(0,1.16fr);gap:26px;padding:21px 24px 0}
.setup [hidden],.setup #unit-single[hidden]{display:none}
.setup label{margin:0 0 13px}
.setup fieldset{margin:0;padding:0;border:0;min-width:0}
.setup fieldset label:last-child{margin:0}
.unit-fields select{width:100%;text-overflow:ellipsis}
.unit-size{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:13px}
.unit-size label{margin:0 0 5px}
.stepper{display:flex;align-items:center;justify-content:space-between;border-radius:10px;border:1px solid var(--line)}
.stepper button{padding:10px;color:var(--accent-ink)}
.stepper input{appearance:textfield;border:0;background:none;min-width:0;width:100%;text-align:center;font-weight:650}
.stepper input::-webkit-inner-spin-button,.stepper input::-webkit-outer-spin-button{-webkit-appearance:none}
.unit-preview{background:var(--subtle);border:1px solid var(--line);border-radius:16px;padding:16px;min-width:0}
#grid-total{margin-bottom:14px}
#grid-total strong{font-size:17px}
#grid-total span{font-size:14px;font-weight:600;color:var(--accent-ink)}
#cells{display:grid;grid-template-columns:repeat(var(--columns),minmax(47px,1fr));overflow:auto;max-height:min(368px,54dvh);gap:5px;padding:3px;margin:-3px;overscroll-behavior:contain}
#cells button,.brushes button{--color:var(--accent);background:var(--surface);border:1px solid var(--line);border-radius:8px}
#cells button{flex-direction:column;gap:0;min-width:0;height:47px;padding:0 2px;line-height:1.25;font-variant-numeric:tabular-nums}
#cells button span{font-size:11px;font-weight:550;white-space:nowrap;text-overflow:ellipsis;overflow:hidden;max-width:100%}
#cells button:hover,.brushes button:hover{border-color:var(--accent)}
#cells button[data-kind="1"],.brushes [data-brush="1"]{--color:var(--warn)}
#cells button[data-kind="2"],.brushes [data-brush="2"]{--color:#a17ee7}
#cells button[data-kind="3"],.brushes [data-brush="3"]{--color:#26a586}
#cells button[data-kind="4"],.brushes [data-brush="4"]{--color:#d97298}
#cells [data-kind]:not([data-kind=""]),.brushes [aria-pressed="true"]{
  border-color:color-mix(in srgb,var(--color) 68%,var(--line));
  color:color-mix(in srgb,var(--ink) 64%,var(--color));
  background:color-mix(in srgb,var(--color) 17%,var(--surface))
}
.type-title{margin:8px 0 2px;font-size:14px;font-weight:600}
.type-title button{font-size:13px;color:var(--accent-ink);padding:7px 6px}
.type-title [aria-pressed="true"]{background:var(--tint);box-shadow:inset 0 0 0 1px var(--accent)}
.brushes{display:flex;flex-wrap:wrap;gap:5px}
.brushes button{padding:8px 7px;font-size:13px;flex:1}
.brushes [aria-pressed="true"]{box-shadow:inset 0 0 0 1px var(--color)}
.unit-preview input.field{width:100%;margin-top:8px}
.unit-preview p{margin:8px 0 0}
#unit-single{display:grid;align-content:center;text-align:center;justify-items:center}
#unit-single .art{display:block;width:74%;margin:0 0 16px}
#unit-single p{max-width:32ch}
#form:has(.setup)>#error{padding:0 24px}
#form:has(.setup)>.row:last-child{position:sticky;bottom:0;background:var(--surface);padding:15px 24px;z-index:1}
@media(max-width:780px){
  #tools:has(#quick){display:grid;grid-template-columns:1fr 1fr}
  #tools:has(#quick) #scope{grid-column:1/-1;width:100%;max-width:none}
  #tools:has(#quick) button{font-size:14px;padding:10px 5px;gap:4px}
  dialog:has(.setup){width:min(520px,96vw);max-height:96dvh}
  #form:has(.setup)>.top{padding:12px 15px}
  .setup{grid-template-columns:minmax(0,1fr);gap:16px;padding:14px 15px 0}
  .unit-preview{padding:12px}
  #form:has(.setup)>#error{padding:0 15px}
  #form:has(.setup)>.row:last-child{padding:10px 15px}
  .setup input,.setup select{font-size:16px}
  #cells{gap:4px}
  #cells button span{font-size:10px;white-space:normal;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;line-height:1.1}
  #cells button{padding:0 1px}
  .brushes button{min-height:40px}
  #unit-single .art{display:none}
}
main.scanned{max-width:740px}
main.scanned :is(.hero,nav,.bar,footer){display:none}
.scan-title{padding:22px;background:var(--tint);overflow-wrap:anywhere}
.scan-title>span{color:var(--accent-ink);font-weight:600}
.scan-title h1{margin:5px 0 16px}
.scan-title .row{gap:8px;flex-wrap:wrap}
.scan-title button{font-size:14px}
.read-only{display:flex;align-items:center;gap:7px;color:var(--accent-ink);font-size:14px;font-weight:600}
div.record.place:hover{background:transparent}
#source{max-width:205px}
.bar:has(#item-type){display:grid;grid-template-columns:minmax(0,1fr) auto}
.bar:has(#item-type) .search{width:100%}
#tools:has(#item-type){display:grid;grid-template-columns:180px 180px 132px 132px auto}
#tools:has(#item-type) select{width:100%;max-width:100%;min-width:0}
@container (max-width:1030px){
  .bar:has(#item-type){grid-template-columns:1fr}
  #tools:has(#item-type){grid-template-columns:1.2fr 1.2fr 1fr 1fr auto}
  .head,.record[data-id]{padding-inline:14px;gap:10px}
  .batch{gap:10px}
}
@container (max-width:850px){
  .head,.record[data-id]{grid-template-columns:minmax(0,1fr) 98px minmax(0,2.4fr) 20px}
  .batch{grid-template-columns:minmax(0,1.25fr) 130px minmax(0,1fr)}
  #tools:has(#item-type) select{padding-inline:6px;font-size:14px}
}
@container (max-width:740px){
  .head{display:none}
  .bar:has(#item-type){grid-template-columns:minmax(0,1.1fr) minmax(0,1fr);gap:8px}
  .bar:has(#item-type) .search{grid-area:1/1/2/3;width:calc(100% - 122px)}
  #tools:has(#item-type){display:contents}
  #tools:has(#item-type) #create{grid-row:1;grid-column:2;justify-self:end;width:114px;padding:11px 10px;font-size:14px}
  .record[data-id]{grid-template-columns:minmax(0,1fr) 20px;gap:6px 12px}
  .record[data-id] .title{grid-column:1}
  .item-type{grid-column:1;margin-left:54px}
  .record[data-id]>ha-icon{grid-column:2;grid-row:1/3}
  .batches{grid-column:1/-1;margin-top:4px}
  .batch{grid-template-columns:minmax(0,1fr) 136px;gap:2px 10px;font-size:14px}
  .batch .usual{grid-column:1}
  .batch :is(.count,.stock-steps){grid-column:2;grid-row:1/3}
  .batch:has(.count:empty){grid-template-columns:minmax(0,1fr) 0}
  #tools:has(#item-type) select{padding:10px 6px;font-size:14px}
}
@media(max-width:780px){
  #tools:has(#source):not(:has(#item-type)){display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr)}
  #tools:has(#quick) :is(#scope,#source){min-width:0;max-width:100%;width:100%;grid-column:auto;padding:10px 6px;font-size:14px}
  #tools:has(#source):not(:has(#scope)) #source{grid-column:1/-1}
}
@media(max-width:420px){
  #tools:has(#source):not(:has(#item-type)){grid-template-columns:minmax(0,1.14fr) minmax(0,1fr)}
  #tools:has(#source) :is(#scope,#source,#item-type,#tag-filter){font-size:13px}
}
@media(max-width:350px){
  #tools:has(#source):not(:has(#item-type)) :is(#scope,#source){grid-column:1/-1}
}
.slot .slot-alias,.slot:not(.full) .slot-alias{color:var(--accent-ink);font-weight:650;white-space:normal;overflow-wrap:anywhere}
.slot:has(.slot-alias) .slot-label{display:block;font-weight:450;white-space:normal;overflow-wrap:anywhere}
.alias-display{color:var(--accent-ink);font-weight:600}
.location-trigger{width:100%;min-width:0;justify-content:space-between;text-align:left;padding:10px 12px;
  border:1px solid var(--line);background:var(--surface);font-weight:400;line-height:1.4}
.location-trigger span{min-width:0;overflow-wrap:anywhere}
.location-trigger ha-icon{flex:none;color:var(--muted);--mdc-icon-size:18px}
#tools .location-trigger span{white-space:nowrap;text-overflow:ellipsis;overflow:hidden}
#tools .location-trigger span b{display:block;overflow:hidden;text-overflow:ellipsis}
#tools .location-trigger{height:100%;min-height:42px;padding-inline:10px;gap:5px}
#tools:has(#item-type) #scope{max-width:100%}
.spot label:has(.location-trigger){align-self:stretch}
.spot .location-trigger{flex:1}
.location-trigger b,.location-match b{color:var(--accent-ink);font-weight:650}
.location-picker{width:min(560px,94vw);padding:0}
.location-picker[open]{display:flex;flex-direction:column;margin:clamp(12px,10dvh,100px) auto auto;max-height:84dvh}
.location-picker .top{padding:14px 18px 8px 22px}
.location-picker .search{width:auto;margin:0 20px 12px;font-size:16px}
.location-picker [role=status]{padding:0 22px 10px}
#location-results{overflow:auto;overscroll-behavior:contain;border-top:1px solid var(--line);max-height:52dvh}
.location-match{display:flex;gap:12px;align-items:center;min-height:48px;padding:12px 22px;cursor:pointer;overflow-wrap:anywhere}
.location-match b,.location-trigger b{display:inline-block;max-width:100%;vertical-align:top}
.location-match+.location-match{border-top:1px solid var(--line)}
.location-match[aria-selected=true]{background:var(--tint);box-shadow:inset 4px 0 var(--accent)}
.location-match:hover{background:var(--hover)}
.location-match ha-icon{margin-left:auto;flex:none;color:var(--accent-ink)}
@media(max-width:540px){
  .spot label:has(.location-trigger),.spot.supply label:has(.location-trigger){flex:1 1 100%}
  .location-picker .search{margin-inline:14px}
  .location-match{padding:12px 16px}
}
.bar[hidden]{display:none}
button.item-type{position:relative;gap:3px;--mdc-icon-size:15px;font-size:12px;padding:6px;min-height:32px}
button.item-type:hover{text-decoration:underline}
.stock-view{padding:clamp(14px,2.5vw,28px);font-variant-numeric:tabular-nums}
.stock-controls{display:grid;grid-template-columns:minmax(0,1fr) 168px 168px 168px;gap:12px}
.stock-controls label{margin:0;min-width:0;display:grid;gap:6px;font-size:13px;color:var(--muted);font-weight:550}
.stock-controls :is(select,input.field){min-width:0;width:100%;height:44px;font-size:15px;color:var(--ink);font-weight:500}
#stock-report{margin-top:24px}
.stock-summary{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));border-radius:13px;background:var(--tint);padding:16px 0}
.stock-summary>div{padding:0 9%;font-size:14px;color:var(--muted);font-weight:550}
.stock-summary>div+div{border-left:1px solid var(--line)}
.stock-summary strong{display:block;color:var(--ink);line-height:1.25;letter-spacing:-.6px;font-size:clamp(22px,3vw,30px);overflow-wrap:anywhere}
.stock-summary>div:nth-child(2) strong{color:var(--accent-ink)}
.stock-caption{color:var(--muted);margin:9px 0 20px;font-size:13px}
.plot-title{display:flex;gap:6px 18px;flex-wrap:wrap;align-items:center;justify-content:space-between;overflow-wrap:anywhere}
.plot-title span{font-size:13px;color:var(--muted)}
.plot-title span:before{display:inline-block;content:"";border-top:2px dashed var(--warn);width:23px;vertical-align:middle;margin-right:7px}
.stock-plot{position:relative;margin:22px 12px 42px 48px;height:clamp(170px,23vw,255px);font-size:12px;color:var(--muted);cursor:crosshair;touch-action:pan-y}
.stock-plot svg,.stock-grid,.stock-tick,.stock-cursor,.stock-grid span,.stock-cursor i{position:absolute}
.stock-plot svg{inset:0;width:100%;height:100%;overflow:visible}
.stock-grid{border-top:1px solid var(--line);width:100%}
.stock-grid span{right:calc(100% + 10px);transform:translateY(-50%);white-space:nowrap}
.stock-tick{top:calc(100% + 10px);transform:translateX(-50%);white-space:nowrap}
.stock-tick.tick-0{transform:none}
.stock-tick.tick-4{transform:translateX(-100%)}
.stock-cursor{height:100%;border-left:1px dotted var(--muted);pointer-events:none}
.stock-cursor i{width:12px;height:12px;border:2px solid var(--surface);background:var(--accent-ink);border-radius:50%;transform:translate(-55%,-50%)}
.stock-readout{font-size:14px;text-align:center;margin-bottom:16px;color:var(--accent-ink);font-weight:550}
.stock-log{border-top:1px solid var(--line);font-size:14px}
.stock-log summary{cursor:pointer;padding-top:14px;font-weight:600}
.stock-log p{margin-top:6px}
.stock-log table{width:100%;border-collapse:collapse;text-align:left;margin-top:12px;overflow-wrap:anywhere}
.stock-log :is(td,th){padding:9px 6px;border-bottom:1px solid var(--line)}
.stock-log :is(td,th):last-child{text-align:right}
.stock-log th{color:var(--muted);font-weight:600}
#more-stock{margin-top:12px}
@container (max-width:780px){
  .stock-controls{grid-template-columns:repeat(2,minmax(0,1fr))}
  .stock-controls :is(select,input.field){padding:8px;font-size:14px}
}
@container (max-width:540px){
  nav{gap:6px;justify-content:space-between}nav button{font-size:13px;padding-inline:0}
  .stock-summary>div{font-size:12px;text-align:center;padding:0 2px}
  .stock-tick.tick-1,.stock-tick.tick-3{display:none}
  .stock-log{font-size:13px}
  .stock-plot{margin-left:38px;margin-right:6px}
}
@container (max-width:330px){
  nav{row-gap:0;justify-content:flex-start;column-gap:12px}
  .stock-controls{grid-template-columns:1fr}
  .stock-summary{grid-template-columns:repeat(2,minmax(0,1fr));row-gap:12px}
}
`;

// Work in the viewer's calendar days, even across daylight saving changes.
const localDay = d => [d.getFullYear(),String(d.getMonth()+1).padStart(2,"0"),String(d.getDate()).padStart(2,"0")].join("-");
const stockDate = (at,options={dateStyle:"medium"}) => new Date(at).toLocaleString(undefined,options);
const stockTime = at => stockDate(at,{dateStyle:"medium",timeStyle:"short"});
const stockNumber = n => n.toLocaleString();
const stockReason = {start:"Opening count",use:"Used",restock:"Restocked",adjust:"Count edited",carry:"Brought forward",end:"Closing count"};

function stockPeriod(range,now){
  const today=localDay(now);
  let start=new Date(now);
  if(range.days==="custom"){
    if(!range.from||!range.to)return {error:"Choose a start and end date."};
    if(range.from>range.to)return {error:"Choose an end date on or after the start date."};
    if(range.to>today)return {error:"Choose an end date no later than today."};
    start=new Date(range.from+"T00:00");
    const until=new Date(range.to+"T00:00");
    until.setDate(until.getDate()+1);
    return {from:+start,to:Math.min(+now,+until-1)};
  }
  start.setHours(0,0,0,0);
  start.setDate(start.getDate()-Number(range.days)+1);
  return {from:range.days==="all"?0:+start,to:+now};
}

function stockPlot(target,points,minimum,unit){
  const maximum=Math.max(minimum,...points.map(p=>p.qty),1);
  const scale=10**Math.max(0,Math.floor(Math.log10(maximum/4)));
  const step=[1,2,3,5,10].map(v=>v*scale).find(v=>v>=maximum/4);
  const ticks=Math.ceil(maximum/step),top=ticks*step;
  const y=qty=>100-qty/top*100;
  const compact=new Intl.NumberFormat(undefined,{notation:"compact",maximumSignificantDigits:3});
  const from=points[0].at,to=points.at(-1).at;
  const span=to-from;
  const format=span<86400000?{timeStyle:span<300000?"medium":"short"}:
    {day:"numeric",month:"short",...(span>31536000000?{year:"2-digit"}:{})};
  const labels=span<1000?[4]:span<5000||(span>=86400000&&span<172800000)?[0,4]:
    span>=172800000&&span<345600000?[0,2,4]:[0,1,2,3,4];
  const x=at=>to===from?100:(at-from)/(to-from)*100;
  const path=points.map(({at,qty},i)=>`${i?"H":"M"}${x(at)}${i?"V":" "}${y(qty)}`).join("");
  target.innerHTML=`<div class="plot-title"><strong>Quantity on hand${unit?` (${esc(unit)})`:""}</strong>
    ${minimum?`<span>Current reorder level · ${stockNumber(minimum)}</span>`:""}</div>
    <div class="stock-plot" tabindex="0" role="slider" aria-label="Quantity over time" aria-valuemin="0" aria-valuemax="${points.length-1}">
      ${Array.from({length:ticks+1},(_,i)=>`<div class="stock-grid" style="top:${y(i*step)}%"><span>${esc(compact.format(i*step))}</span></div>`).join("")}
      ${labels.map(i=>`<span class="stock-tick tick-${i}" style="left:${i*25}%">${esc(stockDate(from+span*i/4,format))}</span>`).join("")}
      <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
        <path fill="var(--accent)" fill-opacity=".12" d="${path}V100H0Z"/>
        ${minimum?`<path fill="none" stroke="var(--warn)" stroke-width="1.5" stroke-dasharray="6 5" vector-effect="non-scaling-stroke" d="M0 ${y(minimum)}H100"/>`:""}
        <path fill="none" stroke="var(--accent-ink)" stroke-width="2.6" stroke-linejoin="round" vector-effect="non-scaling-stroke" d="${path}"/>
      </svg>
      <div class="stock-cursor"><i></i></div>
    </div>
    <div class="stock-readout"></div>`;
  const plot=target.querySelector(".stock-plot"),cursor=plot.querySelector(".stock-cursor");
  const readout=target.querySelector(".stock-readout");
  let index;
  function show(i,at=points[i].at){
    index=i;
    const {qty,kind,delta}=points[i];
    const event=at===points[i].at?` · ${stockReason[kind]}${delta?" "+stockNumber(kind==="adjust"?delta:Math.abs(delta)):""}`:"";
    const time=span<300000?stockDate(at,{timeStyle:"medium"}):stockTime(at);
    readout.textContent=`${time} · ${stockNumber(qty)} on hand${event}`;
    cursor.style.left=x(at)+"%";
    cursor.firstElementChild.style.top=y(qty)+"%";
    plot.setAttribute("aria-valuenow",i);
    plot.setAttribute("aria-valuetext",readout.textContent);
  }
  show(points.length-1);
  plot.onpointermove=plot.onpointerdown=e=>{
    const box=plot.getBoundingClientRect();
    const at=from+(to-from)*Math.max(0,Math.min(1,(e.clientX-box.left)/box.width));
    show(points.findLastIndex(p=>p.at<=at),at);
  };
  plot.onpointerleave=e=>{if(e.pointerType==="mouse")show(points.length-1)};
  plot.onkeydown=e=>{
    const i={ArrowLeft:index-1,ArrowDown:index-1,ArrowRight:index+1,ArrowUp:index+1,Home:0,End:points.length-1}[e.key];
    if(Number.isInteger(i)){e.preventDefault();show(Math.max(0,Math.min(i,points.length-1)))}
  };
}

class StoragePanel extends HTMLElement {
  constructor(){
    super();
    this.root=this.attachShadow({mode:"open"});
    this.session=0;
  }

  initReader(){
    this.root.innerHTML=`<style>${styles}</style>
      <header><button id="menu" title="Menu">${glyph("menu")}</button>${brand} Storage Assistant
        <div class="actions"><button id="refresh" title="Refresh">${glyph("refresh")}</button></div></header>
      <main class="scanned"><section id="list" aria-live="polite"></section></main>
      <div role="status" id="notice"></div>`;
    this.$("#menu").onclick=()=>this.dispatchEvent(new CustomEvent("hass-toggle-menu",{bubbles:true,composed:true}));
    this.$("#refresh").onclick=()=>this.load(true);
  }

  async loadLabel(manual){
    const list=this.$("#list"),location=this.scanId;
    const message=(title,detail)=>`<div class="empty">${this.thumbnail({},"qrcode-scan")}<h2>${title}</h2><p>${detail}</p></div>`;
    const missing=message("Location unavailable","This label is invalid or the location has been removed.");
    if(!location||location==="missing"){
      list.innerHTML=location?missing:message("Scan a storage label","Use your phone’s camera to scan a QR code on a compartment and see what’s inside.");
      return;
    }
    if(this.reading)return;
    const request=this.reading={};
    if(!list.children.length)list.innerHTML=message("Loading contents…","");
    try{
      const result=await this.ha.callWS({type:"storage_assistant/contents",location});
      if(this.reading!==request)return;
      const rows=result.items.map(item=>{
        const detail=item.spots.map(s=>[s.location,quantity(item,s)].filter(Boolean).join(" ")).join(" · ");
        return `<div class="record place"><span class="title">${this.thumbnail({},"package-variant-closed")}${esc(item.name)}</span>
          <span class="detail">${esc(detail)}</span></div>`;
      });
      list.innerHTML=`<section class="scan-title">
        ${scanHeading(result,result.parent)}
        <div class="read-only">${glyph("eye-outline")}Read only</div></section>
        <div class="group">Contents · ${rows.length} item${rows.length===1?"":"s"}</div>
        ${rows.join("")||'<div class="empty">Nothing stored here yet.</div>'}`;
      if(manual)this.notify("Contents refreshed");
    }catch(err){
      if(this.reading!==request)return;
      list.innerHTML=err.code==="not_found"?missing:err.code==="unauthorized"?
        message("Sharing is turned off","Ask your Home Assistant administrator to enable household label scans."):
        message("Unable to load contents","Check your connection and tap Refresh.");
    }finally{
      if(this.reading===request)this.reading=null;
    }
  }

  initAdmin(){
    this.root.innerHTML=`<style>${styles}</style>
      <header><button id="menu" title="Menu">${glyph("menu")}</button>${brand} Storage Assistant
      <div class="actions"><button id="guide" title="Voice guide">${glyph("help-circle-outline")}</button><button id="refresh" title="Refresh">${glyph("refresh")}</button>
      <button id="export" title="Export inventory as JSON">${glyph("download-outline")}</button></div></header>
      <main>
        <section class="hero">
          <div class="intro"><h1>Household inventory</h1><div class="row" id="counts">Loading inventory…</div>
          <form id="speech"><span>${glyph("waveform")}</span>
          <input aria-label="Storage command" maxlength="500" placeholder="Try “Find batteries”" autocomplete="off">
          <button class="icon" title="Run storage command">${glyph("arrow-right")}</button></form>
          <div id="reply" role="status"></div></div>${art}
        </section>
        <nav>${[["items","Items"],["places","Locations"],["aliases","Aliases"],["stock","Stock history"],["history","History"]].map(([tab,label])=>`<button data-tab="${tab}">${label}</button>`).join("")}</nav>
        <div class="bar">
          <div class="search">${glyph("magnify")}<input id="q" type="search" placeholder="Search inventory" aria-label="Search inventory"></div>
          <div class="row" id="tools"></div>
        </div>
        <section id="list"></section>
        <footer><span id="size"></span><button id="undo">${glyph("undo")}Undo last edit</button></footer>
      </main>
      <dialog><form id="form"></form></dialog><div role="status" id="notice"></div>`;
    this.$("#menu").onclick=()=>this.dispatchEvent(new CustomEvent("hass-toggle-menu",{bubbles:true,composed:true}));
    this.$("#guide").onclick=()=>this.guide();
    this.$("#refresh").onclick=()=>this.load(true);
    this.$("#export").onclick=async()=>{
      if(!this.data)return;
      let snapshot;
      try{({snapshot}=await this.request("export"))}
      catch(e){this.notify(e.message||"Could not export inventory.");return}
      const a=document.createElement("a");
      a.download="storage-assistant-"+new Date().toISOString().slice(0,10)+".json";
      a.href=URL.createObjectURL(new Blob([JSON.stringify(snapshot,null,2)],{type:"application/json"}));
      a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
    };
    this.$("#speech").onsubmit=e=>{
      e.preventDefault();
      const input=this.$("#speech input");
      if(input.value.trim())this.command(input.value.trim());
    };
    this.$("#q").oninput=e=>{this.query=e.target.value.toLowerCase().trim();this.drawList()};
    this.$("#undo").onclick=()=>this.command("Undo last storage change");
    this.$("nav").onclick=e=>{
      const t=e.target.closest("button")?.dataset.tab;
      if(t)this.changeTab(t);
    };
    this.$("#list").onclick=e=>{
      const button=e.target.closest("button");
      if(!button)return;
      const {id,create,open,view,item}=button.dataset;
      if(button.dataset.stock)return this.adjustStock(button);
      if(button.dataset.stockHistory){
        this.stockId=button.dataset.stockHistory;
        return this.changeTab("stock");
      }
      if(button.dataset.aliasAction)return this.aliasEditor(button.closest(".alias-entry").dataset,button.dataset.aliasAction==="remove");
      if(button.hasAttribute("data-labels"))this.printLabels();
      else if(button.hasAttribute("data-types"))this.quickSetup(this.scope);
      else if(open!==undefined)this.changeTab(this.data.places[open]?.catch_all?"items":"places",open);
      else if(view)this.changeTab("items",view);
      else if(item)this.editor("items",item);
      else if(create==="unit")this.quickSetup();
      else if(create)this.editor(create,null,this.scope);
      else if(id)this.editor(this.tab,id);
    };
  }

  $(query){return this.root.querySelector(query)}
  set hass(value){
    const admin=value.user?.is_admin===true;
    const changed=this.admin!==admin || this.ha?.user?.id!==value.user?.id;
    this.ha=value;
    if(changed){
      // Never keep another user's data or accept their outstanding responses.
      this.session++;
      this.admin=admin;
      this.stockId="";
      this.stockRange={days:"30"};
      this.stockPending=false;
      this.loading=false;
      this.reading=null;
      this.data=null;
      this.paths=[];
      this.tab="items";
      this.scope=this.scanId||"";
      this.aliasSource=this.aliasKind="";
      this.query="";
      this.source=this.itemTypeFilter=this.tagFilter="";
      if(admin)this.initAdmin();else this.initReader();
    }
    // Native controls should follow the HA profile, even when the OS differs.
    const dark=value.themes?.darkMode;
    const mode=dark==null?"auto":dark?"dark":"light";
    if(this.dataset.mode!==mode)this.dataset.mode=mode;
    if(this.isConnected && (changed||(admin&&!this.data)))this.load();
  }
  set route(value){
    if(value?.path!=null)this.setTarget(value.path);
  }
  connectedCallback(){
    if(window.location.pathname.startsWith("/storage-assistant/"))this.setTarget(window.location.pathname);
    if(this.ha)this.load();
    this.poll=setInterval(()=>{if(!document.hidden && !this.$("dialog[open]"))this.load()},15000);
  }
  disconnectedCallback(){clearInterval(this.poll);clearTimeout(this.noticeTimer);this.reading=null}
  notify(text){
    const n=this.$("#notice");
    n.textContent=text;n.className="show";
    clearTimeout(this.noticeTimer);
    this.noticeTimer=setTimeout(()=>n.className="",4000);
  }
  async request(action, fields={}){
    if(!this.admin)throw Error("Administrator access required.");
    const session=this.session;
    const res=await this.ha.callWS({type:"storage_assistant/panel",action,revision:this.data?.revision??-1,...fields});
    if(session!==this.session)throw Error("The signed-in user changed.");
    if(res.inventory && (!this.data || res.inventory.revision>=this.data.revision)){
      this.householdScans=res.household_scans===true;
      this.shoppingAvailable=res.shopping_available===true;
      this.exposeConsumables=res.expose_consumables===true;
      this.data=res.inventory;this.draw();
    }
    return res;
  }
  async load(manual=false){
    if(!this.ha)return;
    if(!this.admin)return this.loadLabel(manual);
    if(this.loading)return;
    this.loading=true;
    try{await this.request("list",manual?{revision:-1}:{});if(manual)this.notify("Inventory refreshed")}
    catch(e){this.notify(e.message || "Could not load Storage Assistant")}
    finally{this.loading=false}
  }
  async adjustStock(button){
    if(!this.admin||this.stockPending||button.disabled)return;
    const {stock:operation,location:location_id}=button.dataset;
    const identifier=button.closest(".record").dataset.id;
    const session=this.session,keyboard=button.matches(":focus-visible");
    const steps=this.root.querySelectorAll("[data-stock]:not(:disabled)");
    this.stockPending=true;
    for(const step of steps)step.disabled=true;
    try{
      const result=await this.request("adjust_stock",{fields:{kind:"items",identifier,location_id,operation}});
      this.notify(result.speech);
    }catch(e){
      if(session!==this.session)return;
      this.notify(e.message||"Could not confirm the change. Check the count before trying again.");
      await this.load();
    }finally{
      if(session===this.session){
        this.stockPending=false;
        for(const step of steps)step.disabled=false;
        if(keyboard&&!this.root.activeElement){
          const row=[...this.root.querySelectorAll(".record[data-id]")].find(r=>r.dataset.id===identifier);
          const next=[...row?.querySelectorAll("[data-stock]:not(:disabled)")||[]]
            .find(b=>b.dataset.stock===operation&&b.dataset.location===location_id);
          (next||row?.querySelector(".title")||this.$("#q"))?.focus({preventScroll:true});
        }
      }
    }
  }
  async command(text){
    const input=this.$("#speech input");
    if(input.disabled)return;
    input.disabled=true;
    try{
      const res=await this.request("command",{text});
      input.value="";
      this.$("#reply").textContent=res.speech;
      input.placeholder=res.follow?"Reply or say cancel":"Try “Find batteries”";
      if(text==="Undo last storage change")this.notify(res.speech);
    }catch(e){this.$("#reply").textContent=e.message}
    finally{input.disabled=false;input.focus()}
  }
  changeTab(tab,scope=""){
    if(tab!==this.tab)this.aliasSource=this.aliasKind="";
    if(tab!==this.tab||(scope&&this.source==="ha"))this.source="";
    if(this.scanId){
      this.scanId="";
      if(location.pathname.startsWith("/storage-assistant/contents/")){
        history.replaceState(history.state,"","/storage-assistant");
        window.dispatchEvent(new CustomEvent("location-changed",{detail:{replace:true}}));
      }
    }
    this.tab=tab;this.scope=scope;
    this.itemTypeFilter=this.tagFilter="";
    this.$("#q").value=this.query="";
    this.draw();
    const controls=this.$(tab==="stock"?"nav":".bar");
    if(controls.getBoundingClientRect().top<this.getBoundingClientRect().top)
      controls.scrollIntoView({block:"start"});
  }
  path(id,display=true){
    const parts=[];
    while(id){
      const p=this.data.places[id];
      parts.unshift(display&&!parts.length?displayTitle(p):placeTitle(p));
      id=p.parent;
    }
    return parts.join("  /  ");
  }
  locationText(id,path=this.path(id)){
    const words=[path];
    for(let p=this.data.places[id];p;p=this.data.places[p.parent]){
      words.push(...(p.aliases||[]),...(p.area_aliases||[]));
    }
    return words.join(" ");
  }
  contains(id,parent){
    while(id && id!==parent)id=this.data.places[id].parent;
    return id===parent;
  }
  matchesSource(id){
    const room=!!this.data.places[id]?.area_id;
    return !this.source||(this.source==="ha"?room:!room);
  }
  options(selected,exclude=null,forParent=false){
    return this.paths.filter(([id])=>(!forParent||!this.data.places[id].catch_all)&&
      (!exclude||!this.contains(id,exclude))).map(([id,path])=>
      `<option value="${esc(id)}" ${selected===id?"selected":""}>${esc(path)}</option>`).join("");
  }
  // Keep the original options, values and FormData handling for every field.
  searchableLocation(select,label){
    if(!select.options.length)return;
    if(select.selectedIndex<0)select.selectedIndex=0;
    const button=document.createElement("button");
    button.type="button";
    button.className="location-trigger";
    button.setAttribute("aria-haspopup","dialog");
    if(select.id){button.id=select.id;select.removeAttribute("id")}
    select.before(button);
    select.hidden=true;
    const caption=option=>{
      const alias=this.data.places[option.value]?.display_alias;
      return alias?`${esc(this.path(option.value,false))} <b>[${esc(alias)}]</b>`:esc(option.text);
    };
    const sync=()=>{
      const option=select.selectedOptions[0];
      button.title=option.text;
      button.setAttribute("aria-label",label+" · "+option.text);
      button.innerHTML=`<span>${caption(option)}</span>${glyph("chevron-down")}`;
    };
    sync();
    button.onclick=()=>{
      const choices=Array.from(select.options).filter(o=>!o.disabled&&(!select.required||o.value))
        .map(option=>({value:option.value,html:caption(option),text:this.locationText(option.value,option.text)}));
      this.pickLocation(label,choices,select.value,value=>{
        select.value=value;
        sync();
        select.dispatchEvent(new Event("change",{bubbles:true}));
      });
    };
    select.oninvalid=event=>{event.preventDefault();button.focus();button.click()};
  }
  pickLocation(label,choices,current,choose){
    const dialog=document.createElement("dialog");
    dialog.className="location-picker";
    dialog.setAttribute("aria-labelledby","location-heading");
    dialog.innerHTML=`<div class="top"><h2 id="location-heading">${esc(label)}</h2>
      <button type="button" class="icon" aria-label="Cancel">${glyph("close")}</button></div>
      <div class="search">${glyph("magnify")}<input role="combobox" autocomplete="off" autofocus
        aria-label="Search locations" aria-autocomplete="list" aria-expanded="true" aria-controls="location-results"
        placeholder="Room, unit, code, type or alias"></div>
      <p class="muted" role="status"></p>
      <div id="location-results" role="listbox" aria-label="${esc(label)}"></div>`;
    this.root.append(dialog);
    const input=dialog.querySelector("input"),list=dialog.querySelector("[role=listbox]");
    let results=[],active=-1;
    const highlight=index=>{
      list.children[active]?.setAttribute("aria-selected","false");
      active=index;
      const row=list.children[active];
      if(!row){input.removeAttribute("aria-activedescendant");return}
      row.setAttribute("aria-selected","true");
      input.setAttribute("aria-activedescendant",row.id);
      row.scrollIntoView({block:"nearest"});
    };
    const render=()=>{
      const match=matchesLocation(input.value);
      results=choices.filter(c=>match(c.text));
      dialog.querySelector("[role=status]").textContent=results.length?
        results.length+(results.length===1?" match":" matches"):"No matches. Try another name or code.";
      list.innerHTML=results.map((c,i)=>`<div class="location-match" id="location-${i}" data-index="${i}" role="option"
        aria-selected="false"><span>${c.html}</span>${c.value===current?glyph("check"):""}</div>`).join("");
      active=-1;
      list.scrollTop=0;
      const previous=input.value?-1:results.findIndex(c=>c.value===current);
      highlight(results.length?Math.max(0,previous):-1);
    };
    const select=index=>{
      if(!results[index])return;
      dialog.close();
      choose(results[index].value);
    };
    input.oninput=render;
    input.onkeydown=e=>{
      if(e.isComposing)return;
      if(e.key==="Enter"){e.preventDefault();select(active)}
      if(results.length&&["ArrowUp","ArrowDown"].includes(e.key)){
        e.preventDefault();
        highlight((active+(e.key==="ArrowDown"?1:-1)+results.length)%results.length);
      }
    };
    list.onclick=e=>{
      const row=e.target.closest("[role=option]");
      if(row)select(Number(row.dataset.index));
    };
    dialog.querySelector("button").onclick=()=>dialog.close();
    dialog.onclose=()=>dialog.remove();
    dialog.showModal();
    render();
  }
  draw(){
    if(!this.data)return;
    const {items,places}=this.data;
    if(this.scope && !["away","low"].includes(this.scope) && !places[this.scope])this.scope="";
    const n=Object.keys(items).length;
    const rooms=Object.keys(places).filter(id=>places[id].area_id);
    const m=Object.keys(places).length-rooms.length;
    const low=Object.values(items).filter(isLow).length;
    const away=Object.values(items).filter(i=>i.spots.some(p=>p.qty!==0&&p.at!==p.home&&!places[p.home].catch_all)).length;
    const catchAll=Object.keys(places).find(id=>places[id].catch_all===1);
    const waiting=catchAll?Object.values(items).filter(i=>i.spots.some(
      s=>places[s.at].catch_all||places[s.home].catch_all)).length:0;
    this.paths=Object.keys(places).map(id=>[id,this.path(id)]).sort(([a,x],[b,y])=>
      (places[a].catch_all||0)-(places[b].catch_all||0)||x.localeCompare(y,undefined,{numeric:true}));
    this.$("main").classList.toggle("scanned",!!this.scanId);
    if(this.scanId)return this.drawScan();
    this.$("#counts").innerHTML=`<span>${n} item${n===1?"":"s"}</span>${rooms.length?`<span>${rooms.length} room${rooms.length===1?"":"s"}</span>`:""}<span>${m} location${m===1?"":"s"}</span><button id="away">${away} to put away</button>
      <button id="low">${low} low stock</button>
      ${this.exposeConsumables?`<button id="dashboard">Dashboard card</button>`:""}${waiting?`<button id="reassign">${waiting} to reassign</button>`:""}`;
    if(this.exposeConsumables)this.$("#dashboard").onclick=()=>this.dashboardCard();
    if(waiting)this.$("#reassign").onclick=()=>{this.source="";this.changeTab("items",catchAll)};
    this.$("#low").onclick=()=>{this.source="";this.changeTab("items","low")};
    this.$("#away").onclick=()=>this.changeTab("items","away");
    this.root.querySelectorAll("[data-tab]").forEach(b=>{
      b.classList.toggle("active",b.dataset.tab===this.tab);
      b.setAttribute("aria-pressed",b.dataset.tab===this.tab);
    });
    this.$(".bar").hidden=this.tab==="stock";
    if(this.tab==="stock")return this.drawStock();
    this.$("#q").placeholder={items:"Search items and details",places:"Search locations and items",aliases:"Search aliases, items or locations",history:"Search changes"}[this.tab];
    if(this.tab==="aliases")return this.aliasFilters();
    const isItem=this.tab==="items";
    const tags=isItem?tagChoices(items):[];
    if(!tags.some(t=>t.toLowerCase()===this.tagFilter))this.tagFilter="";
    const roomChoices=this.paths.filter(([id])=>places[id].area_id).map(([id,title])=>
      `<option value="${esc(id)}">${esc(title)}</option>`).join("");
    this.$("#tools").innerHTML=this.tab==="history"?"":`
      <select id="source" aria-label="Location source">
        <option value="">All sources</option><option value="created">Created locations</option>
        <option value="ha">Home Assistant rooms</option>
      </select>
      ${isItem?`<select id="scope" aria-label="Filter by location"><option value="">All locations</option>
      <option value="away">To put away</option><option value="low">Low stock</option>${this.source==="ha"?roomChoices:this.options(this.scope)}</select>`:
        rooms.length?`<select id="scope" aria-label="Go to room"><option value="">All rooms</option>${roomChoices}</select>`:""}
      ${isItem?`<select id="item-type" aria-label="Filter by item type">
        <option value="">All types</option><option value="reusable">Reusable</option>
        <option value="consumable">Consumable</option>
      </select>
      <select id="tag-filter" aria-label="Filter by tag">
        <option value="">All tags</option>
        ${tags.map(t=>`<option value="${esc(t.toLowerCase())}">${esc(t)}</option>`).join("")}
      </select>`:""}
      <button id="create" class="${isItem?"primary":"secondary"}">${glyph("plus")}Add ${isItem?"item":this.scope?"sublocation":"location"}</button>
      ${isItem?"":`<button id="quick" class="primary">${glyph("view-grid-plus-outline")}Quick setup</button>`}`;
    if(this.$("#source")){
      this.$("#source").value=this.source;
      this.$("#source").onchange=e=>{
        this.source=e.target.value;
        if(this.source==="ha"&&(this.tab==="places"||
            (!["away","low"].includes(this.scope)&&!this.matchesSource(this.scope))))this.scope="";
        this.draw();
        this.$("#source").focus();
      };
    }
    if(isItem){
      const typeFilter=this.$("#item-type");
      typeFilter.value=this.itemTypeFilter;
      typeFilter.onchange=()=>{this.itemTypeFilter=typeFilter.value;this.drawList()};
      const tagFilter=this.$("#tag-filter");
      tagFilter.value=this.tagFilter;
      tagFilter.onchange=()=>{this.tagFilter=tagFilter.value;this.drawList()};
    }
    if(this.$("#quick"))this.$("#quick").onclick=()=>this.quickSetup();
    if(this.$("#create"))this.$("#create").onclick=()=>this.editor(this.tab,null,this.scope);
    const scope=this.$("#scope");
    if(scope){
      scope.value=isItem?this.scope:rooms.find(id=>this.contains(this.scope,id))||"";
      scope.onchange=e=>{
        if(!isItem)this.changeTab("places",e.target.value);
        else{this.scope=e.target.value;this.drawList()}
      };
      this.searchableLocation(scope,isItem?"Filter by location":"Go to room");
    }
    this.drawList();
  }
  thumbnail(item,icon,peach=false){
    return item.photo?`<img alt="" class="thumb" src="${esc(item.photo)}">`:
      `<span class="thumb ${peach?"peach":""}">${glyph(icon)}</span>`;
  }
  drawPlaces(){
    const {places,items}=this.data;
    const here=this.scope;
    const search=this.query;
    const test=matchesLocation(search);
    const match=values=>test(values.join(" "));
    const number=(n,unit)=>n+" "+unit+(n===1?"":"s");
    const open=(id,body,cls="record place")=>
      `<button class="${cls}" data-open="${esc(id)}">${body}</button>`;
    const group=title=>`<div class="group">${esc(title)}</div>`;
    const parents=[];
    for(let id=here;id;id=places[id].parent)parents.unshift(id);
    let html="";
    if(here){
      const crumbs=parents.map(id=>glyph("chevron-right")+(id===here?
        `<strong aria-current="location">${esc(displayTitle(places[id]))}</strong>`:open(id,esc(displayTitle(places[id])),""))).join("");
      html=`<div class="branch"><div class="trail" aria-label="Location path">${open("","Home","")}${crumbs}</div>
        <button data-id="${esc(here)}">${glyph("pencil-outline")}Edit</button>
        <button data-labels>${glyph("printer-outline")}Print labels</button>
        <button data-view="${esc(here)}">View all items</button>
        <button class="secondary" data-create="items">${glyph("plus")}Add item</button></div>`;
    }

    // Index current contents once. Count an item stored in two compartments only once per room.
    const children=new Map(), contents=new Map();
    for(const [id] of this.paths){
      const parent=places[id].parent||"";
      if(!children.has(parent))children.set(parent,[]);
      children.get(parent).push(id);
    }
    const direct=[];
    for(const [id,item] of Object.entries(items).sort((a,b)=>a[1].name.localeCompare(b[1].name))){
      const visible=[];
      for(const spot of item.spots){
        if(spot.qty===0)continue;
        for(let p=spot.at;p;p=places[p].parent){
          if(!contents.has(p))contents.set(p,new Set());
          contents.get(p).add(item.name);
        }
        if(this.matchesSource(spot.at)&&(search?(!here||this.contains(spot.at,here)):spot.at===here))visible.push(spot);
      }
      if(!visible.length)continue;
      const description=descriptionText(item);
      if(!match([item.name,...item.aliases,description]))continue;
      const detail=visible.map(s=>[search?this.path(s.at):"",quantity(item,s)].filter(Boolean).join(" ")).join(" · ");
      direct.push(`<button class="record place" data-item="${esc(id)}">
        <span class="title">${this.thumbnail(item,"package-variant-closed")}<span>${esc(item.name)}${descriptionPreview(description,search)}</span></span>
        <span class="detail">${esc(detail)}</span>${glyph("chevron-right")}</button>`);
    }
    // Promote units in HA rooms to the root of the created view. Keep their own hierarchy.
    const promoted=!here&&this.source==="created";
    let ids;
    if(search){
      ids=this.paths.filter(([id,path])=>id!==here&&(!here||this.contains(id,here))&&this.matchesSource(id)&&
        test(this.locationText(id,path))).map(([id])=>id);
    }else if(promoted){
      ids=this.paths.map(([id])=>id).filter(id=>!places[id].area_id&&
        (!places[id].parent||places[places[id].parent].area_id));
    }else ids=(children.get(here)||[]).filter(id=>this.matchesSource(id));
    const row=id=>{
      const p=places[id], count=contents.get(id)?.size||0, sub=children.get(id)?.length||0;
      if(p.catch_all){
        const waiting=Object.values(items).filter(item=>item.spots.some(s=>this.contains(s.at,id)||this.contains(s.home,id))).length;
        return open(id,`<span class="title">${this.thumbnail(p,"archive-outline")}<span>${esc(p.name)}<span class="sub">Review items from deleted locations</span></span></span>
          <span class="detail">${number(waiting,"item")}</span>${glyph("chevron-right")}`);
      }
      const preview=(search||promoted)?this.path(p.parent):(children.get(id)||[]).slice(0,3).map(k=>places[k].name).join(" · ")+(sub>3?" …":"");
      const label=[sub?number(sub,"location"):"",count?number(count,"item"):sub?"":"Empty"].filter(Boolean).join(" · ");
      return open(id,`<span class="title">${this.thumbnail(p,p.area_id?"home-outline":"archive-outline")}
        <span>${esc(displayTitle(p))}${preview?`<span class="sub">${esc(preview)}</span>`:""}</span></span>
        <span class="detail">${label}</span>${glyph("chevron-right")}`);
    };
    if(!here&&!search){
      const rooms=ids.filter(id=>places[id].area_id), other=ids.filter(id=>!places[id].area_id);
      if(rooms.length)html+=group("Home Assistant rooms")+rooms.map(row).join("");
      if(other.length)html+=group(promoted?"Created locations":rooms.length?"Other locations":"Locations")+other.map(row).join("");
    }else{
      const layout=!search && gridLayout(places,here,ids);
      const drawn=new Set();
      if(layout){
        const {rows,columns,across,cells}=layout;
        html+=`<div class="group top type-heading"><span>Compartments · ${number(columns,"column")} × ${number(rows,"row")}</span>
          <button data-types>${glyph("pencil-outline")}Edit types</button></div>
          <div class="shelf" style="--columns:${columns}">`;
        for(let r=0;r<rows;r++)for(let c=0;c<columns;c++){
          const code=address(r,c,across);
          const id=cells.get(code), {compartment_label:label,display_alias:alias}=places[id];
          const names=[...(contents.get(id)||[])];
          const summary=names.length?names[0]+(names.length>1?" +"+(names.length-1):""):children.has(id)?number(children.get(id).length,"location"):"Empty";
          const detail=alias?
            `<span class="slot-alias">${esc(alias)}</span><span class="slot-label" title="${esc(names.join(", "))}">${esc([label,names.length?number(names.length,"item"):summary].filter(Boolean).join(" · "))}</span>`:
            `${label?`<span class="slot-label">${esc(label)}</span>`:""}<span title="${esc(names.join(", "))}">${esc(summary)}</span>`;
          html+=open(id,`<strong>${code}</strong>${detail}`,
            "slot"+(names.length||children.has(id)?" full":""));
          drawn.add(id);
        }
        html+="</div>";
      }
      const rest=ids.filter(id=>!drawn.has(id));
      if(rest.length)html+=group(search?"Matching locations":"Sublocations")+rest.map(row).join("");
    }
    if(direct.length)html+=group(search?"Matching items":"Stored here")+direct.join("");
    if(!ids.length&&!direct.length){
      html+=search?`<div class="empty"><h2>No matches</h2><p>Try another name or location source.</p></div>`:
        this.source&&!here?`<div class="empty"><h2>${promoted?"No created locations":"No Home Assistant rooms"}</h2><p>${promoted?"Use Quick setup to add your first storage unit.":"Rooms appear here when you add areas in Home Assistant."}</p></div>`:
        this.source&&places[here].area_id?`<div class="empty"><h2>No created locations here</h2><p>Choose All sources to see items stored directly in this room.</p></div>`:
        `<div class="empty">${this.thumbnail({},"archive-outline")}<h2>${here?"Nothing stored here yet":"Add a location"}</h2>
        <p>${here?"Add an item here, or create a location inside "+esc(places[here].name)+".":"Home Assistant rooms appear here automatically."}</p>
        <button class="secondary" data-create="${here?"items":"places"}">${glyph("plus")}${here?"Add item here":"Add location"}</button></div>`;
    }
    this.$("#list").innerHTML=html;
    const total=search?direct.length:here?contents.get(here)?.size||0:Object.keys(items).length;
    this.$("#size").textContent=number(ids.length,"location")+
      (this.source&&!search?"":" · "+number(total,"item")+(search?"":" in total"));
  }

  aliasFilters(){
    const tools=this.$("#tools");
    tools.innerHTML=`<select id="alias-source" aria-label="Alias source">
      <option value="">All aliases</option><option value="learned">Learned</option><option value="other">Other aliases</option>
      </select><select id="alias-kind" aria-label="Alias type">
      <option value="">All types</option><option value="items">Items</option><option value="places">Locations</option>
      </select><button id="add-alias" class="primary">${glyph("plus")}Add alias</button>`;
    this.$("#add-alias").onclick=()=>this.pickAliasTarget();
    const source=this.$("#alias-source"),kind=this.$("#alias-kind");
    source.value=this.aliasSource||"";
    kind.value=this.aliasKind||"";
    source.onchange=kind.onchange=()=>{
      this.aliasSource=source.value;this.aliasKind=kind.value;
      this.drawAliases();
    };
    this.drawAliases();
  }

  drawAliases(){
    const terms=this.query.split(/\s+/).map(matchesQuery);
    const rows=[];
    let total=0;
    for(const kind of ["items","places"]){
      const isItem=kind==="items";
      for(const [id,record] of Object.entries(this.data[kind])){
        // Only the local aliases are editable. HA room aliases belong to the area registry.
        if(record.catch_all||!record.aliases?.length)continue;
        total+=record.aliases.length;
        if(this.aliasKind&&this.aliasKind!==kind)continue;
        const title=isItem?record.name:placeTitle(record);
        const path=isItem?record.spots.map(s=>this.path(s.at)).join(" · "):this.path(record.parent);
        for(const alias of record.aliases){
          const info=Object.hasOwn(record.learned_aliases||{},alias)?record.learned_aliases[alias]:null;
          if(this.aliasSource&&this.aliasSource!==(info?"learned":"other"))continue;
          const text=[alias,title,path].join(" ");
          if(terms.every(match=>match(text)))rows.push({kind,id,alias,info,title,path,record});
        }
      }
    }
    rows.sort((a,b)=>(b.info?.at||"").localeCompare(a.info?.at||"")||
      a.alias.localeCompare(b.alias,undefined,{sensitivity:"base",numeric:true})||a.title.localeCompare(b.title));
    const list=this.$("#list");
    this.$("#size").textContent=`${rows.length}${rows.length===total?"":" of "+total} ${total===1?"alias":"aliases"}`;
    if(!rows.length){
      list.innerHTML=`<div class="empty">${this.thumbnail({},"tag-outline")}
        ${total?`<h2>No matching aliases</h2><p>Try another name or change the filters.</p>`:
        `<h2>No aliases yet</h2><p>Choose Add alias to give an existing item or location another name for voice searches.</p>`}</div>`;
      return;
    }
    const date=new Intl.DateTimeFormat(undefined,{day:"numeric",month:"short",year:"numeric"});
    list.innerHTML=`<div class="head alias-row"><span>Alias</span><span>Item or location</span><span>Source</span><span></span></div>`+
      rows.map(({kind,id,alias,info,title,path,record})=>{
        const item=kind==="items",type=item?"Item":"Location";
        const when=Date.parse(info?.at);
        const detail=Number.isFinite(when)?date.format(when):"";
        return `<div class="alias-row alias-entry" data-kind="${kind}" data-owner="${esc(id)}" data-alias="${esc(alias)}">
          <strong class="alias-name">${esc(alias)}${!item&&record.display_alias===alias?'<span class="sub alias-display">Display alias</span>':""}</strong>
          <div class="title">${this.thumbnail(record,item?"package-variant-closed":"archive-outline",item)}
            <span>${esc(title)}<span class="sub">${type}${path?" · "+esc(path):""}</span></span></div>
          <div class="alias-origin">${info?`<span class="learned">${glyph("microphone-outline")}Learned</span>
            <span class="sub">${info.from_history?"From history · ":""}${esc(detail)}</span>`:`<span class="muted">Other</span>`}</div>
          <div class="alias-actions">
            <button data-alias-action="edit" aria-label="Edit alias ${esc(alias)} for ${esc(title)}">${glyph("pencil-outline")}Edit</button>
            <button data-alias-action="remove" class="danger" aria-label="Remove alias ${esc(alias)} from ${esc(title)}">${glyph("trash-can-outline")}Remove</button>
          </div></div>`;
      }).join("");
  }

  aliasChoices(){
    const items=Object.entries(this.data.items).map(([id,item])=>({
      kind:"items",id,title:item.name,path:item.spots.map(s=>this.path(s.at)).join(" · ")
    })).sort((a,b)=>a.title.localeCompare(b.title,undefined,{numeric:true}));
    const places=this.paths.filter(([id])=>!this.data.places[id].catch_all)
      .map(([id,path])=>({kind:"places",id,title:path,path:""}));
    return [...items,...places];
  }

  pickAliasTarget(filter=this.aliasKind,query=""){
    const dialog=this.$("dialog"),form=this.$("#form"),choices=this.aliasChoices();
    form.innerHTML=`<div class="top"><h2>Add alias</h2>
      <button type="button" class="icon" id="close" title="Close">${glyph("close")}</button></div>
      <p>Choose an existing item or location.</p>
      <div class="alias-search">
        <input id="alias-search" type="search" class="field" placeholder="Search by name or room" aria-label="Find an item or location" autocomplete="off" autofocus>
        <select id="alias-filter" aria-label="Show items or locations">
          <option value="">All types</option><option value="items">Items</option><option value="places">Locations</option>
        </select>
      </div>
      <div id="alias-options"></div>
      <div class="row"><button type="button" id="cancel" class="push">Cancel</button></div>`;
    this.$("#close").onclick=this.$("#cancel").onclick=()=>dialog.close();
    const search=this.$("#alias-search"),type=this.$("#alias-filter"),list=this.$("#alias-options");
    search.value=query;type.value=filter||"";
    const render=()=>{
      const match=matchesLocation(search.value);
      const matches=choices.filter(({kind,id,title,path})=>(!type.value||type.value===kind)&&
        match(kind==="places"?this.locationText(id,title):title+" "+path));
      list.innerHTML=matches.map(({kind,id,title,path})=>{
        const item=kind==="items";
        return `<button type="button" data-kind="${kind}" data-owner="${esc(id)}">
          ${this.thumbnail({},item?"package-variant-closed":"archive-outline",item)}
          <span>${esc(title)}<span class="sub">${item?"Item":"Location"}${path?" · "+esc(path):""}</span></span>
          <span class="push">${glyph("chevron-right")}</span></button>`;
      }).join("")||`<p class="muted">${choices.length?"No matches. Try another name or type.":"Create an item or location first."}</p>`;
      list.scrollTop=0;
    };
    search.oninput=type.onchange=render;
    render();
    list.onclick=e=>{
      const button=e.target.closest("button");
      if(button)this.aliasEditor(button.dataset,false,()=>this.pickAliasTarget(type.value,search.value));
    };
    form.onsubmit=e=>{
      e.preventDefault();
      if(list.childElementCount===1)list.querySelector("button")?.click();
    };
    if(!dialog.open)dialog.showModal();
    search.focus();
  }

  aliasEditor({kind,owner,alias},remove,changeTarget){
    const dialog=this.$("dialog"),form=this.$("#form");
    const revision=this.data.revision;
    const item=kind==="items",record=this.data[kind][owner];
    if(!record)return this.pickAliasTarget();
    const target=item?record.name:this.path(owner);
    const adding=alias===undefined;
    const limit=16,available=Math.max(0,limit-record.aliases.length);
    const hint=available>1?`Separate names with commas. Enter up to ${available} at once.`:
      available?"You can add one more alias.":`All ${limit} aliases are in use. Remove one before adding another.`;
    form.innerHTML=`<div class="top"><h2>${adding?"Add aliases":remove?"Remove alias":"Edit alias"}</h2>
      <button type="button" class="icon" id="close" title="Close">${glyph("close")}</button></div>
      <div class="title alias-target">${this.thumbnail(record,item?"package-variant-closed":"archive-outline",item)}
        <span><span class="sub">${item?"Item":"Location"}</span>${esc(target)}</span>
        ${adding?`<button type="button" id="change-target" class="push">Change</button>`:""}</div>
      ${adding?`<label>Aliases<textarea name="alias" class="field" rows="2" required autocomplete="off" aria-describedby="alias-hint"
          placeholder="Another name, alternate spelling" ${available?"":"disabled"}></textarea></label>
          <p id="alias-hint" class="muted">${hint}</p>`:
        remove?`<p class="alias-confirm">Remove <strong>“${esc(alias)}”</strong> as an alias? The ${item?"item":"location"} and its other names will stay the same.</p>`:
        `<label>Alias<input name="alias" class="field" value="${esc(alias)}" autofocus required maxlength="120" autocomplete="off"></label>
          <p class="muted">The original ${item?"item":"location"} name stays the same.</p>`}
      ${!item&&!remove?aliasChoice:""}
      <div id="error" role="alert"></div><div class="row">
        <button type="button" id="cancel" class="push" ${remove?"autofocus":""}>Cancel</button>
        <button type="submit" class="${remove?"danger secondary":"primary"}">${remove?"Remove alias":"Save alias"}</button>
      </div>`;
    const close=()=>dialog.close();
    this.$("#close").onclick=this.$("#cancel").onclick=close;
    if(adding)this.$("#change-target").onclick=changeTarget;
    const submit=form.querySelector('[type="submit"]');
    const input=form.elements.namedItem("alias");
    if(input){
      const display=form.elements.display_alias;
      if(display){
        bindAliasChoice(form,input,record,alias);
        display.addEventListener("change",()=>input.oninput());
      }
      input.oninput=()=>{
        const error=this.$("#error");
        error.textContent="";
        if(!adding){
          const changed=display&&display.value!==(record.display_alias||"");
          submit.disabled=!input.value.trim()||(input.value.trim()===alias&&!changed);
          return;
        }
        const count=input.value.split(",").filter(s=>s.trim()).length;
        submit.textContent=count>1?`Save ${count} aliases`:"Save alias";
        submit.disabled=!count||count>available;
        if(count>available)error.textContent=`Remove ${count-available} from this list to stay within ${limit} aliases.`;
      };
      if(adding)input.onkeydown=e=>{
        if(e.key==="Enter"&&!e.shiftKey&&!e.isComposing){
          e.preventDefault();
          if(!submit.disabled)form.requestSubmit();
        }
      };
      input.oninput();
    }
    form.onsubmit=async event=>{
      event.preventDefault();
      if(submit.disabled)return;
      const fields={kind,identifier:owner,alias:adding?input.value.trim():alias};
      if(!remove&&!adding)fields.name=input.value.trim();
      if(form.elements.display_alias)fields.display_alias=form.elements.display_alias.value;
      submit.disabled=true;
      if(input)input.disabled=true;
      try{
        const result=await this.request(adding?"add_alias":remove?"remove_alias":"edit_alias",{fields,revision});
        if(form.contains(submit)){
          close();
          if(adding&&this.tab==="aliases"){
            if(this.aliasSource==="learned")this.aliasSource="";
            if(this.aliasKind&&this.aliasKind!==kind)this.aliasKind=kind;
            this.$("#q").value=this.query="";
            this.aliasFilters();
          }
        }
        this.notify(result.speech);
      }catch(e){
        if(form.contains(submit))this.$("#error").textContent=e.message||"Could not update the alias.";
      }finally{
        submit.disabled=false;
        if(input)input.disabled=false;
      }
    };
    if(!dialog.open)dialog.showModal();
    if(input){input.focus();input.select()}
  }

  batch(item,spot){
    const {at,home,qty}=spot,path=this.path(at);
    const step=use=>`<button class="stock-step" data-stock="${use?"use":"restock"}" data-location="${esc(at)}"
      aria-label="${use?"Use one":"Add one"} ${esc(item.name)} ${use?"from":"to"} ${esc(path)}"
      title="${use?"Use one":"Add one"}" ${qty==null||(use?qty<=0:qty>=999999999)?"disabled":""}>${use?"−":"+"}</button>`;
    const count=item.consumable?
      `<div class="stock-steps${qty>=10000?" wide":""}">${step(true)}<b>${esc(qty??"—")}${item.unit?`<small>${esc(item.unit)}</small>`:""}</b>${step(false)}</div>`:
      `<span class="count">${esc(quantity(item,spot))}</span>`;
    const usual=this.data.places[home].catch_all?`<span class="flag">Choose a home</span>`:
      at===home?`<small>At home</small>`:`<span class="flag">${esc(this.path(home))}</span>`;
    return `<div class="batch"><span>${esc(path)}</span>${count}<span class="usual">${usual}</span></div>`;
  }


  // Carry the last count forward, never extrapolate before tracking began.
  stockWindow(series,range,now=new Date()){
    const {from,to,error}=stockPeriod(range,now);
    if(error)return {error};
    const points=[];
    let used=0,restocked=0,adjusted=0,prior;
    for(const [at,qty,kind] of series){
      if(at>to)break;
      if(at<from){prior=qty;continue}
      if(!points.length&&prior!=null)points.push({at:from,qty:prior,kind:"carry"});
      const delta=qty-(prior??qty);
      if(kind==="use")used-=delta;
      if(kind==="restock")restocked+=delta;
      if(kind==="adjust")adjusted+=delta;
      points.push({at,qty,kind,delta});
      prior=qty;
    }
    if(prior==null)return {error:series.length?`No records for these dates. Tracking began ${stockTime(series[0][0])}.`:"No quantities recorded yet."};
    if(!points.length)points.push({at:from,qty:prior,kind:"carry"});
    const start=points[0].at;
    points.push({at:to,qty:prior,kind:"end"});
    return {points,from:start,to,partial:from>0&&start>from,used,restocked,adjusted};
  }

  drawStock(){
    const list=this.$("#list");
    const items=Object.entries(this.data.items).filter(([,item])=>item.consumable)
      .sort(([,a],[,b])=>a.name.localeCompare(b.name,undefined,{numeric:true}));
    this.$("#size").textContent=`${items.length} consumable${items.length===1?"":"s"}`;
    if(!items.length){
      list.innerHTML=`<div class="empty">${this.thumbnail({},"chart-line")}<h2>No consumables yet</h2>
        <p>Choose Consumable in the item editor and save a starting count to track stock.</p></div>`;
      return;
    }
    if(!this.data.items[this.stockId]?.consumable)this.stockId=items[0][0];
    const range=this.stockRange,today=localDay(new Date());
    const presets=[["7","Last 7 days"],["30","Last 30 days"],["90","Last 90 days"],["365","Last 365 days"],["all","All history"],["custom","Custom dates"]];
    list.innerHTML=`<div class="stock-view">
      <div class="stock-controls">
        <label>Consumable<select id="supply">${items.map(([id,i])=>`<option value="${esc(id)}">${esc(i.name)}</option>`).join("")}</select></label>
        <label>Timeframe<select id="period">${presets.map(([key,title])=>`<option value="${key}">${title}</option>`).join("")}</select></label>
        <label>From<input id="stock-from" class="field" type="date" max="${today}"></label>
        <label>To<input id="stock-to" class="field" type="date" max="${today}"></label>
      </div>
      <section id="stock-report" aria-live="polite">Loading stock history…</section></div>`;
    const supply=this.$("#supply"),period=this.$("#period"),from=this.$("#stock-from"),to=this.$("#stock-to");
    const report=this.$("#stock-report");
    supply.value=this.stockId;
    period.value=range.days;
    let series;
    const render=()=>{
      if(!series)return;
      this.renderStock(report,this.data.items[this.stockId],this.stockWindow(series,range));
    };
    const dates=()=>{
      if(range.days!=="custom"){
        const bounds=stockPeriod(range,new Date());
        range.from=bounds.from?localDay(new Date(bounds.from)):series?.length?localDay(new Date(series[0][0])):today;
        range.to=localDay(new Date(bounds.to));
      }
      from.value=range.from;to.value=range.to;
    };
    dates();
    period.onchange=()=>{range.days=period.value;dates();render()};
    from.onchange=to.onchange=()=>{
      range.days=period.value="custom";
      range.from=from.value;range.to=to.value;
      render();
    };
    const load=async()=>{
      const identifier=this.stockId;
      series=null;
      report.textContent="Loading stock history…";
      try{
        const res=await this.request("stock_history",{fields:{kind:"items",identifier}});
        if(identifier!==this.stockId||report!==this.$("#stock-report"))return;
        series=res.points;
        dates();render();
      }catch(e){
        if(identifier===this.stockId)report.textContent=e.message||"Could not load stock history. Try refreshing.";
      }
    };
    supply.onchange=()=>{this.stockId=supply.value;load()};
    load();
  }

  renderStock(report,item,range){
    const {points,used,restocked,adjusted,partial,from,to,error}=range;
    if(error){report.innerHTML=`<p class="empty">${esc(error)}</p>`;return}
    const changes=points.slice(1,-1);
    const metrics=[["Opening",points[0].qty],["Used",used],["Restocked",restocked],["Closing",points.at(-1).qty]];
    const delta=n=>(n>0?"+":"")+stockNumber(n);
    report.innerHTML=`<div class="stock-summary">${metrics.map(([label,n])=>`<div>${label}<strong>${stockNumber(n)}</strong></div>`).join("")}</div>
      <div class="stock-caption">${partial?"Tracking began ":""}${esc(stockTime(from))} – ${esc(stockTime(to))} · All locations${adjusted?` · Count edits ${delta(adjusted)}`:""}</div>
      <div class="stock-chart"></div>
      ${changes.length?`<details class="stock-log"><summary>${changes.length} stock change${changes.length===1?"":"s"}</summary>
        <p class="muted">Count edits affect the balance and are excluded from Used and Restocked.</p>
        <table><thead><tr><th>When</th><th>Change</th><th>Quantity</th></tr></thead><tbody></tbody></table>
        <button class="secondary" id="more-stock">Show more</button></details>`:
        `<p class="muted">${points[0].kind==="start"?"Opening count recorded. Use or restock this item to see the next change.":"No stock changes during these dates."}</p>`}`;
    stockPlot(report.querySelector(".stock-chart"),points,item.minimum||0,item.unit);
    if(!changes.length)return;
    const body=report.querySelector("tbody"),more=report.querySelector("#more-stock");
    const page=()=>{
      const entries=changes.splice(-100).reverse();
      body.insertAdjacentHTML("beforeend",entries.map(p=>`<tr><td>${esc(stockTime(p.at))}</td>
        <td>${stockReason[p.kind]} ${delta(p.delta)}</td><td>${stockNumber(p.qty)}</td></tr>`).join(""));
      if(!changes.length)more.remove();
    };
    more.onclick=page;page();
  }

  drawList(){
    if(!this.data)return;
    if(this.tab==="places")return this.drawPlaces();
    if(this.tab==="aliases")return this.drawAliases();
    const {items,history}=this.data;
    const search=matchesQuery(this.query);
    let rows=[],head="";
    if(this.tab==="items"){
      const locationSearch=matchesLocation(this.query);
      head=`<div class="head"><span>Item</span><span>Type</span>
        <div class="batch"><span>Current location</span><span class="count">Quantity</span><span>Usual home</span></div></div>`;
      const holding=this.data.places[this.scope]?.catch_all;
      for(const [id,i] of Object.entries(items).sort((a,b)=>a[1].name.localeCompare(b[1].name))){
        const type=i.consumable?"consumable":"reusable",tags=i.tags||[];
        if(this.itemTypeFilter&&this.itemTypeFilter!==type)continue;
        if(this.tagFilter&&!tags.some(tag=>tag.toLowerCase()===this.tagFilter))continue;
        const matches=i.spots.filter(s=>{
          if(!this.matchesSource(s.at))return false;
          if(this.scope==="low")return isLow(i);
          if(this.scope==="away")return s.qty!==0&&s.at!==s.home&&!this.data.places[s.home].catch_all;
          return !this.scope||this.contains(s.at,this.scope)||(holding&&this.contains(s.home,this.scope));
        });
        if(!matches.length)continue;
        const spots=this.source||holding?matches:i.spots;
        const away=spots.some(p=>p.qty!==0&&p.at!==p.home);
        const description=descriptionText(i);
        if(this.query&&!search([i.name,...i.aliases,...tags].join(" "))&&!description.toLowerCase().includes(this.query)&&
          !spots.some(p=>locationSearch(this.locationText(p.at))||locationSearch(this.locationText(p.home))))continue;
        rows.push(`<div class="record" data-id="${esc(id)}">
          <button class="title" data-item="${esc(id)}">${this.thumbnail(i,"package-variant-closed",away)}
          <span>${esc(i.name)}${isLow(i)?` <span class="stock-badge">${stockTotal(i)?"Low stock":"Out of stock"}</span>`:""}${spots.length>1?`<span class="sub">${spots.length} locations</span>`:""}
            ${descriptionPreview(description,this.query)}
            ${tags.length?`<span class="tags">${tags.map(tag=>`<span class="tag">${esc(tag)}</span>`).join("")}</span>`:""}</span></button>
          ${i.consumable?`<button data-stock-history="${esc(id)}" title="View stock history" aria-label="View stock history for ${esc(i.name)}" class="item-type consumable">Consumable${glyph("chart-line")}</button>`:
            '<span class="item-type reusable">Reusable</span>'}
          <div class="batches">${spots.map(p=>this.batch(i,p)).join("")}</div>
          ${glyph("chevron-right")}</div>`);
      }
    }else{
      rows=history.filter(e=>search(e.text)).map(e=>`<div class="event">${this.thumbnail({},"history")}
        <div>${esc(e.text)}<span class="sub">${esc(new Date(e.at).toLocaleString())}</span></div></div>`);
    }
    let empty=`<h2>No matches</h2><p>Try a different search or location.</p>`;
    if(this.tab==="items"&&(this.itemTypeFilter||this.tagFilter))empty=`<h2>No matching items</h2><p>Try All types, All tags or a different search.</p>`;
    else if(this.source&&!this.query)empty=`<h2>No items here</h2><p>Try a different location or source.</p>`;
    else if(!this.query&&this.scope==="low")empty=`<h2>No low stock</h2><p>Choose Consumable when editing an item to track its stock level.</p>`;
    else if(!this.query&&this.data.places[this.scope]?.catch_all)empty=`<h2>All caught up</h2><p>No items here need reassigning.</p>`;
    else if(!this.query && !this.scope){
      if(this.tab==="history")empty=`<h2>No changes yet</h2><p>Your most recent 200 changes will appear here.</p>`;
      else empty=`<h2>Remember your first item</h2>
        <p>Choose a room and set up a storage unit, then add items here or by voice.</p>
        <button class="secondary" data-create="unit">${glyph("view-grid-plus-outline")}Quick setup</button>`;
    }else if(this.scope==="away"&&!this.query)empty=`<h2>Everything is home</h2><p>No items need putting away.</p>`;
    this.$("#list").innerHTML=rows.length?head+rows.join(""):`<div class="empty">${this.thumbnail({},"archive-outline")}${empty}</div>`;
    this.$("#size").textContent=rows.length+" "+(rows.length===1?"entry":"entries");
  }

  setTarget(path){
    // HA's panel route is relative. A fresh browser load can precede the route property.
    const suffix=path.replace(/^\/storage-assistant(?=\/|$)/,"");
    const target=/^\/contents(?:\/|$)/.test(suffix)
      ? /^\/contents\/([0-9a-f]{32})\/?$/.exec(suffix)?.[1]||"missing" : "";
    if(target===(this.scanId||""))return;
    this.$(".location-picker")?.close();
    this.$("dialog")?.close();
    this.scanId=target;
    this.source=this.itemTypeFilter=this.tagFilter="";
    this.reading=null;
    if(!this.admin){
      this.scrollTop=0;
      if(this.ha&&this.isConnected){this.$("#list").replaceChildren();this.load()}
      return;
    }
    this.scope=target;
    this.tab="items";
    this.$("#q").value=this.query="";
    this.scrollTop=0;
    this.draw();
  }

  drawScan(){
    const {places,items}=this.data,here=this.scanId,place=places[here];
    if(!place){
      this.$("#list").innerHTML=`<div class="empty">${this.thumbnail({},"archive-outline")}<h2>Location unavailable</h2>
        <p>This label is invalid or the location has been removed.</p>
        <button class="secondary" data-open="">Browse locations</button></div>`;
      return;
    }
    const rows=[];
    for(const [id,item] of Object.entries(items).sort((a,b)=>a[1].name.localeCompare(b[1].name))){
      const spots=item.spots.filter(s=>s.qty!==0&&this.contains(s.at,here));
      if(!spots.length)continue;
      const detail=spots.map(s=>[s.at!==here?this.path(s.at):"",quantity(item,s)].filter(Boolean).join(" ")).join(" · ");
      rows.push(`<button class="record place" data-item="${esc(id)}">
        <span class="title">${this.thumbnail(item,"package-variant-closed")}${esc(item.name)}</span>
        <span class="detail">${esc(detail)}</span>${glyph("chevron-right")}</button>`);
    }
    this.$("#list").innerHTML=`<section class="scan-title">
      ${scanHeading(place,this.path(place.parent))}
      <div class="row"><button class="secondary" data-open="${esc(here)}">Open location</button>
      <button class="primary" data-create="items">${glyph("plus")}Add item</button></div></section>
      <div class="group">Contents · ${rows.length} item${rows.length===1?"":"s"}</div>
      ${rows.join("")||'<div class="empty">Nothing stored here yet.</div>'}`;
  }

  labelPlace(id){
    const place=this.data.places[id];
    return {id,title:place.name,type:place.compartment_label||"",display_alias:place.display_alias,
      parent:this.path(place.parent,false).replaceAll("  /  "," / ")};
  }

  async printLabels(){
    const here=this.scope,{places}=this.data;
    const ids=this.paths.map(([id])=>id).filter(id=>places[id].parent===here);
    const layout=gridLayout(places,here,ids);
    // Put the grid in physical row order, including when letters run downwards.
    const ordered=new Set();
    if(layout)for(let r=0;r<layout.rows;r++)for(let c=0;c<layout.columns;c++)
      ordered.add(layout.cells.get(address(r,c,layout.across)));
    for(const id of ids)ordered.add(id);
    try{
      const {showLabels}=await import("/storage_assistant_assets/labels.js");
      if(!this.isConnected||here!==this.scope||this.$("dialog").open)return;
      showLabels(this.$("dialog"),this.labelPlace(here),[...ordered].map(id=>this.labelPlace(id)),
        layout?.columns,esc,glyph,this.householdScans,this.ha.user.id);
    }catch(e){this.notify("Could not load label printing. Refresh the page and try again.")}
  }

  quickSetup(unit=""){
    const dialog=this.$("dialog"),form=this.$("#form");
    const {places,revision}=this.data;
    const rooms=this.paths.filter(([id])=>places[id].area_id);
    const current=rooms.find(([id])=>this.contains(this.scope,id))?.[0];
    const children=new Map(),templates=new Map();
    for(const [id] of this.paths){
      const parent=places[id].parent;
      if(!parent||places[parent].area_id)continue;
      if(!children.has(parent))children.set(parent,[]);
      children.get(parent).push(id);
    }
    for(const [id] of this.paths){
      if(!children.has(id))continue;
      const grid=gridLayout(places,id,children.get(id));
      if(grid)templates.set(id,grid);
    }
    const existing=templates.get(unit);
    if(unit&&!existing){this.notify("Open a complete grid to edit its types.");return}
    const dimension=(key,label)=>`<div><label for="dim-${key}">${label}</label>
      <div class="stepper">
        <button type="button" data-step="-1" aria-label="Decrease ${key}">${glyph("minus")}</button>
        <input id="dim-${key}" name="${key}" type="number" inputmode="numeric" required min="1" max="26" value="4">
        <button type="button" data-step="1" aria-label="Increase ${key}">${glyph("plus")}</button>
      </div></div>`;
    form.innerHTML=`<div class="top"><div class="title"><span class="thumb">${glyph("view-grid-plus-outline")}</span><h2>${existing?"Compartment types":"Quick setup"}</h2></div>
      <button type="button" class="icon" id="close" aria-label="Close">${glyph("close")}</button></div>
      <div class="setup ${existing?"type-edit":""}">
        ${existing?`<p class="muted">${esc(this.path(unit))}</p>`:""}
        <fieldset class="unit-fields" ${existing?"hidden disabled":""}>
          <label>Home Assistant room<select name="parent" ${rooms.length?"required":""}>
            ${rooms.length?`<option value="">Choose a room</option>`:`<option value="">Home</option>`}
            ${rooms.map(([id,path])=>`<option value="${esc(id)}" ${current===id?"selected":""}>${esc(path)}</option>`).join("")}
          </select></label>
          ${rooms.length?"":`<p class="muted">There are no Home Assistant areas yet. This unit will be saved under Home.</p>`}
          <label>Unit name<input name="title" class="field" maxlength="120" required placeholder="e.g. Parts rack" autocomplete="off"></label>
          <label>Voice aliases (optional)<input name="aliases" class="field" placeholder="Separate other names with commas" autocomplete="off"></label>
          <label>Layout<select name="layout">
            <option value="grid">Compartment grid</option>
            <option value="single">Single space</option>
            ${templates.size?`<optgroup label="Copy layout from">${[...templates].map(([id,g])=>
              `<option value="${esc(id)}">${esc(this.path(id))} · ${g.columns} × ${g.rows}</option>`).join("")}</optgroup>`:""}
          </select></label>
          <fieldset id="dimensions">
            <div class="unit-size">${dimension("columns","Columns (width)")}${dimension("rows","Rows (depth)")}</div>
            <label>Letters run<select name="axis"><option value="across">Across the columns</option><option value="down">Down the rows</option></select></label>
          </fieldset>
        </fieldset>
        <section id="unit-grid" class="unit-preview">
          <div id="grid-total" class="top" role="status"></div>
          <div id="cells" aria-label="Compartment preview" role="group"></div>
          <div class="top type-title">Compartment type<button type="button" data-brush="clear" aria-pressed="false">Clear</button></div>
          <div class="brushes" role="group" aria-label="Compartment type">
            ${["Drawer","Cupboard","Box","Basket","Custom"].map((name,i)=>`<button type="button" data-brush="${i}" aria-pressed="${!i}">${name}</button>`).join("")}
          </div>
          <input name="custom" class="field" aria-label="Custom compartment type" maxlength="60" placeholder="e.g. Pull-out bin" hidden>
          <p class="muted">Choose a type and tap compartments to apply it. Tap again to clear.</p>
        </section>
        <section id="unit-single" class="unit-preview" hidden>${art}<h2>Single space</h2><p class="muted">Store items directly in this unit. You can add compartments later.</p></section>
      </div>
      <div id="error" role="alert"></div>
      <div class="row"><button type="button" class="push" id="cancel">Cancel</button>
        <button type="submit" class="primary">${existing?"Save types":"Create unit"}</button></div>`;
    const {parent,title,aliases,layout,columns,rows,axis,custom}=form.elements;
    if(!existing&&rooms.length)this.searchableLocation(parent,"Home Assistant room");
    const cells=this.$("#cells"),total=this.$("#grid-total"),dims=this.$("#dimensions");
    const submit=form.querySelector('[type="submit"]'),error=this.$("#error");
    const brushes=[...form.querySelectorAll(".brushes button")];
    let brush=brushes[0];
    // Labels stay in their physical positions when the address direction changes.
    const labels=new Map();
    const paint=button=>{
      const label=labels.get(button.dataset.position)||"";
      const code=button.dataset.code;
      const kind=brushes.find(b=>b.textContent===label);
      button.dataset.kind=label?(kind?.dataset.brush||"4"):"";
      button.setAttribute("aria-label",button.title=label?code+" · "+label:code);
      button.innerHTML=`<strong>${code}</strong>${label?`<span>${esc(label)}</span>`:""}`;
    };
    const render=()=>{
      const single=layout.value==="single";
      dims.disabled=dims.hidden=this.$("#unit-grid").hidden=single;
      this.$("#unit-single").hidden=!single;
      if(single)return;
      const h=rows.valueAsNumber,w=columns.valueAsNumber,across=axis.value==="across";
      cells.replaceChildren();
      if(!rows.validity.valid||!columns.validity.valid){
        total.textContent="Enter 1 to 26 columns and rows.";
        return;
      }
      total.innerHTML=`<strong>${w*h} compartment${w*h===1?"":"s"}</strong><span>${w*h===1?"A1":"A1 – "+address(h-1,w-1,across)}</span>`;
      cells.style.setProperty("--columns",w);
      const fragment=document.createDocumentFragment();
      for(let r=0;r<h;r++)for(let c=0;c<w;c++){
        const cell=document.createElement("button");
        cell.type="button";
        cell.dataset.position=r+","+c;
        cell.dataset.code=address(r,c,across);
        paint(cell);
        fragment.append(cell);
      }
      cells.append(fragment);
    };
    layout.onchange=()=>{
      const grid=templates.get(layout.value);
      if(grid){
        columns.value=grid.columns;rows.value=grid.rows;
        axis.value=grid.across?"across":"down";
        labels.clear();
        for(let r=0;r<grid.rows;r++)for(let c=0;c<grid.columns;c++){
          const id=grid.cells.get(address(r,c,grid.across));
          const label=places[id].compartment_label;
          if(label)labels.set(r+","+c,label);
        }
        layout.value="grid";
      }
      render();
    };
    for(const el of [columns,rows,axis])el.oninput=render;
    for(const button of dims.querySelectorAll("[data-step]"))button.onclick=()=>{
      const input=button.parentNode.querySelector("input");
      if(button.dataset.step==="1")input.stepUp();else input.stepDown();
      render();
    };
    const tools=[...brushes,this.$('[data-brush="clear"]')];
    for(const opt of tools)opt.onclick=()=>{
      brush=opt;
      for(const b of tools)b.setAttribute("aria-pressed",b===brush);
      custom.hidden=brush.dataset.brush!=="4";
      if(!custom.hidden)custom.focus();
    };
    cells.onclick=e=>{
      const cell=e.target.closest("button");
      if(!cell)return;
      const label=custom.hidden?brush.textContent:custom.value.trim().replace(/\s+/g," ");
      if(!label){custom.focus();error.textContent="Enter a custom type before selecting a compartment.";return}
      error.textContent="";
      const pos=cell.dataset.position;
      if(brush.dataset.brush==="clear"||labels.get(pos)===label)labels.delete(pos);else labels.set(pos,label);
      paint(cell);
    };
    custom.onkeydown=e=>{if(e.key==="Enter")e.preventDefault()};
    this.$("#close").onclick=this.$("#cancel").onclick=()=>dialog.close();
    form.onsubmit=async e=>{
      e.preventDefault();
      if(submit.disabled)return;
      const fields={kind:"places"};
      if(existing){
        fields.identifier=unit;
      }else{
        fields.parent=parent.value;
        fields.name=title.value.trim();
        fields.aliases=splitNames(aliases.value);
        if(!fields.name){title.focus();error.textContent="Give this unit a name.";return}
        if(!dims.disabled){
          fields.columns=columns.valueAsNumber;
          fields.rows=rows.valueAsNumber;
          fields.letters_across=axis.value==="across";
        }
      }
      if(!dims.disabled){
        fields.compartment_labels={};
        for(const cell of cells.children){
          const code=cell.dataset.code,label=labels.get(cell.dataset.position)||"";
          const original=existing?places[existing.cells.get(code)].compartment_label||"":"";
          if(label!==original)fields.compartment_labels[code]=label;
        }
        if(existing&&!Object.keys(fields.compartment_labels).length){dialog.close();return}
      }
      submit.disabled=true;
      try{
        const result=await this.request(existing?"set_types":"save",{fields,revision});
        if(!form.contains(submit))return;
        dialog.close();
        if(!existing){
          const added=Object.keys(result.inventory.places).find(id=>!places[id] &&
            (result.inventory.places[id].parent||"")===fields.parent);
          this.changeTab("places",added||fields.parent);
        }
        this.notify(result.speech);
      }catch(err){error.textContent=err.message||"Could not save the unit."}
      finally{submit.disabled=false}
    };
    if(existing)layout.value=unit;
    layout.onchange();
    dialog.showModal();
    if(!existing)(current||!rooms.length?title:parent).focus();
  }

  async dashboardCard(){
    const dialog=this.$("dialog"),form=this.$("#form");
    let config;
    try{
      const response=await fetch("/storage_assistant_assets/consumables-card.yaml",{cache:"no-store"});
      if(!response.ok)throw Error();
      config=await response.text();
      if(!config.startsWith("type: custom:storage-assistant-consumables"))throw Error();
    }catch{
      this.notify("Could not load the dashboard card. Refresh Storage Assistant and try again.");
      return;
    }
    if(!this.isConnected||!this.admin||dialog.open||!this.exposeConsumables)return;
    form.innerHTML=`<div class="top"><h2>Consumables dashboard card</h2>
      <button type="button" class="icon" id="close" aria-label="Close">${glyph("close")}</button></div>
      <div id="card-help">Use − to check out one unit or + to restock one. Only administrators can change stock.
        <ol><li>Copy the card below.</li><li>Edit a Home Assistant dashboard and add a <strong>Manual</strong> card.</li><li>Paste the code and save. Replace the old Markdown card if you already have one.</li></ol>
      </div>
      <textarea readonly id="stock-card" aria-label="Dashboard card YAML" spellcheck="false"></textarea>
      <div class="row"><span id="card-feedback" role="status"></span>
      <button type="button" id="copy-card" class="primary push">${glyph("content-copy")}Copy card</button></div>`;
    const field=this.$("#stock-card"),feedback=this.$("#card-feedback");
    field.value=config;
    form.onsubmit=e=>e.preventDefault();
    this.$("#close").onclick=()=>dialog.close();
    this.$("#copy-card").onclick=async()=>{
      try{
        await navigator.clipboard.writeText(config);
        feedback.textContent="Copied";
      }catch{
        field.focus();
        field.select();
        feedback.textContent="Text selected. Choose Copy.";
      }
    };
    dialog.showModal();
  }

  guide(){
    const form=this.$("#form");
    const phrases=[
      ["Add an item","I’ll ask what to store and where it goes."],
      ["Create a grid called Parts Rack four wide and four deep","Create a shelving unit with 16 compartments, A1 to D4."],
      ["Store resistors in Parts Rack D1","Assist uses the speaker’s assigned room. Include the room when using this panel."],
      ["Store resistors in drawer D2","Say “move” to change the home or “add” to keep both."],
      ["Find resistors","Hear each current location and any different usual home."],
      ["Store the torch, tent pegs and camping stove in Parts Rack A1 and tag them all as camping","Stores three separate items together. Leave out the tag instruction to store without tags."],
      ["Store the torch in Parts Rack A1 and tag it as camping and prepping","Enable Change item tags. For ChatGPT, also enable Add items."],
      ["Tag the torch as camping and prepping","Add tags to a saved item with Change item tags enabled."],
      ["Remove the camping tag from the torch","Keep the torch and its other tags."],
      ["List items tagged camping","Find a group and its locations. For ChatGPT, enable Search inventory."],
      ["Take the multimeter to the office","Record a temporary location."],
      ["Put the multimeter back","Return it to its usual home."],
      ["I used two AA batteries","Set the item type to Consumable first. For ChatGPT, enable Change quantities."],
      ["I bought eight more AA batteries","Add to an existing count. Include the location if there are several."],
      ["What am I running low on?","Check totals across all locations."],
      ["What needs putting away?","List items away from home."],
      ["Start tidying in Parts Rack D1","List items, say “next drawer D2”, then “finished”."],
      ["Undo that","Reverse your most recent change within four minutes."]
    ];
    form.innerHTML=`<div class="top"><h2>Voice guide</h2><button type="button" class="icon" id="close" title="Close">${glyph("close")}</button></div>
    <p><strong>ChatGPT</strong> can stay your main assistant. In Settings → Voice assistants, open its agent settings and select AI tools → Device control. Under Settings → Devices &amp; services → Storage Assistant, select the same agent and enable Search inventory, Add items and any other permissions you want. Start a fresh conversation.<br><br><strong>Local commands</strong> work in the box below or with Storage Assistant as your speaker’s conversation agent. In that mode, say “Storage Assistant status” to check the room.</p>
    ${phrases.map(([text,hint])=>`<button type="button" class="record" style="grid-template-columns:1fr auto;padding:13px 0" data-phrase="${esc(text)}"><span><strong>${esc(text)}</strong><span class="sub">${esc(hint)}</span></span>${glyph("arrow-top-right")}</button>`).join("")}`;
    this.$("#close").onclick=()=>this.$("dialog").close();
    form.querySelectorAll("[data-phrase]").forEach(b=>b.onclick=()=>{
      this.$("dialog").close();
      const field=this.$("#speech input");
      field.value=b.dataset.phrase;
      field.focus();
    });
    this.$("dialog").showModal();
  }
  deletionReview(id){
    const {places,items}=this.data;
    const removed=new Set(Object.keys(places).filter(pid=>this.contains(pid,id)));
    const affected=Object.values(items).filter(item=>item.spots.some(
      s=>removed.has(s.at)||removed.has(s.home)));
    const count=affected.length, nested=removed.size-1;
    const destination=Object.values(places).find(p=>p.catch_all===1)?.name||"a new Catch-all";
    return `<div class="top"><h2>Delete ${esc(placeTitle(places[id]))}?</h2></div>
      <p>This removes <strong>${esc(this.path(id))}</strong>${nested?` and ${nested} nested location${nested===1?"":"s"}`:""}. Printed QR labels for ${nested?"these locations":"this location"} will stop working.</p>
      ${count?`<div class="rescue"><strong>${count} item${count===1?"":"s"} will be kept</strong>
        <p>${esc(affected.slice(0,5).map(i=>i.name).join(", "))}${count>5?` and ${count-5} more`:""}</p>
        <p>Deleted current locations and usual homes will change to <strong>${esc(destination)}</strong>. Other locations and quantities stay the same.</p></div>`:
        `<p>No items or usual homes are affected.</p>`}
      <p class="muted">Use Undo last edit within four minutes and before the next change.</p>
      <div class="row"><button type="button" id="back" class="secondary">Go back</button>
        <button type="button" id="confirm-delete" class="danger push">${count?"Delete and keep items":"Delete location"}</button></div>`;
  }
  editor(kind,id,parent=""){
    const dialog=this.$("dialog"),form=this.$("#form");
    const isItem=kind==="items",record=this.data[kind][id]||{};
    const revision=this.data.revision;
    const room=!!record.area_id;
    const label=isItem?"item":room?"room":"location";
    if(isItem&&!this.paths.length){
      this.notify("Add the first location, then add your item.");
      return this.editor("places");
    }
    const close=()=>dialog.close();
    form.innerHTML=`<div class="top"><h2>${id?"Edit":"Add"} ${label}</h2>
      <button type="button" class="icon" id="close" title="Close">${glyph("close")}</button></div>
      ${room?`<p class="muted">Room names are managed in Home Assistant under Areas.</p>`:""}
      <label>Name<input class="field" name="title" ${room?"readonly":"autofocus required maxlength=120"} placeholder="${isItem?"e.g. Spare keys":"e.g. Kitchen drawer"}" value="${esc(record.name)}"></label>
      ${isItem?`<label><span class="description-label">Description (optional)<small id="description-count" aria-hidden="true"></small></span>
        <textarea class="field" name="description" maxlength="1000" rows="2" placeholder="Model number, compatible devices or other notes">${esc(record.description)}</textarea></label>`:""}
      ${room&&record.area_aliases?.length?`<p class="muted">Also known as ${esc(record.area_aliases.join(", "))}</p>`:""}
      <label>Other names for voice searches<input class="field" name="aliases" placeholder="Separate with commas" value="${esc(record.aliases?.join(", "))}"></label>
      ${isItem?"":aliasChoice}
      ${isItem?`<label>Tags (optional)<input class="field" name="tags" placeholder="Camping, Prepping" autocomplete="off"
        aria-describedby="tag-hint" value="${esc(record.tags?.join(", "))}"></label>
      <small id="tag-hint">Separate tags with commas.</small>
      <div id="tag-choices"></div>
      <label>Item type<select name="itemType">
        <option value="reusable">Reusable</option><option value="consumable" ${record.consumable?"selected":""}>Consumable</option>
      </select></label>
      ${record.consumable?`<small id="stock-warning" hidden>Saving as Reusable clears this item’s stock history.</small>`:""}
      <div id="spots"></div><button type="button" id="another">${glyph("plus")}Another location</button>
      <fieldset id="stock-options" hidden>
        ${record.consumable?'<small>Edits here correct the count. Use the Items page − and + buttons to record usage and purchases.</small>':""}
        <div class="row grid"><label>Unit (optional)<input class="field" name="unit" maxlength="30" value="${esc(record.unit)}" placeholder="e.g. packs"></label>
        <label>Low stock at<input class="field" name="minimum" type="number" min="0" max="999999999" value="${record.minimum??0}" required></label></div>
        <small>Low stock starts when the total across all locations reaches this number or less. Zero keeps the item for next time.</small>
        <label class="opt"><input type="checkbox" name="notify" ${record.notify?"checked":""}>Show a Home Assistant notification</label>
        <label class="opt"><input type="checkbox" name="shopping" ${record.shopping?"checked":""} ${this.shoppingAvailable||record.shopping?"":"disabled"}>Add to Shopping List when low</label>
        <small>${this.shoppingAvailable?"Adds the item once. Tick it off yourself after shopping.":"Home Assistant’s Shopping List is unavailable. Stock tracking still works."}</small>
      </fieldset>`:
        `${room?"":`<label>Inside<select name="parent"><option value="">Home</option>${this.options(id?record.parent:parent,id,true)}</select></label>`}
        ${id?`<div class="row nested"><button type="button" id="child" class="secondary">${glyph("plus")}Add location here</button>
          <button type="button" id="contents">${glyph("magnify")}View contents</button></div>`:""}
        ${!room&&id&&(cellCode(record)||record.compartment_label)?`<label>Compartment type (optional)
          <input class="field" maxlength="60" name="compartment_label" value="${esc(record.compartment_label)}" placeholder="e.g. Drawer, basket or cable tray"></label>`:""}
        ${room?"":`<details><summary>${id?"Compartment layout":"Create labelled compartments"}</summary>
          <label>Letters run<select name="axis">
            <option value="down">Down the rows</option>
            <option value="across" ${record.letters_across?"selected":""}>Across the columns</option>
          </select></label>
          <div class="row grid">
          <label>Columns (width)<input class="field" name="columns" type="number" min="1" max="26" placeholder="4"></label>
          <label>Rows (depth)<input class="field" name="rows" type="number" min="1" max="26" placeholder="4"></label>
          </div><small id="grid-info" role="status"></small></details>`}`}
      <div class="photo"><span id="photo"></span><input id="upload" type="file" accept="image/*" hidden>
      <button type="button" class="secondary" id="choose">${glyph("camera-outline")}Photo</button>
      <button type="button" id="remove-photo">Remove photo</button></div>
      <div id="error" role="alert"></div><div class="row">
      ${id&&!room?`<button type="button" id="delete" class="danger">Delete</button>`:""}
      <button type="button" id="cancel" class="push">Cancel</button><button class="primary" type="submit">Save ${label}</button></div>`;
    this.$("#cancel").onclick=this.$("#close").onclick=close;
    if(!isItem){
      bindAliasChoice(form,form.elements.aliases,{display_alias:record.display_alias});
      if(!room)this.searchableLocation(form.elements.parent,"Inside");
    }
    if(this.$("#child"))this.$("#child").onclick=()=>{close();this.editor("places",null,id)};
    if(this.$("#contents"))this.$("#contents").onclick=()=>{close();this.changeTab("items",id)};
    if(form.elements.axis){
      const updatePreview=()=>{
        const {rows,columns,axis}=form.elements;
        const h=Number(rows.value),w=Number(columns.value),across=axis.value==="across";
        this.$("#grid-info").textContent=h&&w&&rows.validity.valid&&columns.validity.valid?
          "A1 to "+String.fromCharCode(64+(across?w:h))+(across?h:w)+" · "+(w*h)+" compartments. Existing contents are kept.":
          (id?"Enter dimensions to add missing compartments. Leave them blank to change direction only.":"Choose up to 26 columns and 26 rows.");
      };
      for(const input of form.querySelectorAll("details input,details select"))input.oninput=updatePreview;
      updatePreview();
    }
    const updateStock=()=>{
      const enabled=form.elements.itemType.value==="consumable";
      if(record.consumable)this.$("#stock-warning").hidden=enabled;
      const options=this.$("#stock-options");
      options.hidden=options.disabled=!enabled;
      for(const row of form.querySelectorAll(".spot")){
        const input=row.querySelector('[name="qty"]');
        row.classList.toggle("supply",enabled);
        input.min=enabled?"0":"1";
        input.required=enabled;
        for(const button of row.querySelectorAll(".step")){
          button.hidden=!enabled;
          button.disabled=button.classList.contains("less")?!(input.valueAsNumber>0):input.valueAsNumber>=999999999;
        }
      }
    };
    const addSpot=(spot={})=>{
      const div=document.createElement("div");
      div.className="spot";
      div.innerHTML=`<label>Usual home<select name="home">${this.options(spot.home||this.scope)}</select></label>
        <label>Current location<select name="at"><option value="">Same as home</option>${this.options(spot.at!==spot.home?spot.at:null)}</select></label>
        <label>Count<input name="qty" class="field" type="number" min="1" max="999999999" placeholder="—" value="${esc(spot.qty)}"></label>
        <button type="button" class="step less secondary" aria-label="Decrease count" hidden>−</button>
        <button type="button" class="step more secondary" aria-label="Increase count" hidden>+</button>
        <button type="button" class="icon" title="Remove location">${glyph("minus-circle-outline")}</button>`;
      this.$("#spots").append(div);
      this.searchableLocation(div.querySelector('[name="home"]'),"Usual home");
      this.searchableLocation(div.querySelector('[name="at"]'),"Current location");
      const input=div.querySelector('[name="qty"]');
      input.oninput=updateStock;
      div.querySelector(".less").onclick=()=>{input.stepDown();updateStock()};
      div.querySelector(".more").onclick=()=>{input.stepUp();updateStock()};
      div.querySelector(".icon").onclick=()=>{
        if(this.$("#spots").children.length>1)div.remove();
        else this.$("#error").textContent="An item needs at least one location.";
      };
    };
    if(isItem){
      const description=form.elements.description;
      const updateCount=()=>{this.$("#description-count").textContent=`${description.textLength} / ${description.maxLength}`};
      description.oninput=updateCount;
      updateCount();
      const input=form.elements.tags,choices=this.$("#tag-choices");
      const tags=tagChoices(this.data.items);
      if(tags.length){
        choices.innerHTML=tags.map(tag=>`<button type="button" class="tag" data-tag="${esc(tag)}">${esc(tag)}</button>`).join("");
        const update=()=>{
          const selected=new Set(splitNames(input.value).map(t=>t.toLowerCase()));
          for(const button of choices.children)button.setAttribute("aria-pressed",selected.has(button.dataset.tag.toLowerCase()));
        };
        input.oninput=update;
        choices.onclick=e=>{
          const button=e.target.closest("button");
          if(!button)return;
          const tag=button.dataset.tag,values=splitNames(input.value);
          input.value=(button.getAttribute("aria-pressed")==="true"?
            values.filter(t=>t.toLowerCase()!==tag.toLowerCase()):[...values,tag]).join(", ");
          update();
        };
        update();
      }
      (record.spots||[{}]).forEach(addSpot);
      form.elements.itemType.onchange=updateStock;
      this.$("#another").onclick=()=>{addSpot();updateStock()};
      updateStock();
    }
    let photo=record.photo;
    const showPhoto=()=>{
      this.$("#photo").innerHTML=this.thumbnail({photo},isItem?"package-variant-closed":"archive-outline");
      this.$("#remove-photo").hidden=!photo;
      this.$("#remove-photo").style.display=photo?"":"none";
    };
    showPhoto();
    this.$("#choose").onclick=()=>this.$("#upload").click();
    this.$("#remove-photo").onclick=()=>{photo="";showPhoto()};
    const submit=form.querySelector('[type="submit"]');
    const error=this.$("#error");
    this.$("#upload").onchange=async e=>{
      const file=e.target.files[0];
      if(!file)return;
      submit.disabled=true;
      try{
        const img=await createImageBitmap(file);
        const scale=Math.min(1,460/Math.max(img.width,img.height));
        const canvas=document.createElement("canvas");
        canvas.width=Math.max(1,Math.round(img.width*scale));
        canvas.height=Math.max(1,Math.round(img.height*scale));
        canvas.getContext("2d").drawImage(img,0,0,canvas.width,canvas.height);
        img.close();
        const jpeg=canvas.toDataURL("image/jpeg",.74);
        if(jpeg.length>160000)throw Error();
        if(form.contains(submit)){photo=jpeg;showPhoto();error.textContent=""}
      }catch{error.textContent="Could not prepare this photo. Try a smaller image."}
      finally{submit.disabled=false}
    };
    const apply=async(action,fields)=>{
      submit.disabled=true;
      try{
        const previous=this.data.places;
        const res=await this.request(action,{fields,revision});
        close();
        if(!isItem && this.tab==="places"){
          if(action==="delete")this.changeTab("places",record.parent||"");
          else if(!id){
            const added=Object.keys(this.data.places).find(k=>!previous[k] && (this.data.places[k].parent||"")===(fields.parent||""));
            if(added)this.changeTab("places",added);
          }else if(fields.rows)this.changeTab("places",id);
        }
        this.notify(res.speech);
      }catch(e){error.textContent=e.message||"Could not save changes"}
      finally{submit.disabled=false}
    };
    if(id&&!room)this.$("#delete").onclick=()=>{
      if(isItem){
        if(confirm("Delete "+record.name+" from Storage Assistant?"))apply("delete",{kind,identifier:id});
        return;
      }
      const review=document.createElement("section");
      review.id="delete-review";
      review.innerHTML=this.deletionReview(id);
      form.prepend(review);
      error.textContent="";
      const back=this.$("#back"),confirmDelete=this.$("#confirm-delete");
      back.onclick=()=>{review.remove();this.$("#delete").focus()};
      confirmDelete.onclick=async()=>{
        back.disabled=confirmDelete.disabled=true;
        await apply("delete",{kind,identifier:id,confirm_contents:true});
        back.disabled=confirmDelete.disabled=false;
      };
      back.focus();
      dialog.scrollTop=0;
    };
    form.onsubmit=e=>{
      e.preventDefault();
      if(this.$("#delete-review"))return;
      const data=new FormData(form);
      const fields={kind,name:data.get("title"),aliases:splitNames(data.get("aliases"))};
      if(id)fields.identifier=id;
      if(photo!==record.photo)fields.photo=photo;
      if(isItem){
        fields.description=data.get("description").trim();
        fields.tags=splitNames(data.get("tags"));
        fields.consumable=data.get("itemType")==="consumable";
        if(fields.consumable)Object.assign(fields,{
          unit:data.get("unit").trim(),minimum:Number(data.get("minimum")),
          shopping:data.has("shopping"),notify:data.has("notify")
        });
        const counts=data.getAll("qty"),current=data.getAll("at");
        fields.spots=data.getAll("home").map((home,i)=>({
          home,at:current[i]||home,qty:counts[i]===""?null:Number(counts[i])
        }));
      }else{
        fields.display_alias=data.get("display_alias");
        if(!room)fields.parent=data.get("parent");
        if(data.has("compartment_label"))fields.compartment_label=data.get("compartment_label");
        if(data.has("axis") && (record.letters_across||data.get("axis")==="across"))fields.letters_across=data.get("axis")==="across";
        if(data.get("rows")||data.get("columns")){
          fields.rows=Number(data.get("rows"));fields.columns=Number(data.get("columns"));
          if(!fields.rows||!fields.columns){error.textContent="Enter both rows and columns.";return}
        }
      }
      apply("save",fields);
    };
    dialog.showModal();
    dialog.scrollTop=0;
  }
}
if(!customElements.get("storage-assistant-panel"))customElements.define("storage-assistant-panel",StoragePanel);
