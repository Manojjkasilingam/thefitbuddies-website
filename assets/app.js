
(function(){
"use strict";
var T=window.TFB||{};
// animated constellation: glowing buddies connected in the sky header
(function(){var cv=document.getElementById("constellation");if(!cv)return;
var ctx=cv.getContext("2d"),pts=[],W=0,H=0;
var still=window.matchMedia&&matchMedia("(prefers-reduced-motion: reduce)").matches;
function size(){var r=cv.parentElement.getBoundingClientRect();
 W=cv.width=Math.max(320,r.width);H=cv.height=Math.max(90,r.height);
 var n=Math.min(70,Math.round(W/22));pts=[];
 for(var i=0;i<n;i++)pts.push({x:Math.random()*W,y:Math.random()*H,
  vx:(Math.random()-.5)*.22,vy:(Math.random()-.5)*.16,
  r:Math.random()*1.7+.7,lime:Math.random()<.28});}
function draw(){ctx.clearRect(0,0,W,H);
 for(var i=0;i<pts.length;i++){var a=pts[i];
  for(var j=i+1;j<pts.length;j++){var b=pts[j],dx=a.x-b.x,dy=a.y-b.y,d=dx*dx+dy*dy;
   if(d<12100){ctx.strokeStyle="rgba(160,200,240,"+(0.20*(1-d/12100))+")";
    ctx.lineWidth=1;ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.lineTo(b.x,b.y);ctx.stroke();}}
  ctx.beginPath();ctx.arc(a.x,a.y,a.r,0,6.283);
  ctx.fillStyle=a.lime?"rgba(198,231,62,.95)":"rgba(235,244,255,.85)";
  ctx.shadowColor=a.lime?"rgba(198,231,62,.9)":"rgba(160,200,255,.8)";
  ctx.shadowBlur=a.lime?9:5;ctx.fill();ctx.shadowBlur=0;
  if(!still){a.x+=a.vx;a.y+=a.vy;
   if(a.x<0||a.x>W)a.vx*=-1;if(a.y<0||a.y>H)a.vy*=-1;}}
 if(!still)requestAnimationFrame(draw);}
size();draw();window.addEventListener("resize",function(){size();if(still)draw();});
})();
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

// ---- hybrid homepage geo-personalization (privacy-light, no cookies, no redirect)
// Order: saved choice > timezone > language region > IP geo fallback.
(function(){
 var bar=document.querySelector("[data-geo-bar]");if(!bar)return;
 var COUNTRIES={
  "bahrain":{name:"Bahrain",tz:["Asia/Bahrain"],cc:"BH"},
  "india":{name:"India",tz:["Asia/Kolkata","Asia/Calcutta"],cc:"IN"},
  "uae":{name:"UAE",tz:["Asia/Dubai"],cc:"AE"},
  "saudi-arabia":{name:"Saudi Arabia",tz:["Asia/Riyadh"],cc:"SA"},
  "kuwait":{name:"Kuwait",tz:["Asia/Kuwait"],cc:"KW"},
  "qatar":{name:"Qatar",tz:["Asia/Qatar"],cc:"QA"},
  "oman":{name:"Oman",tz:["Asia/Muscat"],cc:"OM"}};
 function fromTimezone(tz){for(var k in COUNTRIES)if(COUNTRIES[k].tz.indexOf(tz)>-1)return k;return null;}
 function fromLanguage(lang){var m=/[-_]([A-Za-z]{2})\b/.exec(lang||"");if(!m)return null;
  var cc=m[1].toUpperCase();for(var k in COUNTRIES)if(COUNTRIES[k].cc===cc)return k;return null;}
 function fromCode(cc){cc=(cc||"").toUpperCase();for(var k in COUNTRIES)if(COUNTRIES[k].cc===cc)return k;return null;}
 var label=bar.querySelector("[data-geo-label]"),sel=bar.querySelector("[data-geo-select]");
 function apply(slug){
  var c=slug?COUNTRIES[slug]:null;
  if(label)label.textContent=c?("Showing "+c.name):"Showing all countries";
  if(sel)sel.value=slug||"global";
  document.querySelectorAll("[data-geo-search]").forEach(function(f){
   f.action=c?("/gyms-in-"+slug+"/"):"/gyms-in-bahrain/";});
  document.querySelectorAll("[data-geo-cat]").forEach(function(a){
   var cat=a.getAttribute("data-geo-cat"),base=c?("/gyms-in-"+slug+"/"):"/gyms-in-bahrain/";
   a.href=cat==="all"?base:(base+"?cat="+encodeURIComponent(cat));});
  document.querySelectorAll(".country-pills a").forEach(function(a){
   a.classList.toggle("active",!!c&&a.getAttribute("href")==="/gyms-in-"+slug+"/");});
  var cards=[].slice.call(document.querySelectorAll("[data-featured-grid] [data-gym-card]"));
  var shown=0;
  cards.forEach(function(card){
   var ok=c?(card.getAttribute("data-country")===slug):(shown<12);
   // global: first 12 in DOM order (interleaved across countries)
   if(!c&&ok)shown++;
   card.classList.toggle("hidden",!ok);if(c&&ok)shown++;});
  var empty=document.querySelector("[data-geo-empty]");
  if(empty)empty.classList.toggle("hidden",!(c&&shown===0));
  if(c&&shown===0){var n=0;cards.forEach(function(card){
   var ok=n<12;if(ok)n++;card.classList.toggle("hidden",!ok);});}
  var h=document.querySelector("[data-featured-heading]");
  if(h)h.textContent=c?("Featured gyms in "+c.name):"Highlights across Bahrain, India & the GCC";
  var sub=document.querySelector("[data-featured-sub]");
  if(sub)sub.textContent=c?("Top listings near you in "+c.name+" - prices, timings and contact details up front. No invented ratings, ever.")
   :"Our most complete listings across countries - prices, timings and contact details up front. No invented ratings, ever.";
  var all=document.querySelector("[data-geo-all]");
  if(all){all.href=c?("/gyms-in-"+slug+"/"):"/gyms-in-bahrain/";
   all.textContent=c?("All "+c.name+" gyms"):"Browse gyms by country";}
  var best=document.querySelector("[data-geo-best]");
  if(best)best.classList.toggle("hidden",!!c&&slug!=="bahrain");
  var ah=document.querySelector("[data-areas-heading]");
  if(ah)ah.textContent=c?(slug==="india"?"Popular states & cities in India":("Popular areas in "+c.name)):"Popular areas";
  document.querySelectorAll("[data-areas-for]").forEach(function(el){
   el.classList.toggle("hidden",c?(el.getAttribute("data-areas-for")!==slug)
    :(el.getAttribute("data-areas-for")!=="bahrain"));});
  document.querySelectorAll("[data-hv-for]").forEach(function(el){
   el.classList.toggle("hidden",el.getAttribute("data-hv-for")!==(slug||"global"));});
  var stat=document.querySelector("[data-geo-stat]");
  if(stat&&sel){var opt=sel.options[sel.selectedIndex];
   var n=opt?opt.getAttribute("data-count"):null;
   if(n!==null){stat.querySelector("b").textContent=n;
    stat.querySelector("span").textContent=c?("gyms in "+c.name):"gyms listed";}}
  bar.setAttribute("data-geo-applied",slug||"global");
 }
 window.TFBGeo={fromTimezone:fromTimezone,fromLanguage:fromLanguage,fromCode:fromCode,apply:apply};
 if(sel)sel.addEventListener("change",function(){
  try{localStorage.setItem("tfb_country_choice",sel.value);}catch(e){}
  apply(sel.value==="global"?null:sel.value);});
 var saved=null;try{saved=localStorage.getItem("tfb_country_choice");}catch(e){}
 if(saved==="global"){apply(null);return;}
 if(saved&&COUNTRIES[saved]){apply(saved);return;}
 var tz="";try{tz=Intl.DateTimeFormat().resolvedOptions().timeZone||"";}catch(e){}
 var guess=fromTimezone(tz)||fromLanguage(navigator.language);
 if(guess){apply(guess);return;}
 apply(null);
 // IP geo fallback only when heuristics are inconclusive; result not stored.
 try{
  var ctl=("AbortController" in window)?new AbortController():null;
  var timer=ctl?setTimeout(function(){ctl.abort();},2500):null;
  fetch("https://ipapi.co/json/",ctl?{signal:ctl.signal}:{})
   .then(function(r){return r.ok?r.json():null;})
   .then(function(d){if(timer)clearTimeout(timer);
    var slug=d&&fromCode(d.country_code);if(slug)apply(slug);})
   .catch(function(){});
 }catch(e){}
})();
// listing search/filter
var search=document.querySelector("[data-filter-search]"),
    typeSel=document.querySelector("[data-filter-type]"),
    count=document.querySelector("[data-result-count]"),
    cards=[].slice.call(document.querySelectorAll("[data-search]"))
     .filter(function(c){return !c.closest("[data-featured-grid]");});
var activeCat="all",savedOnly=false;
function savedSlugs(){try{return JSON.parse(localStorage.getItem("tfb_saved")||"[]");}catch(e){return[];}}
function savedStores(){try{return JSON.parse(localStorage.getItem("tfb_saved_stores")||"[]");}catch(e){return[];}}
function applyFilter(){
 var q=search?search.value.trim().toLowerCase():"",t=typeSel?typeSel.value:"",shown=0,saved=savedSlugs();
 cards.forEach(function(c){
  var tags=(c.getAttribute("data-tags")||"").split(",");
  var ok=(!q||c.getAttribute("data-search").indexOf(q)>-1)&&
         (!t||(c.getAttribute("data-type")||"").indexOf(t)>-1)&&
         (activeCat==="all"||tags.indexOf(activeCat)>-1)&&
         (!savedOnly||saved.indexOf(c.getAttribute("data-gym-card"))>-1||savedStores().indexOf(c.getAttribute("data-store-card"))>-1);
  c.classList.toggle("hidden",!ok);if(ok)shown++;});
 var isStores=cards.length&&cards[0].hasAttribute("data-store-card");
 if(count)count.textContent=(savedOnly?(isStores?"Saved Stores: ":"Saved Gyms: "):"")+shown+" of "+cards.length+(isStores?" stores shown":" gyms shown");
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
   '<a target="_blank" rel="noopener" href="https://wa.me/'+T.whatsapp+'">'+T.whatsappDisplay+"</a> instead.";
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

// category chips, saved hearts, view toggle, URL params (search pill)
document.querySelectorAll("[data-cat]").forEach(function(b){
 b.addEventListener("click",function(){
  activeCat=b.getAttribute("data-cat");
  document.querySelectorAll("[data-cat]").forEach(function(x){x.classList.toggle("active",x===b);});
  applyFilter();});});
function paintHearts(){var saved=savedSlugs();
 document.querySelectorAll("[data-save]").forEach(function(h){
  var on=saved.indexOf(h.getAttribute("data-save"))>-1;
  h.classList.toggle("saved",on);h.setAttribute("aria-pressed",on?"true":"false");});}
document.querySelectorAll("[data-save]").forEach(function(h){
 h.addEventListener("click",function(){
  var slug=h.getAttribute("data-save"),saved=savedSlugs(),i=saved.indexOf(slug);
  if(i>-1)saved.splice(i,1);else saved.push(slug);
  try{localStorage.setItem("tfb_saved",JSON.stringify(saved));}catch(e){}
  paintHearts();if(savedOnly)applyFilter();});});
function paintStoreHearts(){var saved=savedStores();
 document.querySelectorAll("[data-save-store]").forEach(function(h){
  var on=saved.indexOf(h.getAttribute("data-save-store"))>-1;
  h.classList.toggle("saved",on);h.setAttribute("aria-pressed",on?"true":"false");});}
paintStoreHearts();
document.querySelectorAll("[data-save-store]").forEach(function(h){
 h.addEventListener("click",function(){
  var slug=h.getAttribute("data-save-store"),saved=savedStores(),i=saved.indexOf(slug);
  if(i>-1)saved.splice(i,1);else saved.push(slug);
  try{localStorage.setItem("tfb_saved_stores",JSON.stringify(saved));}catch(e){}
  paintStoreHearts();if(savedOnly)applyFilter();});});
paintHearts();
document.querySelectorAll("[data-view]").forEach(function(b){
 b.addEventListener("click",function(){
  var v=b.getAttribute("data-view");
  document.querySelectorAll("[data-view]").forEach(function(x){x.classList.toggle("active",x===b);});
  var grid=document.querySelector("[data-gym-grid]"),areas=document.querySelector("[data-area-view]");
  if(grid)grid.classList.toggle("hidden",v!=="list");
  if(areas)areas.classList.toggle("hidden",v!=="areas");});});
try{var params=new URLSearchParams(location.search);
 if(params.get("q")&&search)search.value=params.get("q");
 if(params.get("type")&&typeSel)typeSel.value=params.get("type");
 if(params.get("saved")==="1")savedOnly=true;
 var cat=params.get("cat");
 if(cat){activeCat=cat;document.querySelectorAll("[data-cat]").forEach(function(x){
  x.classList.toggle("active",x.getAttribute("data-cat")===cat);});}
 if(cards.length)applyFilter();
}catch(e){}
})();
