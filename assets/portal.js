
(function(){
"use strict";
function initPortal(){
var T=window.TFB||{},A=window.TFBApi;
if(!A){A={
 session:function(){try{return JSON.parse(localStorage.getItem("tfb_session")||"null");}catch(e){return null;}},
 setSession:function(s){if(s)localStorage.setItem("tfb_session",JSON.stringify(s));
  else localStorage.removeItem("tfb_session");},
 rest:function(path,opts){opts=opts||{};var tok=opts.token;delete opts.token;
  opts.headers=Object.assign({"apikey":T.supabaseKey,
   "Authorization":"Bearer "+(tok||T.supabaseKey),
   "Content-Type":"application/json"},opts.headers||{});
  return fetch(T.supabaseUrl+"/rest/v1/"+path,opts);}};
 window.TFBApi=A;}
function $(s,r){return (r||document).querySelector(s);}
function esc(s){return String(s==null?"":s).replace(/[&<>"']/g,function(c){
 return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c];});}
function setStatus(el,msg,ok){if(!el)return;el.textContent=msg;
 el.className="form-status "+(ok?"ok":"err");}
function token(){var s=A.session();return s&&s.access_token;}
function user(){var s=A.session();return s&&s.user;}
function authPost(path,body){
 return fetch(T.supabaseUrl+"/auth/v1/"+path,{method:"POST",
  headers:{"apikey":T.supabaseKey,"Content-Type":"application/json"},
  body:JSON.stringify(body)}).then(function(r){
   return r.json().catch(function(){return {};}).then(function(j){
    if(!r.ok)throw new Error(j.msg||j.message||j.error_description||("HTTP "+r.status));
    return j;});});}
function signIn(email,password){
 return authPost("token?grant_type=password",{email:email,password:password})
 .then(function(j){A.setSession(j);return j;});}
function signUp(email,password){
 return authPost("signup",{email:email,password:password}).then(function(j){
  if(j.access_token)A.setSession(j);return j;});}
function signOut(){A.setSession(null);location.href="/owner-login/";}
function roleHome(role){
 if(role==="admin")return "/admin/";
 if(role==="area_rep")return "/area-rep/";
 return "/owner-dashboard/";}
function redirectByRole(){
 var u=user();
 if(!u||!u.id){location.href="/owner-dashboard/";return;}
 A.rest("profiles?id=eq."+encodeURIComponent(u.id)+"&select=role",{token:token()})
 .then(function(r){return r.ok?r.json():[];})
 .then(function(rows){location.href=roleHome(rows&&rows[0]&&rows[0].role);})
 .catch(function(){location.href="/owner-dashboard/";});}
window.TFBAuth={signIn:signIn,signUp:signUp,signOut:signOut,user:user,token:token,
 redirectByRole:redirectByRole};
// ---- two-factor authentication (TOTP authenticator app)
function jwtAal(tok){
 try{var part=(tok||token()||"").split(".")[1];if(!part)return "aal1";
  var b64=part.replace(/-/g,"+").replace(/_/g,"/");
  while(b64.length%4)b64+="=";
  return JSON.parse(atob(b64)).aal||"aal1";}catch(e){return "aal1";}}
function authReq(method,path,body){
 return fetch(T.supabaseUrl+"/auth/v1/"+path,{method:method,
  headers:{"apikey":T.supabaseKey,"Authorization":"Bearer "+token(),
   "Content-Type":"application/json"},
  body:body==null?undefined:JSON.stringify(body)})
 .then(function(r){return r.json().catch(function(){return {};})
  .then(function(j){
   if(!r.ok)throw new Error(j.msg||j.message||j.error_description||j.error||("HTTP "+r.status));
   return j;});});}
function listFactors(){
 // GET /auth/v1/factors is 405 on this project; factors ride on /user.
 return authReq("GET","user").then(function(j){
  var all=(j&&j.factors)||[];
  return all.filter(function(f){return f.factor_type==="totp";});});}
function verifiedFactor(factors){
 return (factors||[]).filter(function(f){return f.status==="verified";})[0]||null;}
function qrDataUri(qr){
 // Supabase returns totp.qr_code as a raw SVG data URI
 // (data:image/svg+xml;utf-8,<svg ... fill="#000">). Used directly as an
 // <img src>, the '#' starts a fragment and truncates the SVG, so the QR
 // renders as a broken image. Re-encode the SVG payload properly.
 qr=String(qr||"").trim();if(!qr)return "";
 if(/^data:image\/(png|jpeg|gif);base64,/i.test(qr))return qr;
 var svg=qr;
 var m=qr.match(/^data:image\/svg\+xml[^,]*,([\s\S]*)$/i);
 if(m){svg=m[1];
  if(/;base64,/i.test(qr.slice(0,qr.indexOf(","))))return qr;
  // Payload may already be percent-encoded; decode once if it is.
  if(svg.indexOf("<")===-1){try{svg=decodeURIComponent(svg);}catch(e){}}}
 if(svg.indexOf("<")===-1)return qr;
 return "data:image/svg+xml;charset=utf-8,"+encodeURIComponent(svg);}
function mfaVerify(factorId,code,attempt){
 attempt=attempt||0;
 return authReq("POST","factors/"+encodeURIComponent(factorId)+"/challenge",{})
 .then(function(ch){
  return authReq("POST","factors/"+encodeURIComponent(factorId)+"/verify",
   {challenge_id:ch.id,code:String(code||"").replace(/\s/g,"")});})
 .catch(function(e){
  // Mobile networks can rotate IP between challenge and verify; Supabase
  // rejects that pair, so re-challenge and retry a few times.
  if(attempt<3&&/ip address mismatch/i.test(e.message||""))
   return mfaVerify(factorId,code,attempt+1);
  throw e;})
 .then(function(j){
  if(j&&j.access_token){
   var sess=A.session()||{};
   sess.access_token=j.access_token;
   if(j.refresh_token)sess.refresh_token=j.refresh_token;
   if(j.expires_in)sess.expires_in=j.expires_in;
   if(j.user)sess.user=j.user;
   A.setSession(sess);}
  return j;});}
var mfaMode=false;
function showMfaChallenge(factorId){
 var form=$("[data-login-form]");if(!form){redirectByRole();return;}
 mfaMode=true;setPasswordMode=false;
 form.innerHTML="<h3>Two-factor verification</h3>"+
  '<p class="fine">Enter the 6-digit code from your authenticator app '+
  "(Google Authenticator, Microsoft Authenticator, etc.).</p>"+
  '<label>6-digit code<input name="mfa_code" inputmode="numeric" '+
  'autocomplete="one-time-code" pattern="[0-9]{6}" maxlength="6" required '+
  'placeholder="123456"></label>'+
  '<button class="btn" type="submit">Verify &amp; continue</button> '+
  '<button class="btn btn-ghost" type="button" data-mfa-cancel>Cancel</button>'+
  '<p class="form-status" data-form-status role="status" aria-live="polite"></p>'+
  '<p class="fine">Lost your authenticator? Contact the admin '+
  "via the <a href="/contact/">contact form</a> to reset two-factor authentication on your account.</p>";
 var inp=$('[name="mfa_code"]',form);if(inp)inp.focus();
 var cancel=$("[data-mfa-cancel]",form);
 if(cancel)cancel.addEventListener("click",function(){
  A.setSession(null);location.reload();});
 form.onsubmit=function(ev){ev.preventDefault();
  var st=$("[data-form-status]",form);
  var code=inp?inp.value.trim():"";
  if(!/^\d{6}$/.test(code)){setStatus(st,"Enter the 6-digit code.",false);return;}
  setStatus(st,"Verifying code...",true);
  mfaVerify(factorId,code).then(function(){
   setStatus(st,"Verified. Opening your portal...",true);redirectByRole();})
  .catch(function(e){
   setStatus(st,"Code not accepted: "+e.message+
    " Check the app code (it changes every 30 seconds) and try again.",false);});};}
// After password / email-link sign-in: step up to AAL2 if a factor is enrolled.
function mfaThenRedirect(){
 if(jwtAal()==="aal2"){redirectByRole();return;}
 listFactors().then(function(factors){
  var f=verifiedFactor(factors);
  if(f)showMfaChallenge(f.id);else redirectByRole();})
 .catch(function(){redirectByRole();});}

// Keep the session in memory too: some in-app email browsers block or drop
// localStorage, which previously made a valid link look "expired" on submit.
var memSession=null,_origSetSession=A.setSession,_origSession=A.session;
A.setSession=function(sess){memSession=sess;
 try{_origSetSession(sess);}catch(e){}};
A.session=function(){if(memSession)return memSession;
 try{return _origSession();}catch(e){return null;}};
// ---- eye show/hide toggle on every password field (all portals)
var EYE_OPEN='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7-10-7-10-7z"/><circle cx="12" cy="12" r="3"/></svg>';
var EYE_OFF='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 3l18 18"/><path d="M10.6 5.2A9.8 9.8 0 0 1 12 5c6.5 0 10 7 10 7a17.6 17.6 0 0 1-3.2 3.9M6.6 6.9C3.8 8.7 2 12 2 12s3.5 7 10 7c1.5 0 2.9-.4 4.1-1"/></svg>';
function addEyeToggles(root){
 (root||document).querySelectorAll('input[type="password"]:not([data-eye-done])')
 .forEach(function(inp){
  inp.setAttribute("data-eye-done","1");
  var wrap=document.createElement("span");wrap.className="pw-wrap";
  inp.parentNode.insertBefore(wrap,inp);wrap.appendChild(inp);
  var btn=document.createElement("button");
  btn.type="button";btn.className="pw-eye";
  btn.setAttribute("aria-label","Show password");
  btn.setAttribute("aria-pressed","false");btn.innerHTML=EYE_OPEN;
  btn.addEventListener("click",function(){
   var show=inp.type==="password";
   inp.type=show?"text":"password";
   btn.innerHTML=show?EYE_OFF:EYE_OPEN;
   btn.setAttribute("aria-label",show?"Hide password":"Show password");
   btn.setAttribute("aria-pressed",show?"true":"false");
   inp.focus();});
  wrap.appendChild(btn);});}
addEyeToggles(document);
if(typeof MutationObserver!=="undefined"&&document.body){
 new MutationObserver(function(){addEyeToggles(document);})
 .observe(document.body,{childList:true,subtree:true});}
document.querySelectorAll("[data-signout]").forEach(function(b){
 b.addEventListener("click",signOut);});

// ---- login / signup form
var loginForm=$("[data-login-form]");
var setPasswordMode=false;
if(loginForm){
 if(user()){var st=$("[data-form-status]",loginForm);
  setStatus(st,"You are signed in as "+user().email+". Go to your dashboard.",true);}
 loginForm.addEventListener("submit",function(ev){ev.preventDefault();
  var fd=new FormData(loginForm),st=$("[data-form-status]",loginForm);
  if(mfaMode)return; // handled by showMfaChallenge's onsubmit
  if(setPasswordMode){submitSetPassword(fd,st);return;}
  setStatus(st,"Signing in...",true);
  signIn(fd.get("email"),fd.get("password"))
  .then(function(){setStatus(st,"Signed in. Checking two-factor...",true);
   mfaThenRedirect();})
  .catch(function(e){setStatus(st,"Sign-in failed: "+e.message,false);});});
 var su=$("[data-signup-btn]",loginForm);
 if(su)su.addEventListener("click",function(){
  var fd=new FormData(loginForm),st=$("[data-form-status]",loginForm);
  if(!fd.get("email")||!fd.get("password")){setStatus(st,"Enter email and password first.",false);return;}
  setStatus(st,"Creating account...",true);
  signUp(fd.get("email"),fd.get("password")).then(function(j){
   if(j.access_token)redirectByRole();
   else setStatus(st,"Account created. Check your email to confirm, then sign in.",true);
  }).catch(function(e){setStatus(st,"Sign-up failed: "+e.message,false);});});
}

// ---- Supabase auth email links (invite / recovery / signup / magiclink)
// Links land as /owner-login/#access_token=...&refresh_token=...&type=invite
// (or #error=...&error_description=... when expired/invalid).
function stripHash(){
 try{history.replaceState(null,"",location.pathname+location.search);}catch(e){}}
function loginStatus(msg,ok){
 if(loginForm)setStatus($("[data-form-status]",loginForm),msg,ok);}
function showSetPassword(){
 if(!loginForm)return;
 setPasswordMode=true;
 var u=user();
 loginForm.innerHTML="<h3>Set your password</h3>"+
  (u&&u.email?'<p class="fine">Signed in as '+esc(u.email)+
   ". Choose a password to finish setting up your account.</p>":"")+
  '<label>New password<input name="new_password" type="password" required '+
  'minlength="6" autocomplete="new-password"></label>'+
  '<label>Confirm password<input name="confirm_password" type="password" '+
  'required minlength="6" autocomplete="new-password"></label>'+
  '<p class="fine">At least 6 characters - a longer password (10+ characters) '+
  "is strongly recommended.</p>"+
  '<button class="btn" type="submit">Set password &amp; continue</button>'+
  '<p class="form-status" data-form-status role="status" aria-live="polite"></p>';
 var first=$('[name="new_password"]',loginForm);
 if(first)first.focus();}
function submitSetPassword(fd,st){
 var pw=fd.get("new_password")||"",cf=fd.get("confirm_password")||"";
 if(pw.length<6){
  setStatus(st,"Password must be at least 6 characters (10+ recommended).",false);
  return;}
 if(pw!==cf){setStatus(st,"Passwords do not match. Please re-enter them.",false);return;}
 if(!token()){
  setStatus(st,"Your sign-in link session has expired. Reload this page, "+
   "enter your email and tap 'Forgot password?' to request a new link.",false);
  return;}
 setStatus(st,"Setting your password...",true);
 fetch(T.supabaseUrl+"/auth/v1/user",{method:"PUT",
  headers:{"apikey":T.supabaseKey,"Authorization":"Bearer "+token(),
   "Content-Type":"application/json"},
  body:JSON.stringify({password:pw})})
 .then(function(r){return r.json().catch(function(){return {};})
  .then(function(j){
   if(!r.ok)throw new Error(j.msg||j.message||j.error_description||
    ("HTTP "+r.status));
   return j;});})
 .then(function(j){
  var sess=A.session()||{};
  if(j&&j.id)sess.user=j;
  A.setSession(sess);
  setStatus(st,"Password set. Checking two-factor...",true);
  mfaThenRedirect();})
 .catch(function(e){
  setStatus(st,"Could not set password: "+e.message+
   " If the link has expired, request a new one via 'Forgot password?'.",false);});}
function showVerifyLink(tokenHash,type){
 if(!loginForm){
  location.replace("/owner-login/?token_hash="+encodeURIComponent(tokenHash)+
   "&type="+encodeURIComponent(type));return;}
 setPasswordMode=false;
 var setPw=(type==="recovery"||type==="invite"||type==="signup");
 loginForm.innerHTML="<h3>"+(setPw?"Set your password":"Confirm sign-in")+"</h3>"+
  '<p class="fine">For your security this link is only verified when you tap '+
  "the button below, so email scanners cannot use it up before you do.</p>"+
  '<button class="btn" type="button" data-verify-link>'+
  (setPw?"Continue to set password":"Continue")+"</button>"+
  '<p class="form-status" data-form-status role="status" aria-live="polite"></p>';
 var btn=$("[data-verify-link]",loginForm);
 if(btn)btn.addEventListener("click",function(){
  btn.disabled=true;
  loginStatus("Verifying your link...",true);
  authPost("verify",{type:type,token_hash:tokenHash})
  .then(function(j){
   try{history.replaceState(null,"",location.pathname);}catch(e){}
   if(j&&j.access_token)A.setSession(j);
   if(setPw)showSetPassword();else mfaThenRedirect();})
  .catch(function(e){
   btn.disabled=false;
   loginStatus("That sign-in link has expired or was already used. "+
    "Request a new link with 'Forgot password?' on the sign-in form.",false);});});}
function handleAuthLink(){
 var hash=location.hash?location.hash.slice(1):"";
 var params=new URLSearchParams(location.search);
 // Scanner-proof links: /owner-login/?token_hash=...&type=recovery
 // Nothing is verified (and the one-time token is not consumed) until the
 // user taps Continue - email prefetch/scanners only load this page.
 var tokenHash=params.get("token_hash"),qType=params.get("type")||"recovery";
 if(tokenHash){showVerifyLink(tokenHash,qType);return;}
 if(params.get("error")||params.get("error_description")){
  try{history.replaceState(null,"",location.pathname);}catch(e){}
  if(loginForm)loginStatus("That sign-in link has expired or was already "+
   "used. Enter your email below and use 'Forgot password?' to request a "+
   "new link.",false);
  return;}
 if(hash){
  var hp=new URLSearchParams(hash);
  var err=hp.get("error"),errDesc=hp.get("error_description");
  var accessToken=hp.get("access_token"),refreshToken=hp.get("refresh_token");
  var type=hp.get("type")||"";
  if(err||errDesc){
   stripHash();
   var msg="That sign-in link has expired or is invalid. Enter your email "+
    "below and use 'Forgot password?' to request a new link."+
    (errDesc?" ("+errDesc.replace(/\+/g," ")+")":"");
   if(loginForm)loginStatus(msg,false);
   else location.replace("/owner-login/?auth_error=1");
   return;}
  if(accessToken){
   // Remove tokens from the URL immediately, before any network call.
   stripHash();
   if(loginForm)loginStatus("Verifying your link...",true);
   fetch(T.supabaseUrl+"/auth/v1/user",{method:"GET",
    headers:{"apikey":T.supabaseKey,
     "Authorization":"Bearer "+accessToken}})
   .then(function(r){return r.json().catch(function(){return {};})
    .then(function(j){
     if(!r.ok||!j||!j.id)throw new Error(
      (j&&(j.msg||j.message||j.error_description))||("HTTP "+r.status));
     return j;});})
   .then(function(u){
    A.setSession({access_token:accessToken,refresh_token:refreshToken,
     token_type:hp.get("token_type")||"bearer",
     expires_in:hp.get("expires_in")?Number(hp.get("expires_in")):null,
     user:u});
    if(loginForm)showSetPassword();
    else location.replace("/owner-login/?setpw=1");})
   .catch(function(){
    if(loginForm)loginStatus("That sign-in link has expired or is invalid. "+
     "Enter your email below and use 'Forgot password?' to request a new link.",
     false);
    else location.replace("/owner-login/?auth_error=1");});
   return;}
 }
 if(loginForm&&params.get("setpw")==="1"&&user()){
  try{history.replaceState(null,"",location.pathname);}catch(e){}
  showSetPassword();return;}
 if(loginForm&&params.get("auth_error")){
  try{history.replaceState(null,"",location.pathname);}catch(e){}
  loginStatus("That sign-in link has expired or is invalid. Enter your email "+
   "below and use 'Forgot password?' to request a new link.",false);}
}
handleAuthLink();

// ---- forgot password (on the login form)
if(loginForm&&!setPasswordMode&&$('[name="email"]',loginForm)&&!$("[data-forgot-password]",loginForm)){
 var fp=document.createElement("p");
 fp.className="fine";
 fp.innerHTML='<a href="#" data-forgot-password>Forgot password?</a>';
 var statusEl=$("[data-form-status]",loginForm);
 if(statusEl)loginForm.insertBefore(fp,statusEl);else loginForm.appendChild(fp);
 $("[data-forgot-password]",loginForm).addEventListener("click",function(ev){
  ev.preventDefault();
  var emailInput=$('[name="email"]',loginForm);
  var email=emailInput?emailInput.value.trim():"";
  var st=$("[data-form-status]",loginForm);
  if(!email){
   setStatus(st,"Enter your email above first, then tap 'Forgot password?'.",false);
   if(emailInput)emailInput.focus();
   return;}
  setStatus(st,"Sending password reset email...",true);
  authPost("recover?redirect_to="+
   encodeURIComponent("https://thefitbuddies.com/owner-login/"),
   {email:email})
  .then(function(){})
  .catch(function(){})
  .then(function(){
   setStatus(st,"Check your email - if an account exists for "+email+
    ", we have sent a link to set a new password. The link expires in 24 hours.",
    true);});});
}

// ---- claim form -> claims table
var claimForm=$("[data-claim-form]");
if(claimForm){
 var params=new URLSearchParams(location.search);
 if(params.get("gym")){var gi=$('[name="gym_slug"]',claimForm);
  if(gi)gi.value=params.get("gym");}
 claimForm.addEventListener("submit",function(ev){ev.preventDefault();
  var fd=new FormData(claimForm),st=$("[data-form-status]",claimForm),u=user();
  var payload={gym_slug:fd.get("gym_slug"),claimant_name:fd.get("name"),claimant_phone:fd.get("phone"),
   claimant_email:fd.get("email"),message:fd.get("message")||"",verification_method:"official phone/Instagram/email",status:"pending"};
  setStatus(st,"Submitting claim...",true);
  A.rest("claims",{method:"POST",token:token(),headers:{"Prefer":"return=minimal"},
   body:JSON.stringify(payload)})
  .then(function(r){if(!r.ok)throw new Error("HTTP "+r.status);
   setStatus(st,"Claim received. We verify ownership and reply by email.",true);
   claimForm.reset();})
  .catch(function(e){setStatus(st,"Could not submit ("+e.message+"). Please try again, "+
   "or use the contact form and we will process it manually.",false);});});
}

// ---- list-your-gym / area-rep application -> enquiries table
document.querySelectorAll("[data-listing-form]").forEach(function(form){
 form.addEventListener("submit",function(ev){ev.preventDefault();
  var fd=new FormData(form),st=$("[data-form-status]",form),lines=[];
  fd.forEach(function(v,k){if(v)lines.push(k+": "+v);});
  var payload={name:fd.get("name")||fd.get("gym_name")||"",phone:fd.get("phone")||"",
   email:fd.get("email")||null,message:lines.join("\n"),
   gym_slug:null,source:location.pathname,status:"new"};
  setStatus(st,"Sending...",true);
  A.rest("enquiries",{method:"POST",token:token(),headers:{"Prefer":"return=minimal"},
   body:JSON.stringify(payload)})
  .then(function(r){if(!r.ok)throw new Error("HTTP "+r.status);
   st.innerHTML="Received! We will review and reply by email.";
   st.className="form-status ok";form.reset();})
  .catch(function(e){st.innerHTML="Could not send ("+e.message+"). Please try again, "+
   'or <a href="/contact/">use the contact form</a>.';st.className="form-status err";});});
});

// ---- owner dashboard
var dash=$("[data-owner-dashboard]");
if(dash){
 var u=user();
 if(!u){dash.innerHTML='<div class="panel"><h2>Please sign in</h2><p>'+
  '<a class="btn" href="/owner-login/">Owner login</a></p></div>';}
 else{
  $("#dash-user").textContent=u.email;
  A.rest("shops?claimed_by=eq."+u.id+"&select=*",{token:token()})
  .then(function(r){return r.ok?r.json():[];}).then(function(shops){
   var el=$("#my-shops");if(!el)return;
   if(!shops.length){el.innerHTML='<div class="panel"><p>No supplement store linked yet.</p></div>';return;}
   el.innerHTML=shops.map(function(g){
    return '<form class="panel form" data-shop-edit="'+esc(g.slug)+'" style="margin-bottom:1rem">'+
    "<h3>"+esc(g.name)+"</h3>"+
    '<div class="row"><label>Phone<input name="phone" value="'+esc(g.phone||"")+'"></label>'+
    '<label>Address<input name="address" value="'+esc(g.address||"")+'"></label></div>'+
    '<label>Description<textarea name="description" rows="3">'+esc(g.description||"")+"</textarea></label>"+
    '<button class="btn" type="submit">Save changes</button>'+
    '<p class="form-status" data-form-status role="status" aria-live="polite"></p></form>';}).join("");
   el.querySelectorAll("[data-shop-edit]").forEach(function(form){
    form.addEventListener("submit",function(ev){ev.preventDefault();
     var fd=new FormData(form),st=$("[data-form-status]",form),patch={};
     ["phone","address","description"].forEach(function(k){patch[k]=fd.get(k)||null;});
     setStatus(st,"Saving...",true);
     A.rest("shops?slug=eq."+encodeURIComponent(form.getAttribute("data-shop-edit")),
      {method:"PATCH",token:token(),headers:{"Prefer":"return=minimal"},
       body:JSON.stringify(patch)})
     .then(function(r){if(!r.ok)throw new Error("HTTP "+r.status);
      setStatus(st,"Saved. Your public listing updates live.",true);})
     .catch(function(e){setStatus(st,"Save failed: "+e.message,false);});});});
  }).catch(function(){});
  var queries=["gyms?claimed_by=eq."+u.id+"&select=*"];
  (function tryQ(i){
   if(i>=queries.length){renderGyms([]);return;}
   A.rest(queries[i],{token:token()}).then(function(r){
    if(!r.ok)throw 0;return r.json();})
   .then(function(rows){if(rows&&rows.length)renderGyms(rows);else tryQ(i+1);})
   .catch(function(){tryQ(i+1);});
  })(0);
  // my claims
  A.rest("claims?claimant_email=eq."+encodeURIComponent(u.email)+"&select=*&order=created_at.desc",{token:token()})
  .then(function(r){return r.ok?r.json():[];}).then(function(rows){
   var el=$("#my-claims");if(!el)return;
   el.innerHTML=rows.length?rows.map(function(c){
    return "<tr><td>"+esc(c.gym_slug)+"</td><td>"+esc(c.status)+"</td><td>"+
     esc((c.created_at||"").slice(0,10))+"</td></tr>";}).join("")
    :'<tr><td colspan="3">No claims yet. <a href="/claim-your-gym/">Claim your gym</a></td></tr>';
  }).catch(function(){});
 }
 function renderGyms(gyms){
  var el=$("#my-gyms");if(!el)return;
  if(!gyms.length){el.innerHTML='<div class="panel"><p>No gym is linked to your account yet. '+
   'If you own a listed gym, <a href="/claim-your-gym/">claim it</a> - once approved it '+
   'appears here for editing. New gym? <a href="/list-your-gym/">List it free</a>.</p></div>';return;}
  el.innerHTML=gyms.map(function(g,i){
   return '<form class="panel form" data-gym-edit="'+esc(g.slug)+'" style="margin-bottom:1rem">'+
   "<h3>"+esc(g.name)+"</h3>"+
   '<div class="row"><label>Phone<input name="phone" value="'+esc(g.phone||"")+'"></label>'+
   '<label>WhatsApp<input name="whatsapp" value="'+esc(g.whatsapp||"")+'"></label></div>'+
   '<label>Address<input name="address" value="'+esc(g.address||"")+'"></label>'+
   '<div class="row"><label>Instagram<input name="instagram" value="'+esc(g.instagram||"")+'"></label>'+
   '<label>Website<input name="website" value="'+esc(g.website||"")+'"></label></div>'+
   '<label>Price indication<input name="price_indication" value="'+esc(g.price_indication||"")+
   '" placeholder="e.g. BHD 20/month"></label>'+
   '<label>Your gym photo URLs (one per line)<textarea name="photo_urls" rows="3" placeholder="https://.../your-gym-photo.jpg">'+
   esc((Array.isArray(g.photos)?g.photos.filter(function(x){return x!=="none";}):[]).join("\n"))+'</textarea></label>'+
   '<p class="fine">Until you add real photos, your listing shows a labelled illustrative stock image. '+
   'Add photo URLs to replace it, or tick below to hide it. Changes are saved to your listing and '+
   'appear on the public page at the next directory update.</p>'+
   '<label><input type="checkbox" name="hide_illus"'+
   ((Array.isArray(g.photos)&&g.photos.length===1&&g.photos[0]==="none")?' checked':'')+
   '> Hide illustrative image (show no photo)</label>'+
   '<button class="btn" type="submit">Save changes</button>'+
   '<p class="form-status" data-form-status role="status" aria-live="polite"></p></form>';}).join("");
  el.querySelectorAll("[data-gym-edit]").forEach(function(form){
   form.addEventListener("submit",function(ev){ev.preventDefault();
    var fd=new FormData(form),st=$("[data-form-status]",form),patch={};
    ["phone","whatsapp","address","instagram","website","price_indication"]
     .forEach(function(k){patch[k]=fd.get(k)||null;});
    var urls=String(fd.get("photo_urls")||"").split(/\s+/).filter(function(x){return /^https?:\/\//.test(x);});
    patch.photos=fd.get("hide_illus")?["none"]:urls;
    setStatus(st,"Saving...",true);
    A.rest("gyms?slug=eq."+encodeURIComponent(form.getAttribute("data-gym-edit")),
     {method:"PATCH",token:token(),headers:{"Prefer":"return=minimal"},
      body:JSON.stringify(patch)})
    .then(function(r){if(!r.ok)throw new Error("HTTP "+r.status);
     setStatus(st,"Saved. Your public listing updates live.",true);})
    .catch(function(e){setStatus(st,"Save failed: "+e.message,false);});});});
 }
}

// ---- admin
var admin=$("[data-admin]");
if(admin){
 var au=user();
 if(!au){admin.innerHTML='<div class="panel"><h2>Admin sign-in required</h2>'+
  '<p><a class="btn" href="/owner-login/">Sign in</a></p></div>';}
 else{
  $("#admin-user").textContent=au.email;
  function loadClaims(){
   A.rest("claims?select=*&order=created_at.desc&limit=100",{token:token()})
   .then(function(r){if(!r.ok)throw new Error("HTTP "+r.status);return r.json();})
   .then(function(rows){
    $("#admin-claims").innerHTML=rows.length?rows.map(function(c){
     var acts='';
     if(c.status==='approved')
      acts='<button class="btn btn-small" data-claim-approve="'+esc(c.id)+'" data-claim-label="'+esc(c.gym_slug)+'">Resend invite</button>';
     else if(c.status==='approving')
      acts='<span class="fine">Processing...</span>';
     else
      acts='<button class="btn btn-small" data-claim-approve="'+esc(c.id)+'" data-claim-label="'+esc(c.gym_slug)+'">Approve &amp; Invite</button> '+
       (c.status==='rejected'?'':'<button class="btn btn-small btn-ghost" data-claim-reject="'+esc(c.id)+'" data-claim-label="'+esc(c.gym_slug)+'">Reject</button>');
     return "<tr><td>"+esc(c.gym_slug)+"</td><td>"+esc(c.claimant_name)+"<br>"+esc(c.claimant_phone)+
      "<br>"+esc(c.claimant_email)+"</td><td>"+esc(c.message)+"</td><td>"+esc(c.status)+"</td>"+
      '<td>'+acts+'</td></tr>';
    }).join(""):'<tr><td colspan="5">No claims yet. New gym/shop claims will appear here.</td></tr>';
    bindClaimButtons();
   }).catch(function(e){$("#admin-claims").innerHTML=
    '<tr><td colspan="5">Could not load claims: '+esc(e.message)+
    " (admin RLS policy may not grant access yet)</td></tr>";});
  }
  function claimStatus(msg,ok){
   var el=$("#admin-claims-status");if(!el)return;
   el.textContent=msg;el.className="form-status "+(ok?"ok":"err");}
  function bindClaimButtons(){
   document.querySelectorAll("[data-claim-approve],[data-claim-reject]").forEach(function(b){
    b.addEventListener("click",function(){
     var approve=b.hasAttribute("data-claim-approve");
     var id=b.getAttribute(approve?"data-claim-approve":"data-claim-reject");
     var label=b.getAttribute("data-claim-label")||"this listing";
     var ask=approve
      ?"Approve claim for "+label+" and email the claimant a set-password invite (valid 24 hours)? Only do this after verifying them via the gym/shop official phone, Instagram or email."
      :"Reject claim for "+label+"? No invite will be sent.";
     if(!window.confirm(ask))return;
     // Disable every claim button while in flight: double-click safe in UI,
     // and the server also transitions the claim conditionally.
     document.querySelectorAll("[data-claim-approve],[data-claim-reject]")
      .forEach(function(x){x.disabled=true;});
     b.textContent=approve?"Sending invite...":"Rejecting...";
     claimStatus(approve?"Approving and sending invite...":"Rejecting claim...",true);
     fetch(T.supabaseUrl+"/functions/v1/approve-claim",{method:"POST",
      headers:{"apikey":T.supabaseKey,"Authorization":"Bearer "+token(),
       "Content-Type":"application/json"},
      body:JSON.stringify({claim_id:id,action:approve?"approve":"reject"})})
     .then(function(r){return r.json().catch(function(){return {};})
      .then(function(j){if(!r.ok)throw new Error(j.error||("HTTP "+r.status));return j;});})
     .then(function(j){
      claimStatus(j.message||(approve?"Approved. Invite emailed.":"Claim rejected."),true);
      loadClaims();})
     .catch(function(e){
      claimStatus("Failed: "+e.message+" Nothing was approved - you can retry.",false);
      loadClaims();});});});
  }
  loadClaims();
  A.rest("enquiries?select=*&order=created_at.desc&limit=50",{token:token()})
  .then(function(r){return r.ok?r.json():[];}).then(function(rows){
   var el=$("#admin-enquiries");if(!el)return;
   el.innerHTML=rows.length?rows.map(function(e){
    return "<tr><td>"+esc((e.created_at||"").slice(0,10))+"</td><td>"+esc(e.name)+
     "<br>"+esc(e.phone)+"</td><td>"+esc(e.gym_slug||e.source)+"</td><td>"+
     esc(e.message)+"</td><td>"+esc(e.status)+"</td></tr>";}).join("")
    :'<tr><td colspan="5">No enquiries.</td></tr>';}).catch(function(){});
  A.rest("profiles?select=*&limit=100",{token:token()})
  .then(function(r){return r.ok?r.json():[];}).then(function(rows){
   var el=$("#admin-profiles");if(!el)return;
   el.innerHTML=rows.length?rows.map(function(p){
    return "<tr><td>"+esc(p.email||p.id)+"</td><td>"+esc(p.role||"")+"</td><td>"+
     esc(p.scope_area||p.scope_city||p.scope_country||"")+'</td><td><select name="role" aria-label="Set role" data-role-for="'+esc(p.id)+'">'+
     ["gym_owner","area_rep","admin"].map(function(r){
      return '<option'+(p.role===r?" selected":"")+">"+r+"</option>";}).join("")+
     "</select></td></tr>";}).join("")
    :'<tr><td colspan="4">No profiles visible.</td></tr>';
   el.querySelectorAll("[data-role-for]").forEach(function(sel){
    sel.addEventListener("change",function(){
     A.rest("profiles?id=eq."+encodeURIComponent(sel.getAttribute("data-role-for")),
      {method:"PATCH",token:token(),headers:{"Prefer":"return=minimal"},
       body:JSON.stringify({role:sel.value})})
     .then(function(r){if(!r.ok)throw new Error("HTTP "+r.status);
      alert("Role updated to "+sel.value);})
     .catch(function(e){alert("Role update failed: "+e.message);});});});
  }).catch(function(){});
 }
}


// ---- 2FA management (owner dashboard / admin / area rep)
document.querySelectorAll("[data-2fa]").forEach(function(box){
 if(!user()){box.innerHTML="";return;}
 function recoveryCopy(){
  return '<p class="fine">Lost your authenticator app? Contact the admin '+
   "via the contact form. After verifying your identity the admin can reset "+
   "two-factor authentication on your account from the Supabase dashboard, "+
   "then you sign in with your password and enroll again.</p>";}
 function codeRow(btnLabel){
  return '<label>6-digit code<input name="mfa_code" inputmode="numeric" '+
   'autocomplete="one-time-code" pattern="[0-9]{6}" maxlength="6" '+
   'placeholder="123456"></label>'+
   '<button class="btn" type="button" data-2fa-action>'+btnLabel+"</button> "+
   '<button class="btn btn-ghost" type="button" data-2fa-cancel>Cancel</button>'+
   '<p class="form-status" data-2fa-status></p>';}
 function status(msg,ok){setStatus($("[data-2fa-status]",box),msg,ok);}
 function render(){
  box.innerHTML='<div class="panel"><h3>Two-factor authentication (2FA)</h3>'+
   '<p class="fine">Checking status...</p></div>';
  listFactors().then(function(factors){
   var f=verifiedFactor(factors);
   var unverified=factors.filter(function(x){return x.status!=="verified";});
   // Clean up abandoned enrollments so re-enrolling never hits name clashes.
   unverified.forEach(function(x){
    authReq("DELETE","factors/"+encodeURIComponent(x.id)).catch(function(){});});
   if(f){
    var stepped=jwtAal()==="aal2";
    box.innerHTML='<div class="panel"><h3>Two-factor authentication (2FA)</h3>'+
     '<p><b>Status: ON</b> - authenticator app enrolled'+
     (stepped?" and verified for this session.":". This session has not entered a code yet.")+"</p>"+
     (stepped?"":'<p class="fine">Enter a code to verify this session '+
      "(required for admin approvals).</p>"+codeRow("Verify this session"))+
     '<p><button class="btn btn-ghost" type="button" data-2fa-disable>'+
     "Disable 2FA</button></p>"+
     '<div data-2fa-extra></div>'+recoveryCopy()+
     '<p class="form-status" data-2fa-status></p></div>';
    var vb=$("[data-2fa-action]",box);
    if(vb)vb.addEventListener("click",function(){
     var code=$('[name="mfa_code"]',box).value.trim();
     status("Verifying...",true);
     mfaVerify(f.id,code).then(function(){render();})
     .catch(function(e){status("Code not accepted: "+e.message,false);});});
    var vc=$("[data-2fa-cancel]",box);
    if(vc)vc.addEventListener("click",render);
    $("[data-2fa-disable]",box).addEventListener("click",function(){
     var extra=$("[data-2fa-extra]",box);
     extra.innerHTML='<p class="fine">Enter a current authenticator code to '+
      "confirm disabling 2FA. Your account will then rely on password only.</p>"+
      codeRow("Confirm disable");
     $("[data-2fa-cancel]",extra).addEventListener("click",render);
     $("[data-2fa-action]",extra).addEventListener("click",function(){
      var code=$('[name="mfa_code"]',extra).value.trim();
      setStatus($("[data-2fa-status]",extra),"Verifying...",true);
      mfaVerify(f.id,code)
      .then(function(){return authReq("DELETE","factors/"+encodeURIComponent(f.id));})
      .then(function(){render();})
      .catch(function(e){
       setStatus($("[data-2fa-status]",extra),
        "Could not disable: "+e.message,false);});});});
   }else{
    box.innerHTML='<div class="panel"><h3>Two-factor authentication (2FA)</h3>'+
     '<p><b>Status: OFF</b> - add an authenticator app (Google Authenticator, '+
     "Microsoft Authenticator, Authy, etc.) so sign-in needs your password "+
     "plus a 6-digit code.</p>"+
     '<button class="btn" type="button" data-2fa-enable>Enable 2FA</button>'+
     '<div data-2fa-extra></div>'+recoveryCopy()+
     '<p class="form-status" data-2fa-status></p></div>';
    $("[data-2fa-enable]",box).addEventListener("click",function(){
     var extra=$("[data-2fa-extra]",box);
     status("Creating enrollment...",true);
     authReq("POST","factors",{factor_type:"totp",
      friendly_name:"TheFitBuddies "+Math.floor(Date.now()/1000)})
     .then(function(enr){
      var totp=enr.totp||{};
      extra.innerHTML='<p class="fine"><b>Step 1:</b> scan this QR code with '+
       "your authenticator app.</p>"+
       (totp.qr_code?'<p data-2fa-qr></p>':"")+
       '<p class="fine">Cannot scan? Enter this secret manually: <code>'+
       esc(totp.secret||"")+"</code></p>"+
       '<p class="fine"><b>Step 2:</b> enter the 6-digit code the app shows '+
       "to finish enabling 2FA.</p>"+codeRow("Verify & enable 2FA");
      if(totp.qr_code){
       // Set src via DOM (not innerHTML) with a properly encoded data URI.
       var qrImg=document.createElement("img");
       qrImg.alt="2FA QR code";qrImg.width=220;qrImg.height=220;
       qrImg.style.cssText="background:#fff;padding:8px;border-radius:12px";
       qrImg.src=qrDataUri(totp.qr_code);
       $("[data-2fa-qr]",extra).appendChild(qrImg);}
      status("",true);
      var inp=$('[name="mfa_code"]',extra);if(inp)inp.focus();
      $("[data-2fa-cancel]",extra).addEventListener("click",function(){
       authReq("DELETE","factors/"+encodeURIComponent(enr.id))
       .catch(function(){}).then(render);});
      $("[data-2fa-action]",extra).addEventListener("click",function(){
       var code=inp.value.trim();
       setStatus($("[data-2fa-status]",extra),"Verifying...",true);
       mfaVerify(enr.id,code).then(function(){render();})
       .catch(function(e){
        setStatus($("[data-2fa-status]",extra),
         "Code not accepted: "+e.message+
         " Use the current code from the app and try again.",false);});});})
     .catch(function(e){status("Could not start enrollment: "+e.message,false);});});
   }
  }).catch(function(e){
   box.innerHTML='<div class="panel"><h3>Two-factor authentication (2FA)</h3>'+
    '<p class="fine">Could not load 2FA status: '+esc(e.message)+"</p></div>";});}
 render();
});

// ---- area rep portal: show profile + gyms in assigned area
var rep=$("[data-area-rep]");
if(rep){
 var ru=user(),info=$("#rep-info");
 if(!ru){if(info)info.innerHTML='Please <a href="/owner-login/">sign in</a> with your area-rep account.';}
 else{
  A.rest("profiles?id=eq."+ru.id+"&select=*",{token:token()})
  .then(function(r){return r.ok?r.json():[];}).then(function(rows){
   var p=rows&&rows[0];
   if(info)info.innerHTML="Signed in as <b>"+esc(ru.email)+"</b>"+
    (p?(" &middot; role: "+esc(p.role||"-")+" &middot; area: "+esc(p.scope_area||p.scope_city||"not assigned"))
      :" &middot; no profile row yet - ask admin to assign your area.");
   if(p&&(p.scope_area||p.scope_city)){
    A.rest("gyms?area=eq."+encodeURIComponent(p.scope_area||p.scope_city)+
     "&select=slug,name,area,country,verification_status&limit=200",{token:token()})
    .then(function(r){return r.ok?r.json():[];}).then(function(gyms){
     var el=$("#rep-gyms");if(!el)return;
     el.innerHTML=gyms.length?gyms.map(function(g){
      return "<tr><td>"+esc(g.name)+"</td><td>"+esc(g.area)+"</td><td>"+
       esc(g.verification_status||"")+"</td></tr>";}).join("")
      :'<tr><td colspan="3">No gyms in your area yet.</td></tr>';}).catch(function(){});
   }
  }).catch(function(){});
 }
}
}
if(document.readyState==="loading")
 document.addEventListener("DOMContentLoaded",initPortal);
else initPortal();
})();
