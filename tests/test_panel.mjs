import assert from "node:assert/strict";
import test from "node:test";

// Exercise the panel's rendering logic without a live Home Assistant instance.
let Panel,Card;
globalThis.window={};
globalThis.HTMLElement=class {};
globalThis.customElements={get:()=>undefined,define:(tag,cls)=>{
  if(tag==="storage-assistant-panel")Panel=cls;
  if(tag==="storage-assistant-consumables")Card=cls;
}};
await import("../custom_components/storage_assistant/panel.js");
await import("../custom_components/storage_assistant/consumables-card.js");

test("stock history includes both selected days and separates usage from recounts",()=>{
  const {panel}=fixture();
  const now=new Date(2026,4,6,12);
  const series=[
    [+new Date(2026,4,1),12,"start"],[+new Date(2026,4,2,11),8,"use"],
    [+new Date(2026,4,3),6,"use"],[+new Date(2026,4,3,15),9,"restock"],
    [+new Date(2026,4,4,12),7,"adjust"],[+new Date(2026,4,4,23,59,59,999),0,"use"],
    [+new Date(2026,4,5),15,"restock"],
  ];
  const result=panel.stockWindow(series,{days:"custom",from:"2026-05-03",to:"2026-05-04"},now);
  assert.deepEqual(result.points.map(p=>p.qty),[8,6,9,7,0,0]);
  assert.equal(result.used,9);
  assert.equal(result.restocked,3);
  assert.equal(result.adjusted,-2);
  assert.equal(result.partial,false);
  const single=panel.stockWindow(series,{days:"custom",from:"2026-05-06",to:"2026-05-06"},now);
  assert.equal(single.to,+now);
  assert.equal(single.used,0);
  assert.equal(single.restocked,0);
  assert.deepEqual(single.points.map(p=>p.qty),[15,15]);
});

test("stock history only plots known counts and accepts zero at the start",()=>{
  const {panel}=fixture();
  const now=new Date(2026,2,30,12),first=+new Date(2026,2,29,3);
  const series=[[first,0,"start"],[first,5,"restock"],[first,3,"use"]];
  const weekly=panel.stockWindow(series,{days:"7"},now);
  assert.equal(weekly.partial,true);
  assert.equal(weekly.from,first);
  assert.deepEqual(weekly.points.map(p=>p.qty),[0,5,3,3]);
  assert.equal(weekly.used,2);
  assert.equal(weekly.restocked,5);
  assert.equal(panel.stockWindow(series,{days:"all"},now).partial,false);
  const custom=(from,to)=>panel.stockWindow(series,{days:"custom",from,to},now);
  assert.match(custom("2026-03-20","2026-03-28").error,/No records/);
  assert.match(custom("2026-03-30","2026-03-29").error,/end date/);
  assert.match(custom("2026-03-20","2026-03-31").error,/today/);
  assert.match(custom("","").error,/Choose/);
  assert.match(panel.stockWindow([],{days:"all"},now).error,/No quantities/);
  const earlier=[[+new Date(2025,1,1),22,"start"]];
  for(const days of [7,30,90,365]){
    const result=panel.stockWindow(earlier,{days:String(days)},now);
    assert.equal(result.from,+new Date(2026,2,31-days));
    assert.equal(result.points[0].qty,22);
  }
});

test("stock chart links are limited to consumables and escape the item name",()=>{
  const {panel,list}=fixture();
  panel.tab="items";
  panel.drawList();
  assert.doesNotMatch(list.innerHTML,/data-stock-history/);
  panel.data.items.keys.consumable=true;
  panel.data.items.keys.name='Cells "A" <test>';
  panel.drawList();
  assert.match(list.innerHTML,/data-stock-history="keys"/);
  assert.match(list.innerHTML,/View stock history for Cells &quot;A&quot; &lt;test&gt;/);
  panel.data.items.keys.consumable=false;
  panel.drawStock();
  assert.match(list.innerHTML,/No consumables yet/);
});

