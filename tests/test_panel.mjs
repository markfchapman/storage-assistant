import assert from "node:assert/strict";
import test from "node:test";

// Exercise the panel's rendering logic without a live Home Assistant instance.
let Panel;
globalThis.HTMLElement=class {};
globalThis.customElements={get:()=>undefined,define:(_,cls)=>{Panel=cls}};
await import("../custom_components/storage_assistant/panel.js");

function fixture(){
  const panel=Object.create(Panel.prototype);
  const list={innerHTML:"",children:[]},size={};
  panel.$=selector=>selector==="#list"?list:size;
  panel.query=panel.scope=panel.source="";
  const places={
    room:{name:"Office",parent:null,aliases:[],area_id:"office"},
    unit:{name:"Parts rack",parent:"room",aliases:[]},
    cell:{name:"D2",parent:"unit",aliases:[],compartment_label:"Drawer"},
    loose:{name:"Workbench",parent:null,aliases:[]},
  };
  panel.data={places,items:{
    keys:{name:"Keys",aliases:[],spots:[
      {at:"room",home:"room",qty:2},{at:"cell",home:"cell",qty:7}
    ]}
  }};
  panel.paths=Object.keys(places).map(id=>[id,panel.path(id)]);
  return {panel,list};
}

test("created units remain reachable when the inherited room row is hidden",()=>{
  const {panel,list}=fixture();
  panel.tab="places";
  panel.source="created";
  panel.drawList();
  assert.match(list.innerHTML,/data-open="unit"/);
  assert.match(list.innerHTML,/data-open="loose"/);
  assert.doesNotMatch(list.innerHTML,/data-open="room"/);
  panel.query="d2";
  panel.drawList();
  assert.match(list.innerHTML,/data-open="cell"/);
  panel.query="";
  panel.source="ha";
  panel.drawList();
  assert.match(list.innerHTML,/data-open="room"/);
  assert.doesNotMatch(list.innerHTML,/data-open="(loose|cell|unit)"/);
});

test("item filters apply to each current batch and combine with room and search",()=>{
  const {panel,list}=fixture();
  panel.tab="items";
  panel.scope="room";
  panel.source="created";
  panel.drawList();
  assert.match(list.innerHTML,/× 7/);
  assert.doesNotMatch(list.innerHTML,/× 2/);
  panel.source="ha";
  panel.drawList();
  assert.match(list.innerHTML,/× 2/);
  assert.doesNotMatch(list.innerHTML,/× 7/);
  panel.query="drawer";
  panel.drawList();
  assert.doesNotMatch(list.innerHTML,/Keys/);
});

test("a delayed previous scan cannot overwrite the current read-only result",async()=>{
  const {panel,list}=fixture();
  panel.admin=false;
  panel.data=null;
  panel.isConnected=true;
  const pending=new Map();
  list.replaceChildren=()=>{list.innerHTML=""};
  panel.ha={callWS:msg=>{
    assert.equal(msg.type,"storage_assistant/contents");
    return new Promise(resolve=>pending.set(msg.location,resolve));
  }};
  panel.$=selector=>selector==="#list"?list:null;
  const a="a".repeat(32),b="b".repeat(32);
  panel.setTarget("/contents/"+a);
  panel.setTarget("/contents/"+b);
  pending.get(b)({name:"Drawer B",items:[{name:"<keys>",spots:[{qty:3,location:""}]}]});
  await Promise.resolve();
  pending.get(a)({name:"Drawer A",items:[]});
  await Promise.resolve();
  assert.match(list.innerHTML,/Drawer B/);
  assert.match(list.innerHTML,/&lt;keys&gt;/);
  assert.doesNotMatch(list.innerHTML,/Drawer A|<button|data-item/);
  assert.equal(panel.data,null);
});
