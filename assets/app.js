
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
if(toggle&&nav)toggle.addEventListener("click",function(){var open=nav.classList.toggle("open");toggle.setAttribute("aria-expanded",open?"true":"false");});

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
  if(h)h.textContent=c?("Featured gyms in "+c.name):"Highlights across the GCC & India";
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
 // Arrived via an area suggestion with no listed gyms there yet:
 // say so honestly and show nearby gyms instead of an empty page.
 if(q&&shown===0&&cards.length&&window.__tfbInitialQ&&
    q===window.__tfbInitialQ.toLowerCase()){
  cards.forEach(function(c){c.classList.remove("hidden");});
  if(count)count.textContent='No gyms listed in "'+window.__tfbInitialQ+
   '" yet - showing all '+cards.length+' gyms listed on this page. Own a gym there? List it free.';
  return;
 }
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
  .catch(function(){if(status){status.innerHTML="Could not send just now. Please try again, or "+
   '<a href="/contact/">use the contact form</a>.';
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
  if(note)note.textContent="";
 }).catch(function(){});
}
// Listing pages: refresh prices/phones on matching cards + append new gyms.
var listing=document.querySelector("[data-gym-listing]");
if(listing&&cards.length){
 var country=listing.getAttribute("data-gym-listing");
 var place=listing.getAttribute("data-gym-listing-place")||country;
 function shortPrice(t){if(!t)return "Price on request - ask the gym";
  var m=String(t).match(/(\u20B9|INR|Rs\.?|BHD|BD|AED|SAR)\s*([0-9][0-9,]*)/i);
  if(!m)return "Price on request - ask the gym";
  var cur=/INR|Rs|\u20B9/i.test(m[1])?"\u20B9":m[1].toUpperCase();
  var per=/month|monthly|\/mo\b/i.test(t)?"/month":(/year|annual|12\s*months/i.test(t)?"/year":"");
  return cur+(cur==="\u20B9"?"":" ")+m[2]+per+" - as listed, confirm";}
 var q=country?"gyms?country=eq."+encodeURIComponent(country)+"&select=slug,name,area,city,state,country,type,price_indication,whatsapp&limit=500"
              :"gyms?select=slug,name,area,city,state,country,type,price_indication,whatsapp&limit=500";
 TFBApi.rest(q).then(function(r){return r.ok?r.json():[];}).then(function(rows){
  if(!rows||!rows.length)return;
  var known={};cards.forEach(function(c){known[c.getAttribute("data-gym-card")]=c;});
  var grid=document.querySelector("[data-gym-grid]");
  rows.forEach(function(g){
   var card=known[g.slug];
   if(card&&g.price_indication){var p=card.querySelector(".card-price");
    if(p){p.textContent=shortPrice(g.price_indication);p.classList.remove("ask");}}
   else if(!card&&grid&&(place===country||g.area===place||g.city===place||g.state===place)){
    var cs=(g.country||"").toLowerCase().replace(/[^a-z0-9]+/g,"-");
    var art=document.createElement("article");art.className="card gym-card";
    art.setAttribute("data-search",(g.name+" "+(g.area||"")+" "+(g.city||"")).toLowerCase());
    art.setAttribute("data-type",(g.type||"").toLowerCase());
    art.setAttribute("data-gym-card",g.slug);
    art.innerHTML='<div class="card-body"><h3><a href="/gyms-in-'+cs+"/"+g.slug+'/">'+
     g.name.replace(/</g,"&lt;")+'</a></h3><p class="card-place">'+
     ((g.area||g.city||"")+" · "+(g.country||"")).replace(/</g,"&lt;")+
     '</p><p class="card-price">'+shortPrice(g.price_indication)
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
 if(params.get("q")&&search){search.value=params.get("q");
  window.__tfbInitialQ=params.get("q");}
 if(params.get("type")&&typeSel)typeSel.value=params.get("type");
 if(params.get("saved")==="1")savedOnly=true;
 var cat=params.get("cat");
 if(cat){activeCat=cat;document.querySelectorAll("[data-cat]").forEach(function(x){
  x.classList.toggle("active",x.getAttribute("data-cat")===cat);});}
 if(cards.length)applyFilter();
}catch(e){}

// ---- Google-style autocomplete: every search area, sitewide -------------
// Where: cities/areas/states/countries/gyms/stores from the embedded
// listings index (/assets/search-index.json, same-origin, lazy-loaded).
// Fuzzy spelling tolerance + aliases (Bangaluru, Kovai, Manamma, Jufair).
// Suggestions scope to the page/geo country first, global fallback after.
// Type: category suggestions. Explore button submits the search.
var AC_COUNTRIES={bahrain:"Bahrain",india:"India",uae:"UAE",
 "saudi-arabia":"Saudi Arabia",kuwait:"Kuwait",qatar:"Qatar",oman:"Oman"};
var AC_CATS=[
 {l:"All gyms",s:"Every type",k:"Type",type:"",cat:"",a:["any","all types"]},
 {l:"Ladies Only",s:"Women-only gyms and ladies sections",k:"Type",type:"ladies",cat:"ladies",a:["ladies","women","woman","female","girls"]},
 {l:"24/7",s:"Open round the clock",k:"Type",type:"",cat:"24/7",a:["24x7","24 hours","round the clock","all night","open late","always open"]},
 {l:"Pool",s:"Swimming pool",k:"Type",type:"",cat:"pool",a:["swimming","swim"]},
 {l:"Classes",s:"Group classes - Zumba, yoga, HIIT",k:"Type",type:"",cat:"classes",a:["group","zumba","yoga","hiit","aerobics","crossfit"]},
 {l:"Personal Training",s:"1-to-1 coaching",k:"Type",type:"",cat:"personal training",a:["pt","personal trainer","trainer","coach","coaching"]},
 {l:"Budget",s:"Lower-priced options",k:"Type",type:"",cat:"budget",a:["cheap","affordable","low price","value","offer"]},
 {l:"Premium",s:"Luxury clubs",k:"Type",type:"",cat:"premium",a:["luxury","high end","five star","5 star"]},
 {l:"Mixed",s:"Men and women together",k:"Type",type:"mixed",cat:"",a:["coed","co-ed","unisex","mixed"]},
 {l:"Men Only",s:"Gents only",k:"Type",type:"men",cat:"",a:["men","gents","male","boys"]}];
function acNorm(s){return String(s||"").toLowerCase().replace(/&/g," and ")
 .replace(/['’]/g,"").replace(/[^a-z0-9]+/g," ").trim().replace(/\s+/g," ");}
function acFuzzy(s){return acNorm(s).replace(/ph/g,"f").replace(/ck/g,"k")
 .replace(/(.)\1+/g,"$1").replace(/z/g,"s");}
function acLev(a,b){if(Math.abs(a.length-b.length)>3)return 99;
 var prev=[],i,j;for(j=0;j<=b.length;j++)prev[j]=j;
 for(i=1;i<=a.length;i++){var cur=[i];
  for(j=1;j<=b.length;j++)cur[j]=Math.min(prev[j]+1,cur[j-1]+1,
   prev[j-1]+(a[i-1]===b[j-1]?0:1));
  prev=cur;}
 return prev[b.length];}
function acScore(q,entry){
 var nq=acNorm(q);if(!nq)return 0;
 var fq=acFuzzy(q),best=0;
 var cands=[entry.l].concat(entry.a||[]);
 var nqFlat=nq.replace(/ /g,"");
 for(var i=0;i<cands.length;i++){
  var c=acNorm(cands[i]),fc=acFuzzy(cands[i]),sc=0;
  var cFlat=c.replace(/ /g,"");
  if(c===nq||cFlat===nqFlat)sc=(i===0?100:98);
  else if(fc===fq&&fq.length>=3)sc=96;
  else if(c.indexOf(nq)===0||cFlat.indexOf(nqFlat)===0)
   sc=92-Math.min(6,c.length-nq.length);
  else if((" "+c).indexOf(" "+nq)>-1)sc=86;
  else if(i===0&&nq.length>=3&&c.indexOf(nq)>-1)sc=78;
  else{
   var words=c.split(" "),fwords=fc.split(" ");
   for(var w=0;w<words.length;w++){
    var d=acLev(fq,fwords[w]);
    var maxd=fwords[w].length>=10?3:(fwords[w].length>=8?2:1);
    if(fq.length>=4&&d<=maxd)sc=Math.max(sc,92-d*8);
    if(fwords[w].indexOf(fq)===0&&fq.length>=3)sc=Math.max(sc,88);
   }
   if(nq.indexOf(" ")>-1){var d2=acLev(fq,fc);
    if(d2<=3)sc=Math.max(sc,94-d2*7);}
  }
  if(sc>best)best=sc;
 }
 return best;
}
function acSuggest(index,q,scope,limit){
 var out=[];
 for(var i=0;i<index.length;i++){var e=index[i],sc=acScore(q,e);
  if(sc<62||(acNorm(q).length<2&&sc<84))continue;
  var rank=sc+(scope&&e.c===scope&&sc<98?9:0)
   +(e.k==="Country"||e.k==="City"||e.k==="State"?3:e.k==="Area"?2:0)
   +Math.min(4,(e.p||0)/25);
  out.push({e:e,score:sc,rank:rank});}
 out.sort(function(x,y){return y.rank-x.rank||(y.e.p||0)-(x.e.p||0);});
 return out.slice(0,limit||8);
}
var acIndex=null,acIndexPromise=null;
function acLoadIndex(){
 if(acIndex)return Promise.resolve(acIndex);
 if(!acIndexPromise)acIndexPromise=fetch("/assets/search-index.json")
  .then(function(r){return r.ok?r.json():[];})
  .then(function(d){acIndex=d||[];return acIndex;})
  .catch(function(){acIndex=[];return acIndex;});
 return acIndexPromise;
}
function acScope(){
 var bar=document.querySelector("[data-geo-bar]");
 if(bar){var applied=bar.getAttribute("data-geo-applied");
  if(applied&&applied!=="global")return applied;
  if(applied==="global")return null;}
 var m=/^\/gyms-in-(bahrain|india|uae|saudi-arabia|kuwait|qatar|oman)\//.exec(location.pathname);
 if(m)return m[1];
 var listing=document.querySelector("[data-gym-listing]");
 if(listing){var name=(listing.getAttribute("data-gym-listing")||"").toLowerCase();
  for(var slug in AC_COUNTRIES)if(AC_COUNTRIES[slug].toLowerCase()===name)return slug;}
 if(acIndex){for(var i=0;i<acIndex.length;i++)
  if(acIndex[i].u===location.pathname)return acIndex[i].c;}
 try{var saved=localStorage.getItem("tfb_country_choice");
  if(saved&&AC_COUNTRIES[saved])return saved;}catch(e){}
 return null;
}
function acRecent(){try{return JSON.parse(localStorage.getItem("tfb_recent_searches")||"[]");}
 catch(e){return[];}}
function acSaveRecent(e){
 try{var list=acRecent().filter(function(r){return r.u!==e.u||r.l!==e.l;});
  list.unshift({l:e.l,s:e.s,u:e.u,k:e.k,c:e.c});
  localStorage.setItem("tfb_recent_searches",JSON.stringify(list.slice(0,6)));
 }catch(err){}
}
function acDefaults(scope){
 var items=[],recent=acRecent();
 recent.slice(0,3).forEach(function(r){items.push({e:r,group:"Recent"});});
 if(acIndex){
  var places=acIndex.filter(function(e){
   return e.k==="City"||e.k==="Area"||e.k==="State"||
    (e.k==="Country"&&!scope);});
  var scoped=scope?places.filter(function(e){return e.c===scope;}):[];
  var pool=(scoped.length>=4?scoped:places).slice()
   .sort(function(a,b){return (b.p||0)-(a.p||0);});
  var seen={};items.forEach(function(it){seen[it.e.u]=1;});
  var group=scope?("Popular in "+AC_COUNTRIES[scope]):"Popular places";
  for(var i=0;i<pool.length&&items.length<8;i++)
   if(!seen[pool[i].u])items.push({e:pool[i],group:group});
 }
 return items;
}
function acEsc(s){return String(s==null?"":s).replace(/[&<>"']/g,function(c){
 return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c];});}
var AC_ICONS={
 pin:'<svg aria-hidden="true" focusable="false" viewBox="0 0 24 24"><path d="M12 21s-7-5.6-7-11a7 7 0 0 1 14 0c0 5.4-7 11-7 11z"/><circle cx="12" cy="10" r="2.8"/></svg>',
 gym:'<svg aria-hidden="true" focusable="false" viewBox="0 0 24 24"><path d="M6.5 6.5v11M3.5 9v6M17.5 6.5v11M20.5 9v6M6.5 12h11"/></svg>',
 store:'<svg aria-hidden="true" focusable="false" viewBox="0 0 24 24"><path d="M5 8h14l-1.2 12H6.2L5 8z"/><path d="M9 8V6a3 3 0 0 1 6 0v2"/></svg>',
 type:'<svg aria-hidden="true" focusable="false" viewBox="0 0 24 24"><path d="M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z"/></svg>',
 clock:'<svg aria-hidden="true" focusable="false" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/></svg>'};
function acIcon(e,group){
 if(group==="Recent")return AC_ICONS.clock;
 if(e.k==="Gym")return AC_ICONS.gym;
 if(e.k==="Store")return AC_ICONS.store;
 if(e.k==="Type")return AC_ICONS.type;
 return AC_ICONS.pin;
}
var acUid=0;
function acAttach(input,opts){
 // opts: {container, getItems(q)->Promise<[{e,group}]>, onSelect(e), onEnter()}
 var box=document.createElement("div");box.className="ac-box hidden";
 box.id="ac-box-"+(++acUid);box.setAttribute("role","listbox");
 document.body.appendChild(box);
 input.setAttribute("role","combobox");input.setAttribute("aria-expanded","false");
 input.setAttribute("aria-controls",box.id);
 input.setAttribute("aria-autocomplete","list");
 input.setAttribute("autocomplete","off");
 var items=[],active=-1,open=false,seq=0;
 function place(){
  var r=(opts.container||input).getBoundingClientRect();
  var w=Math.min(Math.max(r.width,300),window.innerWidth-16);
  box.style.width=w+"px";
  box.style.left=Math.max(8,Math.min(r.left,window.innerWidth-w-8))+"px";
  var below=window.innerHeight-r.bottom;
  if(below<260&&r.top>below){box.style.top="auto";
   box.style.bottom=(window.innerHeight-r.top+8)+"px";}
  else{box.style.bottom="auto";box.style.top=(r.bottom+8)+"px";}
 }
 function render(){
  if(!items.length){
   box.innerHTML='<div class="ac-empty">No matches yet - try a city, area or gym name.</div>';
  }else{
   var q=input.value.trim(),html="",lastGroup=null;
   items.forEach(function(it,i){
    if(it.group&&it.group!==lastGroup){
     html+='<div class="ac-head">'+acEsc(it.group)+"</div>";lastGroup=it.group;}
    var label=acEsc(it.e.l);
    if(q.length>=2){var pos=it.e.l.toLowerCase().indexOf(q.toLowerCase());
     if(pos>-1)label=acEsc(it.e.l.slice(0,pos))+"<mark>"+
      acEsc(it.e.l.slice(pos,pos+q.length))+"</mark>"+
      acEsc(it.e.l.slice(pos+q.length));}
    html+='<div class="ac-item'+(i===active?" active":"")+'" role="option" id="'+
     box.id+"-"+i+'" aria-selected="'+(i===active)+'" data-ac-i="'+i+'">'+
     '<span class="ac-ico">'+acIcon(it.e,it.group)+"</span>"+
     '<span class="ac-main"><span class="ac-label">'+label+"</span>"+
     '<span class="ac-sub">'+acEsc(it.e.s||"")+"</span></span>"+
     '<span class="ac-kind">'+acEsc(it.e.k||"")+"</span></div>";
   });
   box.innerHTML=html;
  }
  box.classList.remove("hidden");open=true;place();
  input.setAttribute("aria-expanded","true");
  if(active>-1)input.setAttribute("aria-activedescendant",box.id+"-"+active);
  else input.removeAttribute("aria-activedescendant");
  var act=box.querySelector(".ac-item.active");
  if(act)act.scrollIntoView({block:"nearest"});
 }
 function close(){box.classList.add("hidden");open=false;active=-1;
  input.setAttribute("aria-expanded","false");
  input.removeAttribute("aria-activedescendant");}
 function refresh(){
  var my=++seq;
  opts.getItems(input.value).then(function(list){
   if(my!==seq||document.activeElement!==input)return;
   items=list||[];active=-1;render();});
 }
 function choose(i){
  if(i<0||i>=items.length)return false;
  var e=items[i].e;close();opts.onSelect(e);return true;
 }
 input.addEventListener("focus",refresh);
 input.addEventListener("input",function(){
  if(opts.onInput)opts.onInput(input.value);refresh();});
 input.addEventListener("keydown",function(ev){
  if(ev.key==="ArrowDown"||ev.key==="ArrowUp"){
   ev.preventDefault();
   if(!open){refresh();return;}
   active=ev.key==="ArrowDown"
    ?Math.min(items.length-1,active+1):Math.max(-1,active-1);
   render();
  }else if(ev.key==="Enter"){
   if(open&&active>-1){ev.preventDefault();choose(active);}
   else if(opts.onEnter){if(opts.onEnter()===false)ev.preventDefault();close();}
   else close();
  }else if(ev.key==="Escape"){close();}
  else if(ev.key==="Tab"){close();}
 });
 box.addEventListener("mousedown",function(ev){
  var el=ev.target.closest?ev.target.closest("[data-ac-i]"):null;
  if(el){ev.preventDefault();choose(parseInt(el.getAttribute("data-ac-i"),10));}});
 box.addEventListener("mouseover",function(ev){
  var el=ev.target.closest?ev.target.closest("[data-ac-i]"):null;
  if(el){var i=parseInt(el.getAttribute("data-ac-i"),10);
   if(i!==active){active=i;render();}}});
 document.addEventListener("click",function(ev){
  if(open&&ev.target!==input&&!box.contains(ev.target))close();});
 window.addEventListener("scroll",function(){if(open)place();},true);
 window.addEventListener("resize",function(){if(open)place();});
 return {close:close,refresh:refresh};
}
function acWhereItems(q){
 return acLoadIndex().then(function(index){
  var scope=acScope();
  if(!q.trim())return acDefaults(scope);
  var hits=acSuggest(index,q,scope,8);
  return hits.map(function(h){
   var group=null;
   if(scope)group=(h.e.c===scope)
    ?("In "+AC_COUNTRIES[scope]):"Elsewhere";
   return {e:h.e,group:group,score:h.score};});
 });
}
function acGo(e,form){
 acSaveRecent(e);
 var url=e.u;
 if(form&&(e.k==="City"||e.k==="Area"||e.k==="State"||e.k==="Country")){
  var type=form.querySelector('input[name="type"]'),
      cat=form.querySelector('input[name="cat"]'),params=[];
  if(type&&type.value)params.push("type="+encodeURIComponent(type.value));
  if(cat&&cat.value)params.push("cat="+encodeURIComponent(cat.value));
  if(params.length)url+=(url.indexOf("?")>-1?"&":"?")+params.join("&");
 }
 location.href=url;
}
function acResolveType(form){
 var text=form.querySelector("[data-ac-type]"),
     type=form.querySelector('input[name="type"]'),
     cat=form.querySelector('input[name="cat"]');
 if(!text||!type||!cat)return;
 var q=text.value.trim();
 if(!q){type.value="";cat.value="";return;}
 var hits=acSuggest(AC_CATS,q,null,1);
 if(hits.length&&hits[0].score>=70){
  type.value=hits[0].e.type||"";cat.value=hits[0].e.cat||"";
  text.value=hits[0].e.l==="All gyms"?"":hits[0].e.l;
 }
}
// search pills (header on every page + homepage hero)
document.querySelectorAll("form.search-pill").forEach(function(form){
 var where=form.querySelector('input[name="q"]');
 var typeSel=form.querySelector('select[name="type"]');
 var catSel=form.querySelector('select[name="cat"]');
 if(!where)return;
 // Type select + Explore select become one Type autocomplete;
 // hidden fields keep the ?type=&cat= contract listing pages read.
 if(typeSel&&catSel){
  var seg=typeSel.closest(".sp-seg");
  var typeInput=document.createElement("input");
  typeInput.type="search";typeInput.placeholder="Any type";
  typeInput.setAttribute("aria-label","Type");
  typeInput.setAttribute("data-ac-type","1");
  typeInput.name="type_query";
  typeInput.setAttribute("toolparamdescription","Gym type or category, for example ladies only, 24/7, pool or premium");
  var hidType=document.createElement("input");
  hidType.type="hidden";hidType.name="type";
  var hidCat=document.createElement("input");
  hidCat.type="hidden";hidCat.name="cat";
  seg.replaceChild(typeInput,typeSel);
  form.appendChild(hidType);form.appendChild(hidCat);
  var catSeg=catSel.closest(".sp-seg");
  if(catSeg)catSeg.remove();
  acAttach(typeInput,{container:form,
   getItems:function(q){
    var list=q.trim()?acSuggest(AC_CATS,q,null,8).map(function(h){return {e:h.e};})
     :AC_CATS.map(function(c){return {e:c};});
    return Promise.resolve(list);},
   onInput:function(){hidType.value="";hidCat.value="";},
   onSelect:function(e){
    hidType.value=e.type||"";hidCat.value=e.cat||"";
    typeInput.value=e.l==="All gyms"?"":e.l;
    where.focus();}});
 }
 var btn=form.querySelector(".sp-btn");
 if(btn){var span=btn.querySelector("span");
  if(span)span.textContent="Explore";
  btn.setAttribute("aria-label","Explore gyms");
  btn.title="Explore gyms";}
 where.placeholder="City, area or gym";
 acAttach(where,{container:form,getItems:acWhereItems,
  onSelect:function(e){acResolveType(form);acGo(e,form);}});
 form.addEventListener("submit",function(ev){
  acResolveType(form);
  var q=where.value.trim(),scope=acScope();
  if(scope&&!form.hasAttribute("data-geo-search"))
   form.action="/gyms-in-"+scope+"/";
  if(!q||!acIndex)return; // plain submit: scope country page + filters
  var hits=acSuggest(acIndex,q,scope,8);
  if(hits.length&&hits[0].score>=80){
   var top=hits[0],tied=hits.filter(function(h){
    return h.score>=top.score-2&&h.e.k==="Gym";});
   // one clear place/gym match: go straight there (spelling corrected).
   // several same-name gyms: fall through to the filtered list instead.
   if(top.e.k!=="Gym"||tied.length<=1){
    ev.preventDefault();acGo(top.e,form);return;}
  }
 });
});
// directory / country / city / area / stores search bars
document.querySelectorAll("[data-filter-search]").forEach(function(input){
 var wrap=document.createElement("span");wrap.className="ac-wrap";
 input.parentNode.insertBefore(wrap,input);wrap.appendChild(input);
 acAttach(input,{container:wrap,getItems:acWhereItems,
  onSelect:function(e){
   if(e.u.split("?")[0]===location.pathname&&e.k==="Store"){
    input.value=e.l;
    input.dispatchEvent(new Event("input",{bubbles:true}));
    acSaveRecent(e);return;
   }
   acGo(e,null);}});
});
document.querySelectorAll("[data-pills-more]").forEach(function(btn){
 btn.addEventListener("click",function(){
  var nav=btn.closest(".country-pills"),open=nav.classList.toggle("expanded");
  btn.textContent=open?"Less":"More";
  btn.setAttribute("aria-expanded",open?"true":"false");});});

// ---- Level 1 smart FAQ assistant (rule-based, site data only) ----
(function(){
 var root=document.querySelector("[data-assist]");if(!root)return;
 var btn=root.querySelector("[data-assist-open]"),panel=root.querySelector(".tfb-assist-panel"),
     closeBtn=root.querySelector("[data-assist-close]"),log=root.querySelector("[data-assist-log]"),
     form=root.querySelector("[data-assist-form]"),input=root.querySelector("#tfb-assist-input"),greeted=false;
 var COUNTRIES=[["bahrain","Bahrain"],["uae","UAE"],["saudi-arabia","Saudi Arabia"],["india","India"],["kuwait","Kuwait"],["qatar","Qatar"],["oman","Oman"]];
 var LADIES={"bahrain":1,"india":1,"saudi-arabia":1,"uae":1,"kuwait":1,"qatar":1};
 var ALIAS={"saudi":"saudi-arabia","ksa":"saudi-arabia","emirates":"uae","dubai":"uae","abu dhabi":"uae","sharjah":"uae","manama":"bahrain","riyadh":"saudi-arabia","jeddah":"saudi-arabia","doha":"qatar","muscat":"oman","kuwait city":"kuwait","bangalore":"india","bengaluru":"india","mumbai":"india","chennai":"india","hyderabad":"india","pune":"india","delhi":"india","kochi":"india","coimbatore":"india","madras":"india","kovai":"india"};
 function esc(t){return String(t).replace(/[&<>"']/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c];});}
 function add(text,who,links){
  var d=document.createElement("div");d.className="tfb-assist-msg "+who;
  d.innerHTML=esc(text).replace(/\n/g,"<br>");
  if(links&&links.length){var w=document.createElement("div");w.className="tfb-assist-links";
   links.forEach(function(l){var a=document.createElement("a");a.href=l[1];a.textContent=l[0];w.appendChild(a);});
   d.appendChild(w);}
  log.appendChild(d);log.scrollTop=log.scrollHeight;return d;}
 function countryOf(q){
  for(var k in ALIAS)if(q.indexOf(k)>-1)return ALIAS[k];
  for(var i=0;i<COUNTRIES.length;i++)if(q.indexOf(COUNTRIES[i][1].toLowerCase())>-1||q.indexOf(COUNTRIES[i][0])>-1)return COUNTRIES[i][0];
  try{var saved=localStorage.getItem("tfb_country_choice");if(saved&&saved!=="global")return saved;}catch(e){}
  return null;}
 function countryName(slug){for(var i=0;i<COUNTRIES.length;i++)if(COUNTRIES[i][0]===slug)return COUNTRIES[i][1];return "";}
 var CITIES={"dubai":["Dubai","uae"],"abu dhabi":["Abu Dhabi","uae"],"sharjah":["Sharjah","uae"],"manama":["Manama","bahrain"],"riyadh":["Riyadh","saudi-arabia"],"jeddah":["Jeddah","saudi-arabia"],"doha":["Doha","qatar"],"muscat":["Muscat","oman"],"kuwait city":["Kuwait City","kuwait"],"bangalore":["Bangalore","india"],"bengaluru":["Bangalore","india"],"mumbai":["Mumbai","india"],"chennai":["Chennai","india"],"hyderabad":["Hyderabad","india"],"pune":["Pune","india"],"delhi":["Delhi","india"],"kochi":["Kochi","india"],"coimbatore":["Coimbatore","india"]};
 var LADIES_CITY={"dubai":1,"doha":1,"riyadh":1,"jeddah":1,"chennai":1};
 function cityOf(q){for(var k in CITIES)if(q.indexOf(k)>-1)return {slug:k.replace(/ /g,"-"),name:CITIES[k][0],country:CITIES[k][1]};return null;}
 function setChips(list){
  var box=root.querySelector("[data-assist-chips]");if(!box)return;box.innerHTML="";
  (list||[]).forEach(function(t){var b=document.createElement("button");b.type="button";b.textContent=t;b.setAttribute("data-assist-chip",t);
   b.addEventListener("click",function(){ask(t);});box.appendChild(b);});}
 function searchLinks(q,scope){
  if(!window.TFBSearch||!window.TFBSearch.loadIndex)return Promise.resolve([]);
  return window.TFBSearch.loadIndex().then(function(index){
   var hits=window.TFBSearch.suggest(index,q,null,12);
   if(scope)hits=hits.filter(function(h){var hay=((h.e.l||"")+" "+(h.e.s||"")+" "+(h.e.u||"")).toLowerCase();return scope.some(function(w){return hay.indexOf(w)>-1;});});
   return hits.slice(0,4).map(function(h){return [h.e.l+" - "+(h.e.s||h.e.k),h.e.u];});
  }).catch(function(){return[];});}
 function answer(raw){
  var q=" "+String(raw||"").toLowerCase().trim()+" ";
  var city=cityOf(q), slug=city?city.country:countryOf(q), name=slug?countryName(slug):"";
  var place=city?city.name:name, scope=city?[city.name.toLowerCase(),name.toLowerCase()]:(slug?[name.toLowerCase(),slug]:null);
  // Strict scoping: answer ONLY the topic asked, only the place asked.
  if(/claim|own a gym|gym owner/.test(q)){
   setChips(["Claim my gym","List my gym"]);
   return Promise.resolve(add("Claim your gym listing free to update prices, timings and photos. We verify owners before giving access.","bot",[["Claim your gym","/claim-your-gym/"]]));}
  if(/list my gym|list your gym|list a gym|add my gym|add a gym/.test(q)){
   setChips(["List my gym","Claim my gym"]);
   return Promise.resolve(add("List your gym free on TheFitBuddies.","bot",[["List your gym free","/list-your-gym/"]]));}
  if(/supplement|deal|ecommerce|buy whey|buy creatine|whey price|creatine price|shop/.test(q)){
   setChips(["Supplement deals"]);
   return Promise.resolve(add("Supplement deals are live for India in Ecommerce, with affiliate disclosure - price is the same for you.","bot",[["Ecommerce deals","/ecommerce/"]]));}
  if(/protein calculator|protein intake|how much protein/.test(q)){
   setChips(["Protein calculator"]);
   return Promise.resolve(add("Use our free protein calculator for a daily target. General fitness estimate, not medical advice.","bot",[["Protein calculator","/protein-intake-calculator/"]]));}
  if(/ladies|women|female|girls/.test(q)){
   if(city&&LADIES_CITY[city.slug]){setChips(["Ladies gyms in "+city.name,"Gym prices in "+name]);
    return Promise.resolve(add("Ladies-only gyms and gyms with ladies sections in "+city.name+" are here. Confirm ladies timings with the gym before visiting.","bot",[["Ladies gyms in "+city.name,"/ladies-gyms-in-"+city.slug+"/"]]));}
   if(slug&&LADIES[slug]){setChips(["Ladies gyms in "+name,"Gym prices in "+name]);
    return Promise.resolve(add("Ladies-only gyms and gyms with ladies sections in "+name+" are here. Confirm ladies timings with the gym before visiting.","bot",[["Ladies gyms in "+name,"/ladies-gyms-in-"+slug+"/"]]));}
   if(slug){setChips(["Gyms in "+name]);
    return Promise.resolve(add("We do not have a separate ladies gyms page for "+name+" yet. Browse gyms in "+name+" and check each listing for ladies sections.","bot",[["Gyms in "+name,"/gyms-in-"+slug+"/"]]));}
   setChips([]);
   return Promise.resolve(add("Which city or country? For example: ladies gyms in Dubai, or ladies gyms in Qatar.","bot",[]));}
  if(/price|cost|membership|fee|charge|how much/.test(q)){
   if(slug){setChips(["Gym prices in "+name,"Ladies gyms in "+name]);
    return Promise.resolve(add("Published gym membership prices in "+name+" only - no invented rates. Prices can change, confirm with the gym.","bot",[["Gym prices in "+name,"/gym-membership-prices-"+slug+"/"]]));}
   setChips([]);
   return Promise.resolve(add("Prices for which country? For example: Qatar prices, or Bahrain prices.","bot",[]));}
  if(/bmi/.test(q)){setChips(["BMI calculator"]);
   return Promise.resolve(add("Use our free BMI calculator. General fitness estimate, not medical advice.","bot",[["BMI calculator","/bmi-calculator/"]]));}
  if(/tdee|calorie/.test(q)){setChips(["TDEE calculator"]);
   return Promise.resolve(add("Use our free TDEE calculator. General fitness estimate, not medical advice.","bot",[["TDEE calculator","/tdee-calculator/"]]));}
  if(/tool|calculator|macro|water|sleep|timer/.test(q)){setChips(["Fitness tools"]);
   return Promise.resolve(add("22 free smart fitness tools are here.","bot",[["Smart fitness tools","/smart-fitness-tools/"]]));}
  var BESTCITY={"bangalore":1,"mumbai":1,"hyderabad":1,"riyadh":1,"pune":1,"dubai":1,"doha":1,"chennai":1,"jeddah":1,"muscat":1};
  if(/best/.test(q)&&((city&&BESTCITY[city.slug])||(!city&&slug))){
   var bslug=city?city.slug:slug, bname=place;
   setChips(["Best gyms in "+bname,"Gym prices in "+name]);
   return Promise.resolve(add("Best gyms in "+bname+" are here.","bot",[["Best gyms in "+bname,"/best-gyms-in-"+bslug+"/"]]));}
  if(/gym|near|find|area|city/.test(q)||city||slug){
   if(city){setChips(["Gyms in "+city.name,"Ladies gyms in "+(LADIES_CITY[city.slug]?city.name:name),"Gym prices in "+name]);
    return Promise.resolve(add("Gyms in "+city.name+" are here, with areas, prices and timings where published.","bot",[["Gyms in "+city.name,"/gyms-in-"+city.slug+"/"]]));}
   if(slug){setChips(["Gyms in "+name,"Ladies gyms in "+name,"Gym prices in "+name]);
    return Promise.resolve(add("Gyms in "+name+" are here, by city and area.","bot",[["Gyms in "+name,"/gyms-in-"+slug+"/"]]));}
   setChips([]);
   return Promise.resolve(add("Which city or country? For example: gyms in Manama, gyms in Dubai, or gyms in Qatar.","bot",[]));}
  setChips([]);
  return Promise.resolve(add("I don't have a confident answer for that yet. Ask me about one topic - for example Qatar prices, ladies gyms in Dubai, or claim my gym.","bot",[]));}

 function ask(text){
  text=String(text||"").trim();if(!text)return;
  add(text,"user");answer(text);}
 function open(){
  panel.hidden=false;btn.setAttribute("aria-expanded","true");
  if(!greeted){greeted=true;add("Hi, I'm your FitBuddies assistant. Ask about one topic and I will stay on it.","bot");}
  setTimeout(function(){input.focus();},30);}
 function close(){panel.hidden=true;btn.setAttribute("aria-expanded","false");btn.focus();}
 btn.addEventListener("click",function(){panel.hidden?open():close();});
 closeBtn.addEventListener("click",close);
 root.addEventListener("keydown",function(e){if(e.key==="Escape"&&!panel.hidden)close();});
 form.addEventListener("submit",function(e){e.preventDefault();var v=input.value;input.value="";ask(v);});
 root.querySelectorAll("[data-assist-chip]").forEach(function(c){
  c.addEventListener("click",function(){ask(c.getAttribute("data-assist-chip"));});});
 window.TFBAssistant={ask:ask,open:open};
 // WebMCP ask_fitbuddies (progressive enhancement)
 var mc=(typeof document!=="undefined"&&document.modelContext)||(typeof navigator!=="undefined"&&navigator.modelContext);
 if(mc&&typeof mc.registerTool==="function"){try{
  var p=mc.registerTool({name:"ask_fitbuddies",title:"Ask FitBuddies assistant",
   description:"Ask TheFitBuddies rule-based assistant about gyms, ladies gyms, prices, claiming a gym, tools or supplement deals. Opens the assistant and answers from site data.",
   inputSchema:{type:"object",properties:{question:{type:"string",description:"Question, for example ladies gyms in Riyadh"}},required:["question"]},
   annotations:{readOnlyHint:true},
   execute:function(input){var q=String((input&&input.question)||"").trim();if(!q)return Promise.resolve("Provide a question.");open();ask(q);return Promise.resolve("Answered in the Ask FitBuddies assistant panel.");}});
  if(p&&typeof p.catch==="function")p.catch(function(){});
 }catch(e){}}
})();

window.TFBSearch={normalize:acNorm,fuzzy:acFuzzy,score:acScore,
 suggest:acSuggest,categories:AC_CATS,scope:acScope,loadIndex:acLoadIndex};
// WebMCP imperative tool (progressive enhancement; declarative form tools
// above cover browsers/agents that read form annotations).
(function(){
 var mc=(typeof document!=="undefined"&&document.modelContext)||
        (typeof navigator!=="undefined"&&navigator.modelContext);
 if(!mc||typeof mc.registerTool!=="function")return;
 try{
  var p=mc.registerTool({
   name:"find_gyms",
   title:"Find gyms on TheFitBuddies",
   description:"Search TheFitBuddies gym directory across the GCC and India by city, area, gym name or category. Returns matching places and gyms with their page URLs. Read-only; does not send enquiries.",
   inputSchema:{type:"object",properties:{
     query:{type:"string",description:"City, area, gym name or category, for example Saar, ladies gyms in Bahrain, or Bangalore"},
     country:{type:"string",enum:["bahrain","uae","saudi-arabia","india","kuwait","qatar","oman"],
       description:"Optional country slug to scope results"},
     limit:{type:"integer",minimum:1,maximum:20,description:"Maximum results, default 8"}},
    required:["query"]},
   annotations:{readOnlyHint:true},
   execute:function(input){
    var q=String((input&&input.query)||"").trim();
    var limit=Math.min(20,Math.max(1,parseInt(input&&input.limit,10)||8));
    if(!q)return Promise.resolve("Provide a city, area, gym name or category to search.");
    return acLoadIndex().then(function(index){
     var hits=acSuggest(index,q,(input&&input.country)||null,limit);
     if(!hits.length)return "No matches on TheFitBuddies for: "+q;
     return hits.map(function(h){var e=h.e;
      return e.l+" ("+e.k+") - "+(e.s||"")+" - https://thefitbuddies.com"+e.u;
     }).join("\n");
    });
   }});
  if(p&&typeof p.catch==="function")p.catch(function(){});
 }catch(e){}
})();
})();
