// SPDX-License-Identifier: Apache-2.0
// Label preview, printing and QR generation stay in this browser.
import {renderSVG} from "./uqr.js";

const dialogCSS=`
dialog:has(.label-form){width:min(840px,96vw);padding:0}
.label-form{--pad:20px}
.label-form [hidden]{display:none}
.label-form .top{padding:13px var(--pad);border-bottom:1px solid var(--line)}
.label-form .top strong{display:block;font-size:21px}
.label-form .top small{display:block;overflow-wrap:anywhere}
.label-body{padding:var(--pad);display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.15fr);gap:24px}
.label-options label:first-child{margin-top:0}
.label-form h3{font-size:15px;margin:0}
.label-form .check{flex-direction:row;align-items:center;gap:9px;cursor:pointer;margin:13px 0}
.label-form input[type=checkbox]{width:19px;height:19px;flex:none;accent-color:var(--accent);margin:0}
.label-options select,.label-options input.field{width:100%}
.label-form .settings{border-top:1px solid var(--line);padding-top:2px;margin-top:14px}
.label-form .qr-settings{border-left:3px solid var(--accent);padding-left:13px}
.label-form #label-error{color:color-mix(in srgb,var(--error-color,#cd2819) 64%,var(--ink));font-weight:550;font-size:14px}
.label-preview{border-radius:15px;background:var(--subtle);padding:16px;border:1px solid var(--line);margin-bottom:15px}
.label-preview .row{justify-content:space-between;font-size:13px;color:var(--muted)}
.label-preview .row button{padding:5px;color:var(--ink)}
.label-preview .row div{display:flex;align-items:center;gap:6px}
#sample{max-width:336px;margin:12px auto 3px;background:white;border-radius:2px;box-shadow:0 2px 7px rgb(0 0 0 / .15)}
.label-select .row{justify-content:space-between;font-size:13px}
.label-select .row button{color:var(--accent-ink);padding:7px 9px}
.label-picks{display:grid;gap:4px;max-height:270px;margin:4px -3px;padding:3px;overflow:auto;grid-template-columns:repeat(var(--cols),minmax(46px,1fr))}
.label-picks.list{grid-template-columns:repeat(auto-fit,minmax(108px,1fr))}
.label-picks button{align-self:stretch;min-height:34px;line-height:1.15;overflow-wrap:anywhere;padding:6px 4px;border:1px solid var(--line);border-radius:8px;font-size:14px}
.label-picks [aria-pressed=true]{background:var(--tint);color:var(--accent-ink);border-color:var(--accent)}
.label-form .label-footer{background:var(--surface);border-top:1px solid var(--line);position:sticky;bottom:0;display:flex;align-items:center;justify-content:flex-end;gap:8px;padding:12px var(--pad);z-index:2}
.label-footer #page-count{margin-right:auto;font-weight:600;font-size:14px}
.label-frame{position:fixed;width:1px;height:1px;opacity:0;pointer-events:none;border:0}
@media(max-width:720px){
dialog:has(.label-form){width:min(440px,96vw);max-height:96dvh}
.label-form{--pad:15px}
.label-body{grid-template-columns:minmax(0,1fr);gap:15px}
.label-footer{flex-wrap:wrap}
.label-footer #page-count{flex-basis:100%;text-align:center}
.label-footer button{font-size:14px;padding:9px 12px}
.label-footer .primary{flex:1}
.label-preview{padding:11px}
.label-form select,.label-form input{font-size:16px}
}
`;
const cardCSS=`
.print-label{container-type:inline-size;display:block;box-sizing:border-box;overflow:hidden;background:white;color:black;color-scheme:light;font-family:Arial,Helvetica,sans-serif}
.print-label .sticker{display:flex;align-items:center;justify-content:center;height:100%;box-sizing:border-box;padding:2cqw;overflow:hidden}
.sticker .words{padding:0 2cqw;flex:1;min-width:0;line-height:1.08;text-align:center;overflow-wrap:anywhere}
.sticker.has-qr .words{text-align:left}
.sticker .words>*{display:-webkit-box;-webkit-box-orient:vertical;overflow:hidden;-webkit-line-clamp:2}
.sticker .name{font-weight:750;letter-spacing:-.025em}
.sticker .kind{font-weight:600;font-size:5.6cqw;margin-top:1.2cqw}
.sticker .where{font-size:4.3cqw;margin-top:2.5cqw;color:#303030}
.sticker svg{display:block;flex:none;height:auto;shape-rendering:crispEdges}
`;

