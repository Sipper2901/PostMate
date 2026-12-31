import { panel } from "./planner-ui.js";
export function distribute(people,tasks) {
  const counts=new Map(people.map(([id])=>[id,0]));
  const proposals=[];
  const open=tasks.filter(x=>!x.done);
  for(const x of open) for(const id of x.who) if(counts.has(id)) counts.set(id,counts.get(id)+1);
  for(const x of open) {
    if(x.who.length || !counts.size) continue;
    const [id,n]=[...counts].sort((a,b)=>a[1]-b[1])[0];
    counts.set(id,n+1);
    proposals.push([x.text,id]);
  }
  return {counts,proposals};
}

export function departure(time,minutes) {
  const [h,m]=time.split(":").map(Number);
  const start=h*60+m-Math.ceil(minutes);
  const clock=((start%1440)+1440)%1440;
  return (start<0 ? Math.floor(start/1440)+" d · " : "")+[Math.floor(clock/60),clock%60].map(n=>String(n).padStart(2,"0")).join(":");
}

export function priority(tasks,today) {
  const rank=x=>x.time==="now"?0:x.day && x.day<today?1:x.day===today?2:x.high?3:4;
  return tasks.filter(x=>!x.done).sort((a,b)=>rank(a)-rank(b) ||
    (a.day||"9999").localeCompare(b.day||"9999") || Number(!!b.high)-Number(!!a.high) ||
    (a.time||"99").localeCompare(b.time||"99"));
}

export function example(da) {
  const t=(dk,en)=>da?dk:en;
  const h={states:{},user:{id:"example"},config:{time_zone:"UTC"}};
  const today="2028-04-03";

  const people=[["a","Alex"],["b","Sam"]];
  return {sample:true,_hass:h,lang:!da,people:()=>people,me:()=>"a",turn:x=>x.who,who:id=>people.find(p=>p[0]===id)?.[1],
    data:{today,events:[{day:today,from:"16:30",title:t("Bibliotek","Library")}],
    tasks:[{day:today,time:"15:00",text:t("Pak bøger","Pack books"),who:["a"]},{day:today,text:t("Vand planter","Water plants"),who:[]}]}};
}

export function openPlanner(app) {
  const {section,node,t,input,live,advice}=panel(app._hass,app.lang?"My morning":"Min morgen",!app.lang, {app:"PostMate",sample:!!app.sample,start:["Tilknyt din bruger til en person, og giv en opgave en frist.","Link your account to a person and add a deadline to a task."],help:["Prøv at ændre rejsetid og buffer. Forslagene ændrer ikke kalenderen.","Try changing travel time and buffer. Suggestions leave your calendar unchanged."],demo:danish=>openPlanner(example(danish))});
  const {tasks,events,today}=app.data, people=app.people(), me=app.me();
  const brief=section(today,"day");
  const active=priority(tasks,today).map(x=>({...x,who:x.who.length?app.turn(x):[]}));
  const mine=active.filter(x=>x.who.includes(me));
  const first=mine[0];
  const free=active.find(x=>!x.who.length);
  const suggested=distribute(people,active).proposals[0];
  advice("post",[
    first && ["mine",first.text,[first.time==="now"?t("Haster","Urgent"):first.day && first.day<today?t("Frist overskredet","Overdue"):first.high?t("Høj prioritet","High priority"):t("Næste opgave","Next task"),first.day,first.time!=="now" && first.time].filter(Boolean).join(" · ")],
    suggested && ["team",free.text+" → "+app.who(suggested[1]),t("Første ledige opgave til personen med færrest åbne opgaver. Kun forslag.","First unassigned task to the person with fewest open tasks. Suggestion only.")],
  ],t("Ingen personlige eller ledige opgaver.","No personal or unassigned tasks."));
  const timed=mine.find(x=>x.day>=today && /^\d\d:\d\d$/.test(x.time));
  if(timed) {
    const reminder=section(t("Gør klar i tide","Get ready in time"),"reminder");
    const lead=input(reminder,t("Forberedelsestid (min.)","Preparation time (min)"),15,"number");
    lead.max="1440";
    live(reminder,()=>timed.text+" · "+timed.day+" "+timed.time+t(" · begynd "," · start ")+departure(timed.time,+lead.value));
  }
  node(brief,"p",me ? t("Mine åbne opgaver · ","My open tasks · ")+mine.length : t("Ingen tilknyttet person.","No linked person."));
  mine.forEach(x=>node(brief,"p",[x.day,x.time==="now"?t("Haster","Urgent"):x.time,x.text].filter(Boolean).join(" · ")));
  const travel=input(brief,t("Rejsetid i minutter","Travel minutes"),20,"number");
  const extra=input(brief,t("Ekstra minutter","Buffer minutes"),5,"number");
  const agenda=events.filter(e=>e.day===today);
  live(brief,()=>agenda.map(e=>!e.from||e.all_day ? e.title : e.from+" "+e.title+t(" · tag afsted "," · leave ")+departure(e.from,+travel.value+ +extra.value)).join("\n")||t("Ingen aftaler i dag.","No events today."));
  const box=section(t("Fordelingsforslag","Suggested assignments"),"box");
  node(box,"p",t("Fordeler ledige opgaver efter antal åbne opgaver. Ændrer ingen aftaler.","Balances unassigned tasks by open task count. No changes are applied."));
  const {counts,proposals}=distribute(people,active);
  for(const [id,name] of people) node(box,"p",name+" · "+counts.get(id));
  for(const [text,id] of proposals) node(box,"p",text+" → "+app.who(id));
  if(!people.length) node(box,"p",t("Tilføj personer i Home Assistant.","Add people in Home Assistant."));
}
