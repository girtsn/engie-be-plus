/* Versioned managed sidebar loader, following House Climate Monitor. */
class EngieLoader extends HTMLElement {
 constructor(){super();this.attachShadow({mode:'open'});this.shadowRoot.innerHTML='<div id="status" style="padding:12px;color:var(--secondary-text-color)"></div><button id="retry" hidden>Retry</button><div id="mount"></div>';this.shadowRoot.querySelector('#retry').onclick=()=>this.load();}
 set hass(v){this._hass=v;if(this.active)this.active.hass=v;}
 set panel(v){this._panel=v;if(this.isConnected)this.load();}
 set narrow(v){if(this.active)this.active.narrow=v;}
 connectedCallback(){this.load();}
 async load(){if(this.busy||!this.isConnected)return;this.busy=true;const s=this.shadowRoot.querySelector('#status'),r=this.shadowRoot.querySelector('#retry');
 try{const v=this._panel?.config?.integration_version||'0.4.0';if(!/^\d+\.\d+\.\d+$/.test(v))throw Error('version');if(this.version===v&&this.active)return;
 s.textContent='Loading ENGIE BE Plus…';r.hidden=true;const tag='engie-be-plus-panel-v'+v.replace(/\./g,'-');
 if(!customElements.get(tag))await import('/engie_be_plus/assets/'+v+'/managed-panel.js?v='+v);
 const el=document.createElement(tag);el.hass=this._hass;this.shadowRoot.querySelector('#mount').replaceChildren(el);this.active=el;this.version=v;s.textContent='';
 }catch(e){s.textContent='Could not load ENGIE BE Plus. Retry or refresh the browser.';r.hidden=false;}finally{this.busy=false;}}
}
if(!customElements.get('engie-be-plus-loader'))customElements.define('engie-be-plus-loader',EngieLoader);
