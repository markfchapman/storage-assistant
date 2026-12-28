// Storage Assistant dashboard card. All writes go through the integration.
(() => {
  const tag = "storage-assistant-consumables";
  if (customElements.get(tag)) return;

  const esc = text => String(text ?? "").replace(/[&<>"']/g, c => ({
    "&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"
  }[c]));
  const styles = `
    :host{display:block;container-type:inline-size}
    *{box-sizing:border-box}
    ha-card{display:block;color:var(--primary-text-color);padding:16px 16px 4px}
    h2{font:var(--ha-font-body-lg,500 20px/1.3 sans-serif);font-size:20px;font-weight:500;margin:0 0 14px;overflow-wrap:anywhere}
    .row{display:grid;grid-template-columns:minmax(0,1fr) minmax(128px,auto) 66px;align-items:center;gap:10px;text-align:center;font-variant-numeric:tabular-nums}
    .read .row{grid-template-columns:minmax(0,1fr) 22% 24%}
    .head{font-size:12px;color:var(--secondary-text-color);padding-bottom:8px;font-weight:500}
    .row>:first-child{text-align:left}
    section{border-top:1px solid var(--divider-color,#8884);padding:12px 0}
    .name{overflow-wrap:anywhere;font-size:15px;font-weight:500;line-height:1.3}
    .status{display:flex;gap:6px;align-items:center;font-size:12px;line-height:1.3;margin-top:4px;color:var(--secondary-text-color)}
    .status::before{content:"";width:7px;height:7px;background:var(--success-color,#43a047);border-radius:50%;flex:none}
    .low::before{background:var(--warning-color,#ff9800)}
    .out::before{background:var(--error-color,#db4437)}
    .unknown::before{background:currentColor}
    .controls{display:flex;align-items:center;justify-content:center}
    .total{min-width:42px;padding:0 4px;font-weight:600;font-size:17px}
    .threshold{font-size:15px;overflow-wrap:anywhere}
    button{cursor:pointer;min-height:42px;border:0;font:inherit;color:inherit;touch-action:manipulation;border-radius:12px}
    .step{font:500 24px/1 sans-serif;width:42px;color:var(--primary-color,#039be5);background:color-mix(in srgb,currentColor 11%,transparent)}
    button:hover:not(:disabled){background:color-mix(in srgb,currentColor 18%,transparent)}
    button:active:not(:disabled){background:color-mix(in srgb,currentColor 27%,transparent)}
    button:focus-visible{outline:2px solid var(--primary-color);outline-offset:2px}
    button:disabled{opacity:.35;cursor:default}
    .choices{margin-top:10px;padding:8px;background:color-mix(in srgb,currentColor 5%,transparent);border-radius:14px}
    .choices div,.place{display:flex;align-items:center;justify-content:space-between;gap:10px}
    .choices div{padding-left:8px;font-weight:500}
    .place{width:100%;margin-top:4px;text-align:left;background:var(--card-background-color);padding:8px 12px;overflow-wrap:anywhere}
    .cancel{background:none;font-size:14px;color:var(--primary-color)}
    .error{color:var(--error-color,#db4437);padding:6px 0 12px}
    .sr{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
    p{margin:4px 0 12px;color:var(--secondary-text-color)}
    @container (max-width:360px){
      ha-card{padding:14px 10px 4px}
      .row{gap:5px;grid-template-columns:minmax(0,1fr) minmax(118px,auto) 62px}
      .step{width:40px}
      .total{min-width:36px}
    }
    @container (max-width:270px){
      .edit .head{display:none}
      .edit .row{grid-template-columns:1fr auto}
      .edit .name{grid-column:1/-1}
      .edit .controls{justify-content:start}
      .edit .threshold::before{content:"Reorder at ";font-size:12px}
    }
  `;

  class ConsumablesCard extends HTMLElement {
    constructor(){
      super();
      this.attachShadow({mode:"open"});
      this.shadowRoot.innerHTML=`<style>${styles}</style><ha-card>
        <h2></h2><div id="rows"></div><div class="sr" role="status"></div>
        <div role="alert"></div></ha-card>`;
      this.list=this.shadowRoot.querySelector("#rows");
      this.list.addEventListener("click",event=>{
        const button=event.target.closest("button");
        if(!button||button.disabled)return;
        const id=button.closest("section").dataset.id;
        if(button.classList.contains("cancel")){
          const operation=this.choice.operation;
          this.choice=null;
          this.draw();
          this.focusStep(id,operation);
          this.settleOrder();
        }else{
          this.adjust(id,button.dataset.op,button.dataset.location);
        }
      });
      this.rows=[];
    }

    disconnectedCallback(){
      clearTimeout(this.settle);
      this.settle=null;
    }

    static getStubConfig(){return {type:"custom:"+tag,title:"Consumables"}}
    getCardSize(){return 2+Math.ceil(this.rows.length*1.4)}
    getGridOptions(){return {columns:12,rows:"auto",min_columns:6}}
    setConfig(config){
      this.config=config;
      this.shadowRoot.querySelector("h2").textContent=config.title||"Consumables";
      this.refresh();
    }
    set hass(hass){
      if(this.ha?.user?.id!==hass.user?.id||this.ha?.user?.is_admin!==hass.user?.is_admin){
        this.signature=this.choice=this.pending=null;
        this.report("");
      }
      this.ha=hass;
      this.refresh();
    }
    get editable(){return this.ha?.user?.is_admin===true && !this.config?.read_only}

    refresh(){
      if(!this.ha||!this.config)return;
      const rows=[];
      for(const id in this.ha.states){
        if(!id.startsWith("sensor."))continue;
        const state=this.ha.states[id],a=state.attributes;
        if(a.storage_assistant_consumable!==true)continue;
        const qty=/^\d+$/.test(state.state)?Number(state.state):null;
        rows.push({id,name:a.item_name,unit:a.unit_of_measurement,qty,minimum:a.reorder_level,low:a.low_stock===true});
      }
      const signature=JSON.stringify([this.editable,rows]);
      if(this.signature===signature)return;
      this.signature=signature;
      // Keep buttons under the user's finger while a series of taps crosses a threshold.
      if(this.pending||this.settle||this.choice){
        const order=new Map(this.rows.map((r,i)=>[r.id,i]));
        rows.sort((a,b)=>(order.get(a.id)??Infinity)-(order.get(b.id)??Infinity));
      }else{
        rows.sort((a,b)=>Number(b.low)-Number(a.low)||a.name.localeCompare(b.name));
      }
      this.rows=rows;
      if(this.choice&&(!this.editable||!rows.some(r=>r.id===this.choice.id)))this.choice=null;
      this.draw();
    }

    settleOrder(){
      clearTimeout(this.settle);
      this.settle=setTimeout(()=>{
        this.settle=null;
        if(this.pending||this.choice)return;
        this.signature=null;
        this.refresh();
      },1800);
    }

    focusStep(id,operation){
      const row=[...this.list.querySelectorAll("section")].find(el=>el.dataset.id===id);
      row?.querySelector(`.step[data-op="${operation}"]:not(:disabled)`)?.focus({preventScroll:true});
    }

    report(message,error=false){
      const alert=this.shadowRoot.querySelector('[role="alert"]');
      alert.className=error?"error":"";
      alert.textContent=error?message:"";
      this.shadowRoot.querySelector('[role="status"]').textContent=error?"":message;
    }

    async adjust(id,operation,location_id){
      if(!this.editable||this.pending)return;
      const row=this.rows.find(r=>r.id===id);
      if(!row||row.qty==null||(operation==="use"&&!row.qty))return;
      const request={type:"storage_assistant/stock",entity_id:id,operation};
      if(location_id)request.location_id=location_id;
      this.pending=request;
      const keyboard=this.shadowRoot.activeElement?.matches(":focus-visible");
      this.report("");
      this.draw();
      try{
        const result=await this.ha.callWS(request);
        if(this.pending!==request)return;
        this.choice=result.locations?{id,operation,locations:result.locations}:null;
        if(!this.choice)this.report(`${row.name}. ${result.total} remaining.`);
      }catch(error){
        if(this.pending!==request)return;
        this.choice=null;
        this.report(error?.message||"Could not confirm the change. Check the count before trying again.",true);
      }finally{
        if(this.pending===request){
          this.pending=null;
          this.draw();
          if(this.choice)this.list.querySelector(".place:not(:disabled)")?.focus({preventScroll:true});
          else{
            if(keyboard)this.focusStep(id,operation);
            this.settleOrder();
          }
        }
      }
    }

    choices(row){
      const {operation,locations}=this.choice;
      const use=operation==="use";
      return `<div class="choices" role="group" aria-label="Choose a location for ${esc(row.name)}">
        <div>${use?"Use one from":"Add one to"}<button class="cancel" ${this.pending?"disabled":""}>Cancel</button></div>
        ${locations.map(p=>`<button class="place" data-op="${operation}" data-location="${esc(p.id)}"
          ${this.pending||(use&&p.qty===0)?"disabled":""}><span>${esc(p.name)}</span><b>${esc(p.qty)}</b></button>`).join("")}
      </div>`;
    }

    draw(){
      const edit=this.editable;
      const focus=this.shadowRoot.activeElement;
      const focusedId=focus?.closest("section")?.dataset.id,op=focus?.dataset.op;
      this.list.className=edit?"edit":"read";
      this.list.setAttribute("aria-busy",String(!!this.pending));
      if(!this.rows.length){
        this.list.innerHTML="<p>No consumables to show. Check that consumable sensors are enabled.</p>";
        return;
      }
      this.list.innerHTML=`<div class="row head"><span>Item</span><span>In stock</span><span>Reorder at</span></div>`+
        this.rows.map(r=>{
          const [level,status]=r.qty==null?["unknown","Unavailable"]:r.qty===0?["out","Out of stock"]:r.low?["low","Low stock"]:["ok","OK"];
          const step=(use)=>edit?`<button class="step" data-op="${use?"use":"restock"}"
            aria-label="${use?"Use one":"Add one"} ${esc(r.name)}" title="${use?"Use one":"Add one"}"
            ${this.pending||r.qty==null||(use&&!r.qty)?"disabled":""}>${use?"−":"+"}</button>`:"";
          return `<section data-id="${esc(r.id)}"><div class="row">
            <div class="name">${esc(r.name)}<span class="status ${level}">${status}${r.unit?" · "+esc(r.unit):""}</span></div>
            <div class="controls">${step(true)}<span class="total">${r.qty??"—"}</span>${step(false)}</div>
            <div class="threshold">${esc(r.minimum)}</div>
          </div>${this.choice?.id===r.id?this.choices(r):""}</section>`;
        }).join("");
      if(focusedId&&op)this.focusStep(focusedId,op);
    }
  }

  customElements.define(tag,ConsumablesCard);
  window.customCards=window.customCards||[];
  window.customCards.push({type:tag,name:"Storage Assistant consumables",
    description:"Show supplies and reorder levels. Administrators can use or restock one unit at a time."});
})();
