(() => {
"use strict";
const $ = (s, root=document) => root.querySelector(s);
const $$ = (s, root=document) => [...root.querySelectorAll(s)];
let toastTimer, activeProject="fichas", liveProjects=false;
const projects={
 fichas:{title:"Fichas Lumos",description:"Aplicación Android para notas y fotografías, con almacenamiento local.",status:"En desarrollo",current:"Captura fotográfica y almacenamiento ya validados; el diseño de interfaz está pendiente.",next:"Continuar la evolución visual y revisar su integración con el proyecto original.",decisions:["Mantener el funcionamiento independiente de la app instalada.","Priorizar HTML, CSS y JavaScript; usar adaptadores Android sólo cuando sean necesarios.","No mezclar el repositorio de Fichas Lumos con el repositorio del laboratorio."],limits:"Resumen inicial de demostración. La conexión con repositorios e historial real aún no está implementada."},
 lab:{title:"Lumos App Lab",description:"Laboratorio conversacional para crear, modificar y recuperar aplicaciones.",status:"En desarrollo",current:"Motor Python y adaptador Android existentes; se integra la interfaz móvil aprobada.",next:"Conectar proyectos, actividad y conversación con servicios reales.",decisions:["Python como tecnología principal.","HTML, CSS y JavaScript para la interfaz.","Chat como experiencia central; Proyectos y Actividad como vistas de apoyo.","Android como plataforma prioritaria."],limits:"Shell web local. No incluye todavía conexión de IA, sincronización ni estado duradero."}
};
function notify(message){const node=$("#toast");node.textContent=message;node.classList.add("visible");clearTimeout(toastTimer);toastTimer=setTimeout(()=>node.classList.remove("visible"),3000);}
function navigate(name){if(!["chat","projects","activity"].includes(name))return;$$("[data-screen]").forEach(section=>{const active=section.dataset.screen===name;section.classList.toggle("active",active);section.hidden=!active;});$$("[data-nav]").forEach(button=>{const active=button.dataset.nav===name;button.classList.toggle("selected",active);if(active)button.setAttribute("aria-current","page");else button.removeAttribute("aria-current");});window.scrollTo({top:0,behavior:"smooth"});history.replaceState(null,"","#"+name);}
function drafts(){let values=[];try{values=JSON.parse(sessionStorage.getItem("lumos-ui-drafts")||"[]");}catch(_){}const list=$("#drafts");list.replaceChildren();values.slice(0,4).forEach(value=>{const card=document.createElement("div"),text=document.createElement("span"),state=document.createElement("small");card.className="draft";text.textContent=value.text;state.textContent="Borrador local · no enviado al asistente";card.append(text,state);list.append(card);});}
function saveDraft(){const input=$("#message"),text=input.value.trim();if(!text){notify("Escribe una instrucción antes de guardarla.");input.focus();return;}let values=[];try{values=JSON.parse(sessionStorage.getItem("lumos-ui-drafts")||"[]");}catch(_){}values.unshift({text,createdAt:new Date().toISOString()});sessionStorage.setItem("lumos-ui-drafts",JSON.stringify(values.slice(0,8)));input.value="";drafts();notify("Borrador guardado en esta sesión. Aún no se ha enviado.");}
function prompt(text){navigate("chat");$("#message").value=text;$("#message").focus();}
function addText(parent,tag,text,className){const node=document.createElement(tag);if(className)node.className=className;node.textContent=text??"";parent.append(node);return node;}
function statusInfo(status){const values={planning:["Planificación","active"],active:["En desarrollo","active"],blocked:["Bloqueado","review"],paused:["Pausado","review"],completed:["Terminado","done"],archived:["Archivado","done"]};return values[status]||[status||"Sin estado","review"];}
function formatDate(value){if(!value)return"Sin fecha";const date=new Date(value);return Number.isNaN(date.getTime())?"Sin fecha":date.toLocaleDateString("es",{day:"numeric",month:"short",year:"numeric"});}
function renderLiveProjects(rows){
 liveProjects=true;
 Object.keys(projects).forEach(key=>delete projects[key]);
 const list=$("#project-list");list.replaceChildren();
 rows.forEach(item=>{
  const id=item.project_id,[label,state]=statusInfo(item.status);
  const current=item.current_task||"No hay una tarea actual registrada.";
  const next=item.next_action||"Definir el siguiente paso.";
  const decisions=[...(item.approvals||[]).map(value=>"Aprobación: "+JSON.stringify(value)),...(item.known_failures||[]).map(value=>"Incidencia conocida: "+JSON.stringify(value))];
  projects[id]={title:item.name,description:item.repository?"Repositorio: "+item.repository:"Proyecto registrado en Lumos App Lab.",status:label,current,next,decisions,limits:"Registro persistente local · revisión "+item.revision,live:true,revision:item.revision};
  const card=document.createElement("article");card.className="panel project-card";card.dataset.projectCard="";card.dataset.state=state;card.dataset.search=[item.name,item.repository,item.adapter_id,item.current_task,item.next_action].filter(Boolean).join(" ").toLocaleLowerCase("es");
  const top=addText(card,"div","","project-top"),appIcon=addText(top,"span","▤","app-icon"),status=addText(top,"span",label,"status");status.prepend(Object.assign(document.createElement("i"),{}));
  const eyebrow=addText(card,"p",(item.adapter_id||"PROYECTO").toUpperCase()+" · "+(item.branch||"SIN RAMA"),"eyebrow");
  addText(card,"h3",item.name);
  addText(card,"p",projects[id].description,"description");
  const currentBox=addText(card,"div","","current");addText(currentBox,"small","PUNTO ACTUAL");addText(currentBox,"p",current);
  const nextLine=addText(card,"p","","next");addText(nextLine,"b","↗ Siguiente:");nextLine.append(document.createTextNode(" "+next));
  const foot=addText(card,"div","","card-foot");addText(foot,"span","Actualizado: "+formatDate(item.updated_at));
  const summary=addText(foot,"button","Ver resumen →","link-button");summary.dataset.action="summary";summary.dataset.project=id;
  const button=addText(card,"button","Continuar proyecto →",state==="done"?"secondary full":"primary full");button.dataset.action="continue";button.dataset.project=id;
  list.append(card);
 });
 $("#notice-copy").textContent=rows.length?"Proyectos cargados desde SQLite local. La conexión de IA y la sincronización GitHub aún no están conectadas.":"Base SQLite conectada; todavía no hay proyectos guardados.";
 filterProjects();
}
function renderLiveActivity(items){
 const list=$("#activity-list");list.replaceChildren();
 if(!items.length){
  addText(list,"p","Aún no hay actividad registrada en SQLite local.","empty");
  $("#activity-note").textContent="Sin actividad registrada.";
  return;
 }
 items.forEach(item=>{
  const isEvidence=Object.prototype.hasOwnProperty.call(item,"evidence_id");
  const kind=isEvidence?(["test","device"].includes(item.kind)?"test":"change"):(/lesson|learning/i.test(item.event_type||"")?"lesson":/test|build/i.test(item.event_type||"")?"test":"change");
  const label=isEvidence?(item.kind+" · "+item.status):(item.event_type||"Actividad");
  const detail=isEvidence?JSON.stringify({source_commit:item.source_commit,environment:item.environment,toolchain:item.toolchain,report_uri:item.report_uri,artifact_sha256:item.artifact_sha256,details:item.details},null,2):JSON.stringify(item.payload||{},null,2);
  const card=addText(list,"article","","activity");card.dataset.activityItem="";card.dataset.kind=kind;
  const marker=addText(card,"span",kind==="test"?"✓":kind==="lesson"?"✦":"↗","marker "+(kind==="test"?"success":kind==="lesson"?"cyan":"violet"));
  const body=addText(card,"div","","activity-body"),meta=addText(body,"div","","activity-meta");
  addText(meta,"b",item.project_name||"Proyecto");
  addText(meta,"time",formatDate(item.occurred_at||item.created_at));
  addText(body,"h3",label);
  addText(body,"p",isEvidence?("Evidencia registrada: "+item.status):((item.payload||{}).finding||(item.payload||{}).summary||"Se registró un evento en el historial del proyecto."));
  const details=addText(body,"details"),summary=addText(details,"summary","Ver detalles y evidencia"),content=addText(details,"div",detail,"detail");
 });
 $("#activity-note").textContent="Historial cargado desde el registro local.";
}
async function loadWorkspaceData(){
 try{
  const health=await fetch("/healthz",{headers:{Accept:"application/json"}});
  if(!health.ok)throw new Error("Health check failed");
  $("#connection-label").textContent="API local conectada";
  $(".connection i").style.background="var(--green)";
  const [projectResponse,activityResponse]=await Promise.all([fetch("/api/projects",{headers:{Accept:"application/json"}}),fetch("/api/activity",{headers:{Accept:"application/json"}})]);
  if(!projectResponse.ok||!activityResponse.ok)throw new Error("Workspace API unavailable");
  const projectRows=await projectResponse.json(),activityRows=await activityResponse.json();
  if(!Array.isArray(projectRows)||!Array.isArray(activityRows))throw new Error("Workspace API returned an invalid response");
  // An empty live registry is authoritative: clear sample fixtures instead of
  // presenting demonstration projects or activity as if they were persisted.
  renderLiveProjects(projectRows);
  renderLiveActivity(activityRows);
 }catch(_){
  $("#connection-label").textContent="Interfaz local";
  $(".connection i").style.background="#e8b95c";
  $("#notice-copy").textContent="Datos de muestra. El registro local no está disponible; la IA y la sincronización aún no están conectadas.";
 }
}
function summary(id){const item=projects[id];if(!item)return;activeProject=id;$("#dialog-title").textContent=item.title;const root=$("#dialog-content");root.replaceChildren();const add=(tag,text)=>{const node=document.createElement(tag);node.textContent=text;root.append(node);return node;};add("p",item.description);add("p","Estado: "+item.status);add("h3","Punto actual");add("p",item.current);add("h3","Siguiente paso");add("p",item.next);add("h3","Decisiones y datos registrados");const list=add("ul","");item.decisions.forEach(text=>{const li=document.createElement("li");li.textContent=text;list.append(li);});add("h3","Alcance de esta vista");add("p",item.limits);$("#summary-dialog").showModal();}
async function continueProject(id){
 const item=projects[id];if(!item)return;activeProject=id;let message="Quiero continuar el proyecto "+item.title+". Recupera su contexto, decisiones, estado real y tareas pendientes; después propón el siguiente paso.";
 if(item.live){
  try{
   const response=await fetch("/api/projects/"+encodeURIComponent(id),{headers:{Accept:"application/json"}});
   if(!response.ok)throw new Error("Project resume failed");
   const state=await response.json(),p=state.project;
   const recent=state.events.slice(-8).map(event=>"- "+event.event_type+": "+JSON.stringify(event.payload)).join("\n");
   const evidence=state.evidence.slice(-6).map(row=>"- "+row.kind+" / "+row.status+" / commit "+(row.source_commit||"no indicado")+" / SHA-256 "+(row.artifact_sha256||"no indicado")).join("\n");
   message=["Quiero continuar este proyecto usando el estado persistido de Lumos. No inventes información que no esté registrada.",
    "Proyecto: "+p.name+" ("+p.project_id+")",
    "Repositorio: "+(p.repository||"no registrado"),
    "Rama: "+(p.branch||"no registrada"),
    "Commit base: "+(p.commit_sha||"no registrado"),
    "Contrato: v"+p.contract_version+" · Adaptador: "+(p.adapter_id||"sin seleccionar"),
    "Estado: "+p.status+" · Revisión del registro: "+p.revision,
    "Tarea actual: "+(p.current_task||"no registrada"),
    "Siguiente acción: "+(p.next_action||"no registrada"),
    "Aprobaciones: "+JSON.stringify(p.approvals),
    "Incidencias conocidas: "+JSON.stringify(p.known_failures),
    "Actividad reciente:\n"+(recent||"sin eventos"),
    "Evidencia reciente:\n"+(evidence||"sin evidencias"),
    "Primero confirma qué contexto y evidencias son suficientes; después propone el siguiente paso."].join("\n\n");
  }catch(_){notify("No se pudo recuperar el proyecto desde SQLite.");}
 }
 navigate("chat");$("#message").value=message;$("#message").focus();notify(item.live?"Estado persistido recuperado como borrador; aún no se ha enviado a IA.":"Contexto de ejemplo preparado. La recuperación automática se conectará al backend.");
}
function filterProjects(){const filter=$("[data-project-filter].selected")?.dataset.projectFilter||"all",query=$("#project-search").value.trim().toLocaleLowerCase("es");let count=0;$$("[data-project-card]").forEach(card=>{const state=filter==="all"||(filter==="active"&&card.dataset.state==="active")||(filter==="review"&&card.dataset.state==="review")||(filter==="done"&&card.dataset.state==="done");const text=((card.dataset.search||"")+" "+card.textContent).toLocaleLowerCase("es").includes(query);card.hidden=!(state&&text);if(state&&text)count++;});$("#project-count").textContent=count+(count===1?" proyecto"+(liveProjects?"":" de ejemplo"):" proyectos"+(liveProjects?"":" de ejemplo"));$("#projects-empty").hidden=count!==0;}
function filterActivity(kind){let count=0;$$("[data-activity-item]").forEach(item=>{const visible=kind==="all"||item.dataset.kind===kind;item.hidden=!visible;if(visible)count++;});if(!count)notify("No hay actividades para este filtro.");}
$$("[data-nav]").forEach(button=>button.addEventListener("click",()=>navigate(button.dataset.nav)));
$$("[data-prompt]").forEach(button=>button.addEventListener("click",()=>prompt(button.dataset.prompt)));
$("#save-draft").addEventListener("click",saveDraft);
$("#message").addEventListener("keydown",event=>{if((event.ctrlKey||event.metaKey)&&event.key==="Enter")saveDraft();});
$("#project-search").addEventListener("input",filterProjects);
$$("[data-project-filter]").forEach(button=>button.addEventListener("click",()=>{$$("[data-project-filter]").forEach(other=>{const selected=other===button;other.classList.toggle("selected",selected);other.setAttribute("aria-pressed",String(selected));});filterProjects();}));
$$("[data-activity-filter]").forEach(button=>button.addEventListener("click",()=>{$$("[data-activity-filter]").forEach(other=>{const selected=other===button;other.classList.toggle("selected",selected);other.setAttribute("aria-pressed",String(selected));});filterActivity(button.dataset.activityFilter);}));
document.addEventListener("click",event=>{const button=event.target.closest("[data-action]");if(!button)return;if(button.dataset.action==="summary")summary(button.dataset.project);if(button.dataset.action==="continue")void continueProject(button.dataset.project);});
$("#close-dialog").addEventListener("click",()=>$("#summary-dialog").close());
$("#dialog-continue").addEventListener("click",()=>{$("#summary-dialog").close();void continueProject(activeProject);});
$("#settings").addEventListener("click",()=>notify("Servicio de IA y sincronización: pendientes de conexión."));
$("#summary-dialog").addEventListener("click",event=>{if(event.target===$("#summary-dialog"))$("#summary-dialog").close();});
const initial=location.hash.slice(1);navigate(["projects","activity"].includes(initial)?initial:"chat");drafts();filterProjects();void loadWorkspaceData();
})();