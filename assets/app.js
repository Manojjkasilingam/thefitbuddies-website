
(function(){
"use strict";
var T=window.TFB||{};
function sbHeaders(token){var h={"apikey":T.supabaseKey,"Authorization":"Bearer "+(token||T.supabaseKey),
"Content-Type":"application/json"};return h;}
window.TFBApi={
 headers:sbHeaders,
 rest:function(path,opts){opts=opts||{};opts.headers=Object.assign(sbHeaders(opts.token),opts.headers||{});
  delete opts.token;return fetch(T.supabaseUrl+"/rest/v1/"+path,opts);},
 session:function(){try{return JSON.parse(localStorage.getItem("tfb_session")||"null");}catch(e){return null;}},
 setSession:function(s){if(s)localStorage.setItem("tfb_session",JSON.stringify(s));
  else localStorage.removeItem("tfb_session");}
};
// mobile nav
var toggle=document.querySelector("[data-nav-toggle]"),nav=document.querySelector("[data-nav]");
if(toggle&&nav)toggle.addEventListener("click",function(){nav.classList.toggle("open");});
// listing search/filter
var search=document.querySelector("[data-filter-search]"),
    typeSel=document.querySelector("[data-filter-type]"),
    count=document.querySelector("[data-result-count]"),
    cards=[].slice.call(document.querySelectorAll("[data-search]"));
function applyFilter(){
 var q=search?search.value.trim().toLowerCase():"",t=typeSel?typeSel.value:"",shown=0;
 cards.forEach(function(c){
  var ok=(!q||c.getAttribute("data-search").indexOf(q)>-1)&&
         (!t||(c.getAttribute("data-type")||"").indexOf(t)>-1);
  c.classList.toggle("hidden",!ok);if(ok)shown++;});
 if(count)count.textContent=shown+" of "+cards.length+" shown";
}
if(cards.length){if(search)search.addEventListener("input",applyFilter);
 if(typeSel)typeSel.addEventListener("change",applyFilter);applyFilter();}
// enquiry forms -> Supabase enquiries table, WhatsApp fallback message
document.querySelectorAll("[data-enquiry-form]").forEach(function(form){
 form.addEventListener("submit",function(ev){
  ev.preventDefault();
  var status=form.querySelector("[data-form-status]"),fd=new FormData(form);
  var payload={name:fd.get("name"),phone:fd.get("phone"),email:fd.get("email")||null,
   message:fd.get("message")||"",gym_slug:form.getAttribute("data-gym-slug")||null,
   source_page:location.pathname,status:"new"};
  if(status){status.textContent="Sending...";status.className="form-status";}
  TFBApi.rest("enquiries",{method:"POST",headers:{"Prefer":"return=minimal"},
   body:JSON.stringify(payload)})
  .then(function(r){if(!r.ok)throw new Error("HTTP "+r.status);
   if(status){status.textContent="Thanks! Your enquiry is in - we will get back to you shortly.";
    status.className="form-status ok";}form.reset();})
  .catch(function(){if(status){status.innerHTML="Could not send just now. Please WhatsApp us at "+
   '<a href="https://wa.me/'+T.whatsapp+'">'+T.whatsappDisplay+"</a> instead.";
   status.className="form-status err";}});
 });
});
// Live refresh from Supabase so owner edits show without a rebuild.
// Detail page: [data-gym-detail="<slug>"] with [data-live="field"] nodes.
var detail=document.querySelector("[data-gym-detail]");
if(detail){
 var slug=detail.getAttribute("data-gym-detail");
 TFBApi.rest("gyms?slug=eq."+encodeURIComponent(slug)+"&select=*")
 .then(function(r){return r.ok?r.json():[];})
 .then(function(rows){if(!rows||!rows[0])return;var g=rows[0];
  document.querySelectorAll("[data-live]").forEach(function(el){
   var f=el.getAttribute("data-live"),v=g[f];
   if(v===null||v===undefined||v==="")return;
   if(f==="price_indication"&&typeof v==="string")el.textContent=v;
   else if(typeof v==="string")el.textContent=v;});
  var note=document.querySelector("[data-live-note]");
  if(note)note.textContent="Listing refreshed live from TheFitBuddies database.";
 }).catch(function(){});
}
// Listing pages: refresh prices/phones on matching cards + append new gyms.
var listing=document.querySelector("[data-gym-listing]");
if(listing&&cards.length){
 var country=listing.getAttribute("data-gym-listing");
 var q=country?"gyms?country=eq."+encodeURIComponent(country)+"&select=slug,name,area,city,country,type,price_indication,whatsapp&limit=500"
              :"gyms?select=slug,name,area,city,country,type,price_indication,whatsapp&limit=500";
 TFBApi.rest(q).then(function(r){return r.ok?r.json():[];}).then(function(rows){
  if(!rows||!rows.length)return;
  var known={};cards.forEach(function(c){known[c.getAttribute("data-gym-card")]=c;});
  var grid=document.querySelector("[data-gym-grid]");
  rows.forEach(function(g){
   var card=known[g.slug];
   if(card&&g.price_indication){var p=card.querySelector(".card-price");
    if(p){p.textContent=g.price_indication;p.classList.remove("ask");}}
   else if(!card&&grid){
    var cs=(g.country||"").toLowerCase().replace(/[^a-z0-9]+/g,"-");
    var art=document.createElement("article");art.className="card gym-card";
    art.setAttribute("data-search",(g.name+" "+(g.area||"")+" "+(g.city||"")).toLowerCase());
    art.setAttribute("data-type",(g.type||"").toLowerCase());
    art.setAttribute("data-gym-card",g.slug);
    art.innerHTML='<div class="card-body"><h3><a href="/gyms-in-'+cs+"/"+g.slug+'/">'+
     g.name.replace(/</g,"&lt;")+'</a></h3><p class="card-place">'+
     ((g.area||g.city||"")+" · "+(g.country||"")).replace(/</g,"&lt;")+
     '</p><p class="card-price">'+(g.price_indication||"Price on request - ask on WhatsApp")
     .replace(/</g,"&lt;")+'</p><p class="card-meta">New listing</p></div>';
    grid.appendChild(art);cards.push(art);}
  });
  applyFilter();
 }).catch(function(){});
}
})();