export function sheetLayout(paper,size){
  const [w,h]=paper==="letter"?[215.9,279.4]:[210,297];
  const [width,height]=({small:[45,25],standard:[60,30],large:[90,40]})[size];
  const gap=2,margin=10;
  const count=(page,side)=>Math.floor((page-2*margin+gap)/(side+gap));
  const columns=count(w,width),rows=count(h,height);
  return {w,h,width,height,margin,gap,columns,perPage:columns*rows};
}

export function linkBase(mode,base){
  if(mode==="app")return "homeassistant://navigate";
  let url;
  try{url=new URL(base)}catch{}
  if(!url||!["https:","http:"].includes(url.protocol)||url.username||url.password||
      url.pathname!=="/"||url.search||url.hash||url.origin.length>200){
    throw Error("Use only the Home Assistant address, such as https://ha.example.org or http://homeassistant.local:8123.");
  }
  if(/^(localhost|127\..*|0\.0\.0\.0|\[::1\])$/i.test(url.hostname))
    throw Error("Use the network address your phone uses to reach Home Assistant.");
  return url.origin;
}

export function labelHTML(place,options,esc){
  const {width,height,base,showParent}=options;
  const {title,type,parent,id,display_alias:alias}=place;
  const heading=alias||title;
  const detail=alias?[title,type].filter(Boolean).join(" · "):type;
  const url=base?base+"/storage-assistant/contents/"+id:"";
  const qr=url?renderSVG(url,{ecc:"M",border:4,pixelSize:1}):"";
  const qrWidth=100*(height-3)/width;
  const textWidth=100-(qr?qrWidth:0)-8;
  // Clamp longer names to two lines. Reserve space for the address on every size.
  const fit=(text,max)=>Math.max(4,Math.min(max,textWidth*2.6/Math.max(1,text.length)));
  const font=alias?fit(heading,8):title.length<=4?17:fit(title,9);
  const kind=detail?`<span class="kind" style="font-size:${fit(detail,alias?5.5:6)}cqw">${esc(detail)}</span>`:"";
  const path=showParent&&parent?`<span class="where">${esc(parent)}</span>`:"";
  return `<article class="print-label" style="aspect-ratio:${width}/${height}">
    <div class="sticker${qr?" has-qr":""}"><div class="words">
    <span class="name" style="font-size:${font}cqw">${esc(heading)}</span>${kind}${path}</div>
    ${qr?`<div style="flex:none;width:${qrWidth}%">${qr}</div>`:""}</div></article>`;
}

export function sheetDocument(pages,options){
  const {w,h,width,height,columns,gap,margin}=options;
  return `<!doctype html><html><head><meta charset="utf-8"><title>Storage labels</title>
    <style>${cardCSS}
      @page{size:${w}mm ${h}mm;margin:${margin}mm}
      body{margin:0;background:white}
      section{display:grid;grid-template-columns:repeat(${columns},${width}mm);gap:${gap}mm;justify-content:center}
      section+section{break-before:page}
      .print-label{width:${width}mm;height:${height}mm;border:.2mm dashed #999;break-inside:avoid}
      @media screen{section{margin:10mm auto}}
    </style></head><body>${pages.map(page=>`<section>${page}</section>`).join("")}</body></html>`;
}