function fixture(){
  const panel=Object.create(Panel.prototype);
  const list={innerHTML:"",children:[]},size={};
  panel.$=selector=>selector==="#list"?list:size;
  panel.query=panel.scope=panel.source=panel.itemTypeFilter="";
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

test("item type uses the saved classification, even for counted and depleted items",()=>{
  const {panel,list}=fixture();
  panel.tab="items";
  panel.data.items.cells={name:"Coin cells",aliases:[],consumable:true,minimum:4,
    spots:[{at:"cell",home:"cell",qty:0}]};
  panel.drawList();
  assert.match(list.innerHTML,/<span>Type<\/span>/);
  assert.match(list.innerHTML,/item-type reusable">Reusable/);
  assert.match(list.innerHTML,/item-type consumable">Consumable/);
  assert.match(list.innerHTML,/Out of stock/);
  assert.equal(panel.$("#size").textContent,"2 entries");
  panel.itemTypeFilter="reusable";
  panel.drawList();
  assert.match(list.innerHTML,/Keys/);
  assert.doesNotMatch(list.innerHTML,/Coin cells/);
  assert.equal(panel.$("#size").textContent,"1 entry");
  panel.itemTypeFilter="consumable";
  panel.drawList();
  assert.match(list.innerHTML,/Coin cells/);
  assert.doesNotMatch(list.innerHTML,/Keys/);
  panel.data.items.cells.consumable=false;
  panel.drawList();
  assert.match(list.innerHTML,/No matching items/);
  assert.doesNotMatch(list.innerHTML,/Remember your first item/);
  assert.equal(panel.$("#size").textContent,"0 entries");
  panel.itemTypeFilter="";
  panel.drawList();
  assert.equal(panel.$("#size").textContent,"2 entries");
});

test("item type combines with search, source, location and stock filters",()=>{
  const {panel,list}=fixture();
  panel.tab="items";
  panel.data.items.cells={name:"Coin cells",aliases:["Batteries"],consumable:true,minimum:3,
    spots:[{at:"cell",home:"cell",qty:3}]};
  panel.itemTypeFilter="consumable";
  panel.source="created";
  panel.scope="room";
  panel.query="batteries";
  panel.drawList();
  assert.match(list.innerHTML,/Coin cells/);
  assert.doesNotMatch(list.innerHTML,/Keys/);
  panel.source="ha";
  panel.drawList();
  assert.match(list.innerHTML,/No matching items/);
  panel.source="";
  panel.query="";
  panel.scope="low";
  panel.drawList();
  assert.match(list.innerHTML,/Coin cells/);
  panel.itemTypeFilter="reusable";
  panel.drawList();
  assert.match(list.innerHTML,/No matching items/);
  assert.doesNotMatch(list.innerHTML,/No low stock/);
});

test("search finds spoken variants of items and labelled grid paths",()=>{
  const {panel,list}=fixture();
  panel.data.items.keys.name="Dremmel";
  panel.data.places.unit.name="Kallax";
  panel.paths=Object.keys(panel.data.places).map(id=>[id,panel.path(id)]);
  panel.tab="items";
  for(const text of ["dremel","calax d2","kallax d2"]){
    panel.query=text;
    panel.drawList();
    assert.match(list.innerHTML,/Dremmel/);
  }
  panel.tab="places";
  panel.query="calax d2";
  panel.drawList();
  assert.match(list.innerHTML,/data-open="cell"/);
  assert.match(list.innerHTML,/Kallax/);
});

test("the display alias follows the address and other names are only searched",()=>{
  const {panel,list}=fixture(),{places}=panel.data;
  places.room.area_aliases=["Study"];
  places.unit.name="Kallax";
  places.unit.aliases=["Calax"];
  places.cell.name="C6";
  places.cell.aliases=["Battery <Drawer>","Power supplies"];
  places.cell.display_alias="Battery <Drawer>";
  panel.paths=Object.keys(places).map(id=>[id,panel.path(id)]);
  assert.match(panel.options("cell"),/Office +\/ +Kallax +\/ +C6 · Drawer \[Battery &lt;Drawer&gt;\]/);
  assert.doesNotMatch(panel.options("cell"),/Calax|Power supplies|<Drawer>/);
  assert.equal(panel.path("cell",false).includes("Battery"),false);
  for(const query of ["battery","c6","kallax drawer","office battery","study power","supplies calax"]){
    panel.query=query;
    panel.tab="items";
    panel.drawList();
    assert.match(list.innerHTML,/Battery &lt;Drawer&gt;/,query);
    panel.tab="places";
    panel.drawList();
    assert.match(list.innerHTML,/data-open="cell"/,query);
    assert.doesNotMatch(list.innerHTML,/Power supplies|Calax|<Drawer>/);
  }
  panel.query="workshop battery";
  panel.drawList();
  assert.doesNotMatch(list.innerHTML,/data-open="cell"/);
});

test("printing a location passes only the chosen display alias with its original address",()=>{
  const {panel}=fixture(),{unit,cell}=panel.data.places;
  unit.display_alias="Tools";
  cell.aliases=["Battery Drawer","Wrong spelling"];
  cell.display_alias="Battery Drawer";
  assert.deepEqual(panel.labelPlace("cell"),{
    id:"cell",title:"D2",type:"Drawer",parent:"Office / Parts rack",display_alias:"Battery Drawer"
  });
  delete cell.display_alias;
  assert.equal(panel.labelPlace("cell").display_alias,undefined);
  assert.equal(panel.labelPlace("unit").display_alias,"Tools");
});

test("grid keeps the code and shows the selected alias, type and distinct item count",()=>{
  const {panel,list}=fixture(),{places,items}=panel.data;
  panel.tab="places";
  panel.scope="unit";
  places.cell.name="A1";
  places.cell.aliases=["Battery Drawer","Calax"];
  places.cell.learned_aliases={Calax:{}};
  places.cell.display_alias="Battery Drawer";
  items.keys.spots.push({at:"cell",home:"loose",qty:1});
  items.cells={name:"Coin cells",aliases:[],spots:[{at:"cell",home:"cell",qty:30}]};
  panel.drawList();
  assert.match(list.innerHTML,/<strong>A1<\/strong><span class="slot-alias">Battery Drawer<\/span>/);
  assert.match(list.innerHTML,/Drawer · 2 items/);
  assert.doesNotMatch(list.innerHTML,/Calax/);
  delete places.cell.display_alias;
  panel.drawList();
  assert.doesNotMatch(list.innerHTML,/Battery Drawer|Calax/);
  assert.match(list.innerHTML,/Coin cells \+1/);
});

test("alias filters show editable local names, including older unclassified aliases",()=>{
  const {panel,list}=fixture();
  panel.tab="aliases";
  const {items,places}=panel.data;
  places.room.area_aliases=["Study"];
  places.loose.catch_all=1;
  places.loose.aliases=["System"];
  panel.drawList();
  assert.match(list.innerHTML,/No aliases yet/);
  places.unit.aliases=["Parts shelf","<other>"];
  places.unit.learned_aliases={"Parts shelf":{at:"2026-01-20T01:00:00Z",from_history:true}};
  items.keys.aliases=["Spares"];
  items.keys.learned_aliases={Spares:{at:"2026-02-20T01:00:00Z"}};
  panel.drawList();
  assert.doesNotMatch(list.innerHTML,/Study|System|<other>/);
  assert.match(list.innerHTML,/&lt;other&gt;/);
  assert.match(list.innerHTML,/From history/);
  assert.ok(list.innerHTML.indexOf("Spares")<list.innerHTML.indexOf("Parts shelf"));
  panel.aliasSource="learned";
  panel.aliasKind="items";
  panel.query="drawer d2";
  panel.drawList();
  assert.match(list.innerHTML,/Spares/);
  assert.match(list.innerHTML,/data-alias-action="edit"/);
  assert.match(list.innerHTML,/data-alias-action="remove"/);
  assert.doesNotMatch(list.innerHTML,/Parts shelf|&lt;other&gt;/);
  panel.aliasKind="places";
  panel.drawList();
  assert.match(list.innerHTML,/No matching aliases/);
  panel.query="office";
  panel.aliasSource="other";
  panel.drawList();
  assert.match(list.innerHTML,/&lt;other&gt;/);
  assert.doesNotMatch(list.innerHTML,/Spares|Parts shelf/);
});

test("Add alias offers items and full location paths even before the first alias",()=>{
  const {panel,list}=fixture();
  panel.data.places.loose.catch_all=1;
  panel.data.items.keys.name="Keys <spare>";
  const tools={},type={},search={focus(){}},choices={};
  const controls={"#list":list,"#tools":tools,"#alias-filter":type,"#alias-search":search,
    "#alias-options":choices,dialog:{showModal(){}}};
  panel.$=selector=>controls[selector]??={};
  panel.aliasKind="places";
  panel.aliasFilters();
  assert.match(list.innerHTML,/No aliases yet/);
  assert.match(tools.innerHTML,/Add alias/);
  controls["#add-alias"].onclick();
  assert.equal(type.value,"places");
  assert.match(choices.innerHTML,/Office +\/ +Parts rack +\/ +D2 · Drawer/);
  assert.match(choices.innerHTML,/data-owner="room"/);
  assert.doesNotMatch(choices.innerHTML,/Workbench|Keys/);
  search.value="D2 office";
  search.oninput();
  assert.match(choices.innerHTML,/data-owner="cell"/);
  assert.doesNotMatch(choices.innerHTML,/data-owner="room"/);
  type.value="items";
  type.onchange();
  assert.match(choices.innerHTML,/Keys &lt;spare&gt;/);
  assert.doesNotMatch(choices.innerHTML,/data-owner="cell"/);
  search.value="missing";
  search.oninput();
  assert.match(choices.innerHTML,/No matches/);
});

test("multiple aliases use one request for the chosen record and editor revision",async()=>{
  for(const [kind,owner] of [["items","keys"],["places","unit"]]){
    const {panel}=fixture();
    const input={value:"",focus(){},select(){}},submit={};
    const form={elements:{namedItem:()=>input},querySelector:()=>submit,contains:b=>b===submit};
    const controls={"#form":form,dialog:{open:true,close(){}}, "#q":{value:"hidden"}};
    panel.$=selector=>controls[selector]??={};
    panel.tab="aliases";
    panel.aliasSource="learned";
    panel.aliasKind=kind==="items"?"places":"items";
    panel.data.revision=4;
    panel.aliasEditor({kind,owner},false,()=>{});
    assert.ok(submit.disabled);
    assert.match(form.innerHTML,/Separate names with commas/);
    input.value=",   ,";
    input.oninput();
    assert.ok(submit.disabled);
    input.value=Array(17).fill("Alias").join(",");
    input.oninput();
    assert.ok(submit.disabled);
    assert.match(controls["#error"].textContent,/16 aliases/);
    panel.data.revision=5;
    input.value="  Spare, , Backup, Extra,  ";
    input.oninput();
    assert.equal(submit.textContent,"Save 3 aliases");
    assert.equal(controls["#error"].textContent,"");
    const sent=[];
    panel.request=async(...args)=>{sent.push(args);return {speech:"Saved"}};
    panel.notify=()=>{};
    await form.onsubmit({preventDefault(){}});
    assert.deepEqual(sent,[["add_alias",{revision:4,fields:{kind,identifier:owner,alias:"Spare, , Backup, Extra,"}}]]);
    assert.equal(panel.aliasSource,"");
    assert.equal(panel.aliasKind,kind);
    assert.equal(controls["#q"].value,"");
  }
});

test("deletion review counts each item once and includes nested and borrowed items",()=>{
  const {panel}=fixture();
  panel.data.items.keys.spots[0].at="unit";
  panel.data.items.cable={name:"<cable>",aliases:[],spots:[{home:"cell",at:"loose",qty:null}]};
  const review=panel.deletionReview("unit");
  assert.match(review,/1 nested location\b/);
  assert.match(review,/2 items will be kept/);
  assert.match(review,/Keys, &lt;cable&gt;/);
  assert.doesNotMatch(review,/<cable>/);
  assert.match(review,/Catch-all/);
  assert.match(review,/QR labels/);
  assert.match(review,/Delete and keep items/);
  assert.match(panel.deletionReview("room"),/2 nested locations/);
  delete panel.data.items.cable;
  assert.match(panel.deletionReview("loose"),/No items or usual homes are affected/);
});

test("Catch-all shows missing homes and current locations without unrelated batches",()=>{
  const {panel,list}=fixture();
  const {places,items}=panel.data;
  places.unit.catch_all=1;
  places.unit.name="Catch-all";
  places.unit.parent=null;
  places.cell.catch_all=2;
  items.cable={name:"Cable",aliases:[],spots:[{home:"unit",at:"room",qty:3}]};
  items.chips={name:"Chips",aliases:[],spots:[{home:"loose",at:"cell",qty:5}]};
  panel.scope="unit";
  panel.tab="items";
  panel.drawList();
  assert.match(list.innerHTML,/Keys/);
  assert.match(list.innerHTML,/Cable/);
  assert.match(list.innerHTML,/Chips/);
  assert.match(list.innerHTML,/Choose a home/);
  assert.doesNotMatch(list.innerHTML,/× 2/);
  assert.doesNotMatch(panel.options("",null,true),/value="(unit|cell)"/);
  panel.scope="away";
  panel.drawList();
  assert.match(list.innerHTML,/Chips/);
  assert.doesNotMatch(list.innerHTML,/Cable/);
  panel.tab="places";
  panel.scope="";
  panel.drawList();
  assert.match(list.innerHTML,/Review items from deleted locations/);
  assert.match(list.innerHTML,/3 items/);
});

test("admin and household scans lead with the display alias and retain the address",async()=>{
  const {panel,list}=fixture();
  const cell=panel.data.places.cell;
  cell.aliases=["Battery <Drawer>","Private spelling"];
  cell.display_alias=cell.aliases[0];
  panel.scanId="cell";
  panel.drawScan();
  const heading=/<span>Office\s+\/\s+Parts rack \/ D2 · Drawer<\/span><h1>Battery &lt;Drawer&gt;<\/h1>/;
  assert.match(list.innerHTML,heading);
  assert.match(list.innerHTML,/Open location/);
  assert.doesNotMatch(list.innerHTML,/Private spelling|<Drawer>/);

  panel.data=null;
  panel.ha={callWS:async()=>({...cell,parent:"Office / Parts rack",items:[]})};
  await panel.loadLabel();
  assert.match(list.innerHTML,heading);
  assert.match(list.innerHTML,/Read only/);
  assert.match(list.innerHTML,/Nothing stored here yet/);
  assert.doesNotMatch(list.innerHTML,/Private spelling|<Drawer>|<button|data-item/);
  delete cell.display_alias;
  await panel.loadLabel();
  assert.match(list.innerHTML,/<span>Office \/ Parts rack<\/span><h1>D2 · Drawer<\/h1>/);
  assert.doesNotMatch(list.innerHTML,/Battery|Private spelling/);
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

test("low stock uses household totals and keeps depleted records editable",()=>{
  const {panel,list}=fixture();
  panel.tab="items";
  panel.scope="low";
  const supply=panel.data.items.supply={
    name:"Coffee",aliases:[],consumable:true,unit:"packs",minimum:3,
    spots:[{at:"cell",home:"unit",qty:2},{at:"room",home:"room",qty:2}]
  };
  panel.drawList();
  assert.doesNotMatch(list.innerHTML,/Coffee|Keys/);
  supply.spots[0].qty=1;
  panel.drawList();
  assert.match(list.innerHTML,/Low stock/);
  assert.match(list.innerHTML,/<b>1<small>packs<\/small><\/b>/);
  supply.spots.forEach(s=>s.qty=0);
  panel.drawList();
  assert.match(list.innerHTML,/Out of stock/);
  assert.match(list.innerHTML,/data-id="supply"/);
  panel.scope="away";
  panel.drawList();
  assert.doesNotMatch(list.innerHTML,/Coffee/);
  panel.tab="places";
  panel.scope="cell";
  panel.drawList();
  assert.doesNotMatch(list.innerHTML,/Coffee/);
});

function dashboard(){
  const card=Object.create(Card.prototype), status={}, alert={};
  card.shadowRoot={querySelector:selector=>selector==='[role="status"]'?status:alert};
  card.list={innerHTML:"",setAttribute(){},querySelector(){return null}};
  card.rows=[];
  card.config=Card.getStubConfig();
  const attrs={storage_assistant_consumable:true,item_name:"AA <cells>",reorder_level:4,low_stock:true};
  const states={"sensor.cells":{attributes:attrs,state:"3"},"sensor.other":{attributes:{},state:"5"}};
  card.hass={states,user:{id:"owner",is_admin:true}};
  return {card,status,alert};
}

test("stock card limits buttons to administrators and escapes names",()=>{
  const {card}=dashboard();
  assert.equal(card.config.type,"custom:storage-assistant-consumables");
  assert.match(card.list.innerHTML,/AA &lt;cells&gt;/);
  assert.doesNotMatch(card.list.innerHTML,/<cells>|sensor.other/);
  assert.match(card.list.innerHTML,/Use one/);
  assert.match(card.list.innerHTML,/Add one/);
  card.config.read_only=true;
  card.refresh();
  assert.doesNotMatch(card.list.innerHTML,/<button/);
  card.config.read_only=false;
  card.hass={...card.ha,user:{id:"guest",is_admin:false}};
  assert.doesNotMatch(card.list.innerHTML,/<button/);
  assert.match(card.list.innerHTML,/Low stock/);
});

test("one stock delta per pending request, location choice, stale updates and errors",async()=>{
  const {card,status,alert}=dashboard();
  const calls=[];
  let finish;
  card.ha.callWS=msg=>new Promise(resolve=>{calls.push(msg);finish=resolve});
  const pending=card.adjust("sensor.cells","use");
  await card.adjust("sensor.cells","use");
  assert.deepEqual(calls,[{type:"storage_assistant/stock",entity_id:"sensor.cells",operation:"use"}]);
  finish({locations:[{id:"a",name:"<Office>",qty:3},{id:"b",name:"Hall",qty:0}]});
  await pending;
  assert.match(card.list.innerHTML,/&lt;Office&gt;/);
  assert.match(card.list.innerHTML,/data-location="b"\s+disabled/);
  const apply=card.adjust("sensor.cells","use","a");
  assert.equal(calls[1].location_id,"a");
  finish({total:2});
  await apply;
  assert.match(status.textContent,/2 remaining/);
  assert.doesNotMatch(card.list.innerHTML,/Use one from/);
  card.ha.states["sensor.cells"].state="0";
  card.refresh();
  await card.adjust("sensor.cells","use");
  assert.equal(calls.length,2);
  assert.match(card.list.innerHTML,/Out of stock/);
  card.ha.callWS=async()=>{throw Error("Try later")};
  await card.adjust("sensor.cells","restock");
  assert.equal(alert.textContent,"Try later");
  assert.equal(card.pending,null);
  card.disconnectedCallback();
});

test("descriptions are searchable in Items and Locations and rendered as plain text",()=>{
  const {panel,list}=fixture();
  panel.tab="items";
  panel.drawList();
  assert.doesNotMatch(list.innerHTML,/item-description/);
  panel.data.items.keys.description="Spare key. ".repeat(30)+"Garage\nDoor </textarea><b>12 & 13</b>";
  for(const tab of ["items","places"]){
    panel.tab=tab;
    panel.query="garage door";
    panel.drawList();
    assert.match(list.innerHTML,/data-item="keys"/);
    assert.match(list.innerHTML,/item-description">….*Garage Door &lt;\/textarea&gt;&lt;b&gt;12 &amp; 13/);
    assert.doesNotMatch(list.innerHTML,/<\/textarea>/);
    panel.query="unrelated";
    panel.drawList();
    assert.doesNotMatch(list.innerHTML,/data-item="keys"/);
  }
});

test("tag search and exact tag filter work with multiple locations, types and escaping",()=>{
  const {panel,list}=fixture();
  panel.tab="items";
  panel.data.items.keys.tags=["Camping","First Aid"];
  panel.data.items.food={name:"Beans",aliases:[],tags:["Prepping","Camping food","<b>Test</b>"],
    consumable:true,spots:[{at:"room",home:"room",qty:5}]};
  panel.query="camping";
  panel.drawList();
  assert.equal(panel.$("#size").textContent,"2 entries");
  assert.match(list.innerHTML,/&lt;b&gt;Test&lt;\/b&gt;/);
  panel.tagFilter="camping";
  panel.drawList();
  assert.match(list.innerHTML,/Keys/);
  assert.match(list.innerHTML,/× 2/);
  assert.match(list.innerHTML,/× 7/);
  assert.doesNotMatch(list.innerHTML,/Beans|data-stock/);
  panel.itemTypeFilter="consumable";
  panel.drawList();
  assert.match(list.innerHTML,/No matching items/);
  panel.tagFilter="prepping";
  panel.query="beans";
  panel.drawList();
  assert.match(list.innerHTML,/Beans/);
  assert.doesNotMatch(list.innerHTML,/Keys/);
});

test("consumable buttons adjust only the chosen location and respect the count limits",()=>{
  const {panel,list}=fixture();
  panel.tab="items";
  panel.drawList();
  assert.doesNotMatch(list.innerHTML,/data-stock/);
  panel.data.items.keys.consumable=true;
  panel.data.items.keys.spots[0].qty=0;
  panel.data.items.keys.spots[1].qty=999999999;
  panel.drawList();
  assert.equal(list.innerHTML.match(/data-stock=/g).length,4);
  assert.match(list.innerHTML,/data-stock="use" data-location="room"[^>]+disabled/);
  assert.match(list.innerHTML,/data-stock="restock" data-location="cell"[^>]+disabled/);
  assert.doesNotMatch(list.innerHTML,/data-stock="use" data-location="cell"[^>]+disabled/);
  panel.source="ha";
  panel.drawList();
  assert.equal(list.innerHTML.match(/data-stock=/g).length,2);
  assert.doesNotMatch(list.innerHTML,/data-location="cell"/);
});

test("pending panel taps cannot duplicate a stock change and errors refresh without retry",async()=>{
  const {panel}=fixture();
  const button={dataset:{stock:"use",location:"cell"},matches:()=>false,
    closest:()=>({dataset:{id:"keys"}})};
  panel.root={querySelectorAll:()=>[button]};
  const requests=[],messages=[];
  let reject,loads=0;
  panel.notify=msg=>messages.push(msg);
  panel.load=async()=>{loads++};
  panel.request=(action,request)=>{
    requests.push({action,...request});
    return new Promise((_,fail)=>{reject=fail});
  };
  await panel.adjustStock(button);
  assert.equal(requests.length,0);
  panel.admin=true;
  const pending=panel.adjustStock(button);
  assert.equal(button.disabled,true);
  await panel.adjustStock(button);
  reject(new Error("Inventory changed."));
  await pending;
  assert.deepEqual(requests,[{action:"adjust_stock",fields:{kind:"items",identifier:"keys",location_id:"cell",operation:"use"}}]);
  assert.equal(button.disabled,false);
  assert.equal(loads,1);
  assert.deepEqual(messages,["Inventory changed."]);
});
