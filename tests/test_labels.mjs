import assert from "node:assert/strict";
import test from "node:test";
import {bindQRPreferences, labelHTML, linkBase, sheetDocument, sheetLayout} from "../custom_components/storage_assistant/labels.js";
import {renderSVG} from "../custom_components/storage_assistant/uqr.js";

const id="bca10ad2345346fdb707ea15e4cfb955";
const place={id,title:"D2",type:"Drawer",parent:"Office / Workshop rack"};
const options={...sheetLayout("a4","standard"),showParent:true};

function qrControls(userId){
  const qr={checked:false},target={value:"web"};
  bindQRPreferences(userId,qr,target);
  return {qr,target,values:()=>[qr.checked,target.value]};
}

function mockStorage(t,storage){
  const original=Object.getOwnPropertyDescriptor(globalThis,"localStorage");
  Object.defineProperty(globalThis,"localStorage",{value:storage,configurable:true});
  t.after(()=>{
    if(original)Object.defineProperty(globalThis,"localStorage",original);
    else delete globalThis.localStorage;
  });
}

test("QR choices persist per user and switching QR off preserves the preferred destination",t=>{
  const saved=new Map();
  mockStorage(t,{getItem:key=>saved.get(key)??null,setItem:(key,value)=>saved.set(key,value)});
  const first=qrControls("one");
  assert.deepEqual(first.values(),[false,"web"]);
  first.qr.checked=true;
  first.qr.onchange();
  assert.deepEqual(qrControls("one").values(),[true,"web"]);
  first.target.value="app";
  first.target.onchange();
  assert.deepEqual(JSON.parse([...saved.values()][0]),{qr:true,target:"app"});
  assert.deepEqual(qrControls("two").values(),[false,"web"]);
  const next=qrControls("one");
  assert.deepEqual(next.values(),[true,"app"]);
  next.qr.checked=false;
  next.qr.onchange();
  assert.deepEqual(qrControls("one").values(),[false,"app"]);
  next.qr.checked=true;
  next.qr.onchange();
  next.target.value="web";
  next.target.onchange();
  assert.deepEqual(qrControls("one").values(),[true,"web"]);
  assert.equal(saved.size,1);
});

test("invalid or blocked QR preferences leave safe defaults and working controls",t=>{
  let raw;
  const blocked=()=>{throw Error("Storage unavailable")};
  const storage={getItem:()=>raw,setItem:blocked};
  mockStorage(t,storage);
  for(raw of ["{","null",'{"qr":"false","target":"app"}','{"qr":true,"target":"other"}']){
    assert.deepEqual(qrControls("one").values(),[false,"web"]);
  }
  storage.getItem=blocked;
  const controls=qrControls("one");
  assert.deepEqual(controls.values(),[false,"web"]);
  controls.qr.checked=true;
  controls.qr.onchange();
  controls.target.value="app";
  controls.target.onchange();
  assert.deepEqual(controls.values(),[true,"app"]);
});

test("paper layouts respect cutting gaps and margins",()=>{
  for(const [paper,size,pages] of [
    ["a4","small",40],["a4","standard",24],["a4","large",12],
    ["letter","small",36],["letter","standard",24],["letter","large",12]
  ]){
    const {width,height,w,h,columns,perPage,gap,margin}=sheetLayout(paper,size);
    const rows=perPage/columns;
    assert.equal(perPage,pages);
    assert.ok(width*columns+gap*(columns-1)+2*margin<=w);
    assert.ok(height*rows+gap*(rows-1)+2*margin<=h);
  }
});

test("exclude credentials, query strings and unusable addresses from printed codes",()=>{
  for(const input of [
    "","ftp://example.org","javascript:alert(0)","http://localhost:8123",
    "http://127.0.0.1:8123","https://user:secret@example.org",
    "https://example.org/auth","https://example.org/?token=secret","https://example.org/#secret"
  ])assert.throws(()=>linkBase("web",input));
});

test("plain labels omit QR and optionally hide the location path",()=>{
  const plain=labelHTML(place,options,String);
  assert.match(plain,/D2/);
  assert.match(plain,/Drawer/);
  assert.match(plain,/Workshop rack/);
  assert.doesNotMatch(plain,/<svg|contents\/|https?:\/\//);
  const hidden=labelHTML(place,{...options,showParent:false},String);
  assert.doesNotMatch(hidden,/Office/);
  const sheet=sheetDocument([plain,hidden],options);
  assert.equal(sheet.match(/<section>/g).length,2);
  assert.match(sheet,/size:210mm 297mm/);
  assert.doesNotMatch(sheet,/<script|<iframe/);
});

test("display aliases lead the preview and printout without replacing the address or QR",()=>{
  const esc=value=>value.replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;");
  const location={...place,display_alias:"Medical <Cupboard> & supplies",aliases:["Misheard name"]};
  for(const size of ["small","standard","large"]){
    for(const base of ["","homeassistant://navigate","https://ha.example.org"]){
      const settings={...sheetLayout("a4",size),base,showParent:true};
      const sample=labelHTML(location,settings,esc);
      assert.match(sample,/class="name"[^>]*>Medical &lt;Cupboard&gt; &amp; supplies<\/span>/);
      assert.match(sample,/class="kind"[^>]*>D2 · Drawer<\/span>/);
      assert.match(sample,/Office \/ Workshop rack/);
      assert.doesNotMatch(sample,/Misheard|<Cupboard>/);
      assert.ok(sheetDocument([sample],settings).includes(sample));
      if(base)assert.ok(sample.includes(renderSVG(base+"/storage-assistant/contents/"+id,{ecc:"M",border:4,pixelSize:1})));
      const bare=labelHTML({...place,type:"",display_alias:"Battery Drawer"},{...settings,showParent:false},esc);
      assert.match(bare,/Battery Drawer.*>D2<\/span>/);
      assert.doesNotMatch(bare,/Office|D2 ·/);
    }
  }
});

test("codes use the permanent place ID even after moving or renaming it",()=>{
  for(const [mode,address,expected] of [
    ["app","","homeassistant://navigate"],
    ["web","http://homeassistant.local:8123/","http://homeassistant.local:8123"],
    ["web","https://ha.example.org","https://ha.example.org"]
  ]){
    const base=linkBase(mode,address);
    assert.equal(base,expected);
    const expectedCode=renderSVG(expected+"/storage-assistant/contents/"+id,{ecc:"M",border:4,pixelSize:1});
    for(const p of [place,{...place,title:"Toolbox",parent:"Garage",type:"Box"}]){
      const html=labelHTML(p,{...options,base},String);
      assert.ok(html.includes(expectedCode));
      assert.doesNotMatch(html,/<script|<img|<iframe/);
    }
  }
});