// Only remember these two choices. Server addresses and label selections belong to this batch.
export function bindQRPreferences(userId,qr,target){
  if(!userId)return;
  const key="storage_assistant.label_qr."+userId;
  try{
    const saved=JSON.parse(localStorage.getItem(key));
    if(typeof saved?.qr==="boolean"&&["web","app"].includes(saved.target)){
      qr.checked=saved.qr;
      target.value=saved.target;
    }
  }catch{
    // Keep the form defaults if storage is unavailable or the entry is invalid.
  }
  qr.onchange=target.onchange=()=>{
    try{
      localStorage.setItem(key,JSON.stringify({qr:qr.checked,target:target.value}));
    }catch{
      // A blocked or full store must not prevent printing.
    }
  };
}

export function showLabels(dialog,unit,children,columns,esc,glyph,shared,userId){
  const form=dialog.querySelector("form");
  const choices=[unit,...children];
  const selected=new Set(children.length?children:[unit]);
  const $=s=>form.querySelector(s);
  let preview=0;
  const selection=children.length?`<section class="label-select">
    <div class="row"><h3>${columns?"Compartments":"Sublocations"}</h3>
      <div><button type="button" id="all">Select all</button><button type="button" id="none">Clear</button></div></div>
    <div class="label-picks ${columns?"":"list"}" style="--cols:${columns||1}">
      ${children.map(({title,type,display_alias},i)=>`<button type="button" data-choice="${i}" aria-pressed="true"
        title="${esc([title,type,display_alias].filter(Boolean).join(" · "))}">${esc(title)}</button>`).join("")}
    </div>
    <label class="check"><input type="checkbox" name="unit">Include a label for ${esc(unit.title)}</label>
  </section>`:"";
  form.innerHTML=`<style>${dialogCSS}\n${cardCSS}</style>
    <div class="label-form">
      <div class="top"><div class="title"><span class="thumb">${glyph("printer-outline")}</span>
        <div><strong>Print labels</strong><small>${esc([unit.parent,unit.title].filter(Boolean).join(" / "))}</small></div>
        </div><button type="button" id="close" class="icon" aria-label="Close">${glyph("close")}</button></div>
      <div class="label-body">
        <div class="label-options">
          <label>Paper<select name="paper"><option value="a4">A4</option><option value="letter">US Letter</option></select></label>
          <label>Label size<select name="size">
            <option value="small">Compact · 45 × 25 mm</option>
            <option value="standard" selected>Standard · 60 × 30 mm</option>
            <option value="large">Large · 90 × 40 mm</option>
          </select></label>
          <label class="check"><input type="checkbox" name="path" checked>Show location path</label>
          <div class="settings">
            <label class="check"><input type="checkbox" name="qr">Include QR codes</label>
            <div class="qr-settings" hidden>
              <label>Open with<select name="target">
                <option value="web">Phone browser</option><option value="app">Home Assistant app</option>
              </select></label>
              <label id="base-field">Home Assistant address<input name="base" class="field" value="${esc(location.origin)}" inputmode="url" autocomplete="off" spellcheck="false"></label>
              <p class="muted" id="qr-help"></p>
            </div>
          </div>
          <p id="label-error" role="alert"></p>
          <div class="settings"><p class="muted" style="margin-top:12px">Print at 100% scale with headers and footers off. Cut along the dashed lines.</p></div>
        </div>
        <div>
          <div class="label-preview">
            <div class="row"><h3>Label preview</h3><div>
              <button type="button" id="prev" aria-label="Previous label">${glyph("chevron-left")}</button>
              <span id="position"></span><button type="button" id="next" aria-label="Next label">${glyph("chevron-right")}</button>
            </div></div>
            <div id="sample"></div>
          </div>
          ${selection}
        </div>
      </div>
      <div class="label-footer">
        <span id="page-count" role="status"></span><button type="button" id="cancel">Cancel</button>
        <button type="submit" class="primary">${glyph("printer-outline")}Print / Save PDF</button>
      </div>
    </div>`;
  const {paper,size,path,qr,target,base}=form.elements;
  bindQRPreferences(userId,qr,target);
  const submit=$('[type="submit"]'),error=$("#label-error"),count=$("#page-count");
  const picks=[...form.querySelectorAll("[data-choice]")];
  const labels=()=>choices.filter(p=>selected.has(p));
  const options=()=>({...sheetLayout(paper.value,size.value),showParent:path.checked,
    base:qr.checked?linkBase(target.value,base.value):""});
  let busy=false;
  const refresh=()=>{
    const app=target.value==="app",batch=labels(),n=batch.length;
    $(".qr-settings").hidden=!qr.checked;
    $("#base-field").hidden=app;
    $("#qr-help").textContent=(app?"Some cameras only accept web links.":"Use an address your phone can reach.")+
      " Scan the preview first. "+(shared?"Signed-in household members can view contents with this link.":"Admin access only. Turn on Allow household label scans in Storage Assistant settings to share.");
    const pages=Math.ceil(n/sheetLayout(paper.value,size.value).perPage);
    count.textContent=n?`${n} label${n===1?"":"s"} · ${pages} page${pages===1?"":"s"}`:"Select at least one label";
    preview=n?Math.min(preview,n-1):0;
    $("#position").textContent=n?`${preview+1} / ${n}`:"";
    $("#prev").disabled=preview<=0;
    $("#next").disabled=preview>=n-1;
    error.textContent="";
    submit.disabled=busy||!n;
    try{
      $("#sample").innerHTML=n?labelHTML(batch[preview],options(),esc):"";
    }catch(e){
      $("#sample").replaceChildren();
      error.textContent=e.message;
      submit.disabled=true;
    }
  };
  const toggle=(button,place,on)=>{
    if(on)selected.add(place);else selected.delete(place);
    button.setAttribute("aria-pressed",String(on));
  };
  if(children.length){
    picks.forEach((button,i)=>button.onclick=()=>{
      const place=children[i];
      toggle(button,place,!selected.has(place));
      if(selected.has(place))preview=labels().indexOf(place);
      refresh();
    });
    for(const id of ["all","none"])$("#"+id).onclick=()=>{
      picks.forEach((button,i)=>toggle(button,children[i],id==="all"));
      preview=0;
      refresh();
    };
    form.elements.unit.onchange=e=>{
      if(e.target.checked)selected.add(unit);else selected.delete(unit);
      preview=0;
      refresh();
    };
  }
  $("#prev").onclick=()=>{preview--;refresh()};
  $("#next").onclick=()=>{preview++;refresh()};
  for(const input of [paper,size,path,qr,target,base])input.oninput=refresh;
  const current=()=>dialog.open&&form.contains(submit);
  $("#close").onclick=$("#cancel").onclick=()=>dialog.close();
  dialog.addEventListener("close",()=>{
    if(!form.contains(submit))return;
    form.onsubmit=null;
    form.replaceChildren();
  },{once:true});
  form.onsubmit=async event=>{
    event.preventDefault();
    if(busy||submit.disabled)return;
    const batch=labels(),settings=options(),pages=[];
    busy=submit.disabled=true;
    try{
      // Keep the panel responsive for large grids. The sheet itself contains no scripts.
      for(let start=0;start<batch.length;start+=settings.perPage){
        if(!current())return;
        count.textContent=`Preparing page ${pages.length+1}…`;
        await new Promise(resolve=>requestAnimationFrame(resolve));
        pages.push(batch.slice(start,start+settings.perPage).map(place=>labelHTML(place,settings,esc)).join(""));
      }
      if(!current())return;
      $(".label-frame")?.remove();
      const frame=document.createElement("iframe");
      frame.className="label-frame";
      frame.title="Printable labels";
      frame.tabIndex=-1;
      frame.srcdoc=sheetDocument(pages,settings);
      await new Promise(resolve=>{frame.onload=resolve;form.append(frame)});
      if(!current())return;
      frame.contentWindow.focus();
      frame.contentWindow.print();
    }catch{
      if(current())error.textContent="Could not print. Open Home Assistant in a desktop browser and try again.";
    }finally{
      busy=false;
      if(current()){
        const message=error.textContent;
        refresh();
        if(message)error.textContent=message;
      }
    }
  };
  refresh();
  dialog.showModal();
}
