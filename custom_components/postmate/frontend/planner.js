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

export function openPlanner(app) {
  const {section,node,t,input,live}=panel(app._hass,app.lang?"My morning":"Min morgen",!app.lang);
  const {tasks,events,today}=app.data, people=app.people(), me=app.me();
  const brief=section(today);
  const active=tasks.filter(x=>!x.done).map(x=>({text:x.text,who:x.who.length?app.turn(x):[]}));
  const mine=active.filter(x=>x.who.includes(me));
  node(brief,"p",me ? t("Mine åbne opgaver · ","My open tasks · ")+mine.length : t("Ingen tilknyttet person.","No linked person."));
  mine.forEach(x=>node(brief,"p",x.text));
  const travel=input(brief,t("Rejsetid i minutter","Travel minutes"),20,"number");
  const extra=input(brief,t("Ekstra minutter","Buffer minutes"),5,"number");
  const agenda=events.filter(e=>e.day===today);
  live(brief,()=>agenda.map(e=>!e.from||e.all_day ? e.title : e.from+" "+e.title+t(" · tag afsted "," · leave ")+departure(e.from,+travel.value+ +extra.value)).join("\n")||t("Ingen aftaler i dag.","No events today."));
  const box=section(t("Fordelingsforslag","Suggested assignments"));
  node(box,"p",t("Fordeler ledige opgaver efter antal åbne opgaver. Ændrer ingen aftaler.","Balances unassigned tasks by open task count. No changes are applied."));
  const {counts,proposals}=distribute(people,active);
  for(const [id,name] of people) node(box,"p",name+" · "+counts.get(id));
  for(const [text,id] of proposals) node(box,"p",text+" → "+app.who(id));
  if(!people.length) node(box,"p",t("Tilføj personer i Home Assistant.","Add people in Home Assistant."));
}
