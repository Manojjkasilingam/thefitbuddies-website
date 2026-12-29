
(function(){
"use strict";
function $(s,r){return (r||document).querySelector(s);}
function num(form,name){var el=form.elements[name];return el?parseFloat(el.value):NaN;}
function val(form,name){var el=form.elements[name];return el?el.value:"";}
function out(html){var el=$("[data-tool-result]");if(el)el.innerHTML=html;}
function r1(x){return Math.round(x*10)/10;}
function r0(x){return Math.round(x);}
var tool=document.body.getAttribute("data-tool")||
 (document.querySelector("[data-tool]")||{}).getAttribute&&
 document.querySelector("[data-tool]").getAttribute("data-tool");
var form=$("[data-tool-form]");
function onCalc(fn){if(form)form.addEventListener("submit",function(e){
 e.preventDefault();fn(form);});}
function bmrCalc(sex,w,h,a){return sex==="female"?10*w+6.25*h-5*a-161:10*w+6.25*h-5*a+5;}
var ACT={sedentary:1.2,light:1.375,moderate:1.55,active:1.725,athlete:1.9};

if(tool==="bmi")onCalc(function(f){
 var w=num(f,"weight"),h=num(f,"height")/100;if(!w||!h)return out("Enter weight and height.");
 var bmi=w/(h*h),cat=bmi<18.5?"Underweight":bmi<25?"Healthy range":bmi<30?"Overweight":"Obese range";
 var lo=r1(18.5*h*h),hi=r1(24.9*h*h);
 out('<p class="big">'+r1(bmi)+'</p><p><b>'+cat+'</b></p><p>Healthy weight range for your height: '+
  lo+"-"+hi+' kg. BMI is a screening estimate - muscular people can score high with low body fat. '+
  'Pair it with our <a href="/body-fat-calculator/">body fat calculator</a>.</p>');});

if(tool==="bmr")onCalc(function(f){
 var b=bmrCalc(val(f,"sex"),num(f,"weight"),num(f,"height"),num(f,"age"));
 if(!b)return out("Fill all fields.");
 out('<p class="big">'+r0(b)+' kcal/day</p><p>That is what your body burns at complete rest '+
  '(Mifflin-St Jeor). Multiply by activity for maintenance: sedentary '+r0(b*1.2)+
  ', moderate training '+r0(b*1.55)+', very active '+r0(b*1.725)+
  ' kcal. See the <a href="/tdee-calculator/">TDEE calculator</a> for targets.</p>');});

if(tool==="tdee")onCalc(function(f){
 var b=bmrCalc(val(f,"sex"),num(f,"weight"),num(f,"height"),num(f,"age"));
 var t=b*(ACT[val(f,"activity")]||1.55),goal=val(f,"goal");
 var target=goal==="lose"?t-500:goal==="gain"?t+300:t;
 var protein=r0(num(f,"weight")*(goal==="lose"?2.2:1.8));
 var fat=r0(target*0.25/9),carbs=r0((target-protein*4-fat*9)/4);
 out('<p class="big">'+r0(t)+' kcal</p><p>Maintenance (TDEE). Your target: <b>'+r0(target)+
  ' kcal/day</b></p><table><tr><th>Protein</th><td>'+protein+' g</td></tr>'+
  '<tr><th>Carbs</th><td>'+carbs+' g</td></tr><tr><th>Fat</th><td>'+fat+' g</td></tr></table>'+
  '<p>Adjust by 100-150 kcal after 2 weeks based on your weight trend.</p>');});

if(tool==="protein")onCalc(function(f){
 var w=num(f,"weight"),goal=val(f,"goal");
 var per={general:1.2,active:1.6,muscle:2.0,fatloss:2.2,athlete:2.4}[goal]||1.6;
 out('<p class="big">'+r0(w*per)+' g/day</p><p>Based on '+per+' g per kg bodyweight. '+
  'Spread it over 3-4 meals ('+r0(w*per/4)+'-'+r0(w*per/3)+' g each) for best muscle protein synthesis. '+
  'Read our <a href="/bahrain-fitness-trends-1/f/how-much-protein-should-you-eat-per-day-complete-guide/">protein guide</a> or <a href="/ecommerce/">shop whey &amp; protein in Ecommerce</a>.</p>');});

if(tool==="water")onCalc(function(f){
 var w=num(f,"weight"),act=num(f,"activity")||0,climate=val(f,"climate");
 var base=w*35+act*12;if(climate==="hot")base*=1.15;if(climate==="veryhot")base*=1.3;
 out('<p class="big">'+r1(base/1000)+' litres/day</p><p>About '+r0(base/250)+
  ' glasses (250 ml). Hot GCC summers and hard training push needs up - drink to thirst, '+
  'keep urine pale yellow, and add electrolytes on long sweaty sessions.</p>');});

if(tool==="bodyfat")onCalc(function(f){
 var sex=val(f,"sex"),h=num(f,"height"),neck=num(f,"neck"),waist=num(f,"waist"),hip=num(f,"hip");
 var bf;
 if(sex==="female"){if(!hip)return out("Enter hip measurement.");
  bf=495/(1.29579-0.35004*Math.log10(waist+hip-neck)+0.22100*Math.log10(h))-450;}
 else bf=495/(1.0324-0.19077*Math.log10(waist-neck)+0.15456*Math.log10(h))-450;
 if(!isFinite(bf))return out("Check your measurements.");
 var cat=sex==="female"?(bf<14?"Essential":bf<21?"Athletic":bf<25?"Fitness":bf<32?"Average":"High")
                       :(bf<6?"Essential":bf<14?"Athletic":bf<18?"Fitness":bf<25?"Average":"High");
 out('<p class="big">'+r1(bf)+'%</p><p><b>'+cat+'</b> (US Navy circumference method). '+
  'Treat it as a trend tool: measure the same way, same time of day, weekly.</p>');});

if(tool==="fatloss")onCalc(function(f){
 var cur=num(f,"weight"),goal=num(f,"goal"),rate=parseFloat(val(f,"rate"));
 if(goal>=cur)return out("Goal weight should be below current weight for fat loss.");
 var kg=cur-goal,weeks=kg/(cur*rate/100),deficit=r0(cur*rate/100*7700/7);
 out('<p class="big">'+r0(weeks)+' weeks</p><p>Losing '+r1(kg)+' kg at '+rate+
  '% bodyweight/week needs roughly a <b>'+deficit+' kcal/day</b> deficit. '+
  'Keep protein high (2-2.2 g/kg) and lift 3-4x/week to protect muscle. '+
  'Expect plateaus - judge by 2-week averages.</p>');});

if(tool==="musclegain")onCalc(function(f){
 var w=num(f,"weight"),level=val(f,"level"),months=num(f,"months")||6;
 var rate={beginner:0.01,intermediate:0.005,advanced:0.0025}[level]||0.005;
 var gain=w*rate*months;
 out('<p class="big">+'+r1(gain)+' kg</p><p>Realistic lean gain over '+months+
  ' months for a '+level+' trainee (about '+r1(w*rate)+' kg/month of mostly muscle with a '+
  'small surplus of 200-300 kcal, protein ~1.8-2 g/kg and progressive overload). '+
  'Faster scale gains are mostly fat - slow and steady wins.</p>');});

if(tool==="sleep")onCalc(function(f){
 var need=num(f,"need")||8,actual=num(f,"actual"),nights=num(f,"nights")||7;
 var debt=Math.max(0,(need-actual))*nights;
 out('<p class="big">'+r1(debt)+' hours</p><p>Your weekly sleep debt. '+
  (debt===0?"You are fully rested - keep it up.":
   "Recover by adding 30-60 minutes a night and one longer catch-up sleep; "+
   "avoid trying to repay it all in one night. Chronic debt blunts fat loss, "+
   "muscle gain, hunger control and training performance.")+'</p>');});

if(tool==="fasting")onCalc(function(f){
 var protocol=val(f,"protocol"),wake=val(f,"wake")||"07:00";
 var fastH={"16:8":16,"18:6":18,"14:10":14,"20:4":20}[protocol]||16;
 var parts=wake.split(":"),start=(+parts[0])*60+(+parts[1])+60; // first meal 1h after wake
 var end=start+(24-fastH)*60;
 function fmt(m){m=((m%1440)+1440)%1440;var h=Math.floor(m/60),mm=m%60;
  return (h<10?"0":"")+h+":"+(mm<10?"0":"")+mm;}
 out('<p class="big">'+fmt(start)+' - '+fmt(end)+'</p><p>Your '+protocol+
  ' eating window (first meal 1 hour after waking). Outside it: water, black coffee/tea. '+
  'Break the fast with protein. Fasting is a scheduling tool - total calories and protein still decide results.</p>');});

if(tool==="1rm")onCalc(function(f){
 var w=num(f,"weight"),reps=num(f,"reps");
 var one=w*(1+reps/30);
 var rows=[100,95,90,85,80,75,70,65,60].map(function(p){
  return "<tr><td>"+p+"%</td><td>"+r1(one*p/100)+" kg</td></tr>";}).join("");
 out('<p class="big">'+r1(one)+' kg</p><p>Estimated one-rep max (Epley). Training loads:</p>'+
  "<table>"+rows+"</table><p>Estimates get less accurate above ~10 reps.</p>");});

if(tool==="split")onCalc(function(f){
 var days=+val(f,"days"),goal=val(f,"goal");
 var plans={2:["Full body A (squat focus)","Full body B (hinge focus)"],
  3:["Push","Pull","Legs"],4:["Upper (strength)","Lower (strength)","Upper (volume)","Lower (volume)"],
  5:["Push","Pull","Legs","Upper","Arms + weak points"],
  6:["Push","Pull","Legs","Push","Pull","Legs"]};
 var plan=plans[days]||plans[3];
 var note=goal==="strength"?"Main lift 3-5 reps, accessories 6-10.":
          goal==="fatloss"?"8-15 reps, short rests, finish with 10 min conditioning.":
          "6-12 reps, 2-3 min rests, add weight or reps weekly.";
 out("<ol>"+plan.map(function(d){return "<li><b>"+d+"</b></li>";}).join("")+"</ol><p>"+note+
  ' Need a place to train? <a href="/gyms-in-bahrain/">Browse gyms</a>.</p>');});

var EXERCISES={
 chest:["Barbell bench press","Incline dumbbell press","Push-ups","Cable fly","Dips"],
 back:["Deadlift","Pull-ups / lat pulldown","Barbell row","Seated cable row","Face pulls"],
 legs:["Squat","Romanian deadlift","Leg press","Walking lunges","Calf raises"],
 shoulders:["Overhead press","Lateral raises","Rear-delt fly","Arnold press","Shrugs"],
 arms:["Barbell curl","Incline dumbbell curl","Triceps pushdown","Overhead extension","Hammer curls"],
 core:["Plank","Hanging leg raises","Cable crunch","Dead bug","Russian twists"],
 glutes:["Hip thrust","Bulgarian split squat","Cable kickback","Glute bridge","Sumo deadlift"]};
if(tool==="exercise-builder")onCalc(function(f){
 var muscle=val(f,"muscle"),level=val(f,"level");
 var list=EXERCISES[muscle]||EXERCISES.chest;
 var sets=level==="beginner"?"2-3 sets x 8-12":level==="advanced"?"4-5 sets x 6-12":"3-4 sets x 8-12";
 out("<ol>"+list.map(function(e){return "<li><b>"+e+"</b> - "+sets+"</li>";}).join("")+
  "</ol><p>Rest 60-120s between sets. Add a rep or a little weight each week.</p>");});

if(tool==="home-workout")onCalc(function(f){
 var mins=+val(f,"minutes"),level=val(f,"level"),focus=val(f,"focus");
 var moves={full:["Squats","Push-ups","Glute bridge","Plank","Mountain climbers"],
  upper:["Push-ups","Pike push-ups","Chair dips","Superman pulls","Plank shoulder taps"],
  lower:["Squats","Reverse lunges","Glute bridge","Calf raises","Wall sit"],
  cardio:["Jumping jacks","High knees","Burpees (or step-backs)","Mountain climbers","Skater hops"]}[focus];
 var rounds=mins<=15?2:mins<=30?3:4;
 var work=level==="beginner"?"30s work / 30s rest":level==="advanced"?"50s work / 10s rest":"40s work / 20s rest";
 out('<p class="big">'+rounds+' rounds</p><p>'+work+" per move:</p><ol>"+
  moves.map(function(m){return "<li>"+m+"</li>";}).join("")+
  '</ol><p>Use the <a href="/fitpulse-timer/">FitPulse timer</a> to run it.</p>');});

if(tool==="warmup")onCalc(function(f){
 var focus=val(f,"focus"),mins=+val(f,"minutes");
 var warm={full:["2 min brisk walk / bike","Arm circles + band pull-aparts","Bodyweight squats x10","Hip openers","Inchworms x5"],
  upper:["Band pull-aparts x15","Arm circles","Scap push-ups x10","Light cable rows","Empty-bar press x10"],
  lower:["2 min bike","Leg swings","Bodyweight squats x12","Glute bridges x12","Walking lunges x8/leg"],
  recovery:["5 min easy walk","Box breathing 4-4-4-4","Cat-cow x8","90/90 hip switches","Full-body stretch, 30s each"]}[focus];
 out("<ol>"+warm.map(function(m){return "<li>"+m+"</li>";}).join("")+"</ol><p>About "+mins+
  " minutes. Warm up to raise temperature and rehearse the movement - not to fatigue.</p>");});

function quizScore(f,names){
 var total=0,max=0;
 names.forEach(function(n){var el=f.elements[n];if(el){total+=+el.value;max+=3;}});
 return {total:total,max:max,pct:max?Math.round(total/max*100):0};}
if(tool==="gym-readiness")onCalc(function(f){
 var s=quizScore(f,["q1","q2","q3","q4","q5"]);
 var verdict=s.pct>=80?"Ready. Pick a gym and start this week.":
  s.pct>=55?"Almost there - a trial week will settle it.":
  "Start small: home workouts + daily walks for 2 weeks, then join.";
 out('<p class="big">'+s.pct+'%</p><p><b>'+verdict+'</b></p><p>'+
  '<a href="/gyms-in-bahrain/">Browse gyms near you</a> or try the '+
  '<a href="/home-workout/">home workout planner</a>.</p>');});
if(tool==="daily-check")onCalc(function(f){
 var s=quizScore(f,["sleep","energy","soreness","mood","hydration"]);
 var verdict=s.pct>=75?"Green light - train as planned.":
  s.pct>=50?"Amber - train, but cut volume/intensity ~30%.":
  "Red - rest, walk, hydrate, sleep. Tomorrow will be better.";
 out('<p class="big">'+s.pct+'%</p><p><b>'+verdict+'</b></p>');});

if(tool==="fitpulse"){
 var display=$("[data-timer-display]"),phaseEl=$("[data-timer-phase]");
 var timer=null,state=null;
 function beep(freq,dur){try{var ctx=beep.ctx||(beep.ctx=new(window.AudioContext||window.webkitAudioContext)());
  var o=ctx.createOscillator(),g=ctx.createGain();o.frequency.value=freq||880;
  o.connect(g);g.connect(ctx.destination);g.gain.value=0.15;o.start();
  setTimeout(function(){o.stop();},dur||180);}catch(e){}}
 function fmt(s){var m=Math.floor(s/60),ss=s%60;return (m<10?"0":"")+m+":"+(ss<10?"0":"")+ss;}
 function buildQueue(f){
  var mode=val(f,"mode"),rounds=+val(f,"rounds")||8,
      work=+num(f,"work")||20,rest=+num(f,"rest")||10,q=[];
  if(mode==="emom"){for(var i=1;i<=rounds;i++)q.push({label:"EMOM minute "+i,secs:60});}
  else if(mode==="amrap"){q.push({label:"AMRAP - as many rounds as possible",secs:rounds*60});}
  else{for(var r=1;r<=rounds;r++){q.push({label:"Work - round "+r,secs:work});
        if(r<rounds)q.push({label:"Rest",secs:rest});}}
  return q;}
 function tick(){
  if(!state)return;
  if(state.left<=0){
   state.idx++;
   if(state.idx>=state.queue.length){stop("Done! Great work.");beep(1320,400);return;}
   state.left=state.queue[state.idx].secs;beep(880,200);}
  if(display)display.textContent=fmt(state.left);
  if(phaseEl)phaseEl.textContent=state.queue[state.idx].label;
  state.left--;}
 function stop(msg){if(timer)clearInterval(timer);timer=null;state=null;
  if(phaseEl)phaseEl.textContent=msg||"Ready";
  if(display)display.textContent="00:00";}
 onCalc(function(f){stop();state={queue:buildQueue(f),idx:0,left:0};
  state.left=state.queue[0].secs;beep(660,150);tick();timer=setInterval(tick,1000);});
 var pauseBtn=$("[data-timer-pause]"),resetBtn=$("[data-timer-reset]");
 if(pauseBtn)pauseBtn.addEventListener("click",function(){
  if(timer){clearInterval(timer);timer=null;pauseBtn.textContent="Resume";}
  else if(state){timer=setInterval(tick,1000);pauseBtn.textContent="Pause";}});
 if(resetBtn)resetBtn.addEventListener("click",function(){stop("Ready");});
}

if(tool==="find-my-gym"){
 var results=$("[data-gym-results]"),gyms=[];
 fetch("/assets/gyms.json").then(function(r){return r.json();}).then(function(d){
  gyms=d;render(gyms.slice(0,24));}).catch(function(){
  if(results)results.innerHTML="<p>Could not load gym list. Browse <a href='/gyms-in-bahrain/'>gyms in Bahrain</a>.</p>";});
 function render(list){
  if(!results)return;
  results.innerHTML=list.length?list.map(function(g){
   return '<article class="card"><div class="card-body"><h3><a href="'+g.url+'">'+g.name+
    '</a></h3><p class="card-place">'+g.place+"</p><p class='card-price'>"+
    (g.price||"Price on request - ask on WhatsApp")+"</p></div></article>";}).join("")
   :"<p>No gyms match - try widening your filters.</p>";
  var c=$("[data-result-count]");if(c)c.textContent=list.length+" gyms";}
 onCalc(function(f){
  var country=val(f,"country"),type=val(f,"type"),q=(val(f,"query")||"").toLowerCase();
  render(gyms.filter(function(g){
   return(!country||g.country===country)&&(!type||g.type.toLowerCase().indexOf(type)>-1)&&
    (!q||(g.name+" "+g.place).toLowerCase().indexOf(q)>-1);}).slice(0,60));});
}

var FOODS=[
["Chicken breast (cooked)",165,31,"nonveg"],["Egg (whole)",143,13,"nonveg"],
["Whey protein (scoop)",120,24,"veg"],["Greek yogurt",97,9,"veg"],
["Paneer",265,18,"veg"],["Tofu",76,8,"veg"],["Lentils / dal (cooked)",116,9,"veg"],
["Chickpeas (cooked)",164,9,"veg"],["Soya chunks (dry)",345,52,"veg"],
["Tuna (canned in water)",132,28,"nonveg"],["Salmon",208,20,"nonveg"],
["Lean beef",250,26,"nonveg"],["Milk (whole)",61,3.2,"veg"],["Cottage cheese",98,11,"veg"],
["Peanut butter",588,25,"veg"],["Almonds",579,21,"veg"],["Oats (dry)",389,17,"veg"],
["White rice (cooked)",130,2.7,"veg"],["Brown rice (cooked)",112,2.6,"veg"],
["Whole wheat bread",247,13,"veg"],["Banana",89,1.1,"veg"],["Apple",52,0.3,"veg"],
["Dates",282,2.5,"veg"],["Hummus",166,8,"veg"],["Avocado",160,2,"veg"],
["Sweet potato",86,1.6,"veg"],["Potato",77,2,"veg"],["Quinoa (cooked)",120,4.4,"veg"],
["Pasta (cooked)",158,5.8,"veg"],["Cheddar cheese",402,25,"veg"],
["Protein bar (typical)",350,30,"veg"],["Shrimp",99,24,"nonveg"],
["Turkey breast",135,30,"nonveg"],["Kidney beans (cooked)",127,8.7,"veg"],
["Edamame",121,11,"veg"],["Skyr",63,11,"veg"],["Labneh",150,6,"veg"],
["Falafel",333,13,"veg"],["Chicken shawarma wrap",550,35,"nonveg"],
["Grilled fish (hamour)",120,22,"nonveg"],["Mutton (lean, cooked)",294,25,"nonveg"]];
if(tool==="food-explorer"){
 var res=$("[data-food-results]");
 function renderFoods(list){
  if(!res)return;
  res.innerHTML="<table><tr><th>Food (per 100g)</th><th>kcal</th><th>Protein</th><th>Type</th></tr>"+
   list.map(function(f){return "<tr><td>"+f[0]+"</td><td>"+f[1]+"</td><td>"+f[2]+
    " g</td><td>"+(f[3]==="veg"?"Vegetarian":"Non-veg")+"</td></tr>";}).join("")+"</table>"+
   '<p class="fine">Typical values - check labels for exact numbers.</p>';}
 renderFoods(FOODS);
 onCalc(function(f){
  var q=(val(f,"query")||"").toLowerCase(),type=val(f,"type"),sort=val(f,"sort");
  var list=FOODS.filter(function(x){return(!q||x[0].toLowerCase().indexOf(q)>-1)&&
   (!type||x[3]===type);});
  if(sort==="protein")list=list.slice().sort(function(a,b){return b[2]-a[2];});
  if(sort==="calories")list=list.slice().sort(function(a,b){return a[1]-b[1];});
  renderFoods(list);});
}

if(tool==="meal-planner")onCalc(function(f){
 var kcal=num(f,"calories")||2000,protein=num(f,"protein")||150,diet=val(f,"diet");
 var veg=diet==="veg";
 var meals=[
  ["Breakfast",0.25,veg?"Greek yogurt / paneer bhurji + oats + banana":"Eggs (3) + oats + banana"],
  ["Lunch",0.35,veg?"Dal + rice + sabzi + curd, or tofu stir-fry + quinoa":
                    "Grilled chicken / fish + rice + salad + hummus"],
  ["Snack",0.15,veg?"Whey shake + handful of almonds":"Whey shake + dates"],
  ["Dinner",0.25,veg?"Soya chunks / chickpea curry + roti + vegetables":
                    "Lean beef / tuna / chicken + potato + vegetables"]];
 out("<table><tr><th>Meal</th><th>kcal</th><th>Protein</th><th>Idea</th></tr>"+
  meals.map(function(m){return "<tr><td><b>"+m[0]+"</b></td><td>"+r0(kcal*m[1])+
   "</td><td>"+r0(protein*m[1])+" g</td><td>"+m[2]+"</td></tr>";}).join("")+
  "</table><p>Swap any meal for an equal-protein alternative from the "+
  '<a href="/food-explorer/">Food Explorer</a>. Hit protein first, calories second.</p>');});

if(tool==="fitquest"){
 var QUESTS=["Walk 8,000 steps","Train: full-body session","Hit your protein target",
  "No sugary drinks today","Sleep 7.5+ hours","10 min mobility / stretching",
  "Train: push or upper body","Meal-prep tomorrow's lunch","Walk 10,000 steps",
  "Train: legs","Try a new high-protein recipe","Active recovery: swim or cycle",
  "Train: pull or full body","Plan next week's training"];
 var listEl=$("[data-quest-list]");
 function renderQuests(){
  var done={};try{done=JSON.parse(localStorage.getItem("tfb_quest")||"{}");}catch(e){}
  if(!listEl)return;
  listEl.innerHTML=QUESTS.map(function(q,i){
   return '<label style="display:block;padding:.45rem 0"><input type="checkbox" name="quest_day" data-quest="'+i+
    '"'+(done[i]?" checked":"")+"> Day "+(i+1)+": "+q+"</label>";}).join("")+
   '<p><b>'+Object.keys(done).filter(function(k){return done[k];}).length+" / "+QUESTS.length+
   " quests complete</b></p>";
  listEl.querySelectorAll("[data-quest]").forEach(function(cb){
   cb.addEventListener("change",function(){
    var d={};try{d=JSON.parse(localStorage.getItem("tfb_quest")||"{}");}catch(e){}
    d[cb.getAttribute("data-quest")]=cb.checked;
    localStorage.setItem("tfb_quest",JSON.stringify(d));renderQuests();});});}
 renderQuests();
}

if(tool==="consistency"){
 var el=$("[data-consistency]");
 function load(){try{return JSON.parse(localStorage.getItem("tfb_checkins")||"[]");}catch(e){return[];}}
 function render(){
  var days=load(),today=new Date(),html="",streak=0;
  for(var i=13;i>=0;i--){var d=new Date(today);d.setDate(today.getDate()-i);
   var key=d.toISOString().slice(0,10),done=days.indexOf(key)>-1;
   html+='<span class="tag" style="'+(done?"background:#d7f2e4;color:#0c5c40":"")+'">'+
    key.slice(5)+(done?" ✓":"")+"</span>";}
  var sorted=days.slice().sort().reverse(),cursor=new Date();
  for(var j=0;j<sorted.length;j++){var k=cursor.toISOString().slice(0,10);
   if(sorted[j]===k){streak++;cursor.setDate(cursor.getDate()-1);}
   else if(j===0){cursor.setDate(cursor.getDate()-1);
    if(sorted[j]===cursor.toISOString().slice(0,10)){streak++;cursor.setDate(cursor.getDate()-1);}
    else break;}else break;}
  if(el)el.innerHTML="<p>Last 14 days:</p><p>"+html+"</p><p><b>Current streak: "+
   streak+" day(s)</b> &middot; total check-ins: "+days.length+"</p>";}
 render();
 var btn=$("[data-checkin-btn]");
 if(btn)btn.addEventListener("click",function(){
  var days=load(),key=new Date().toISOString().slice(0,10);
  if(days.indexOf(key)===-1)days.push(key);
  localStorage.setItem("tfb_checkins",JSON.stringify(days));render();});
}
})();
