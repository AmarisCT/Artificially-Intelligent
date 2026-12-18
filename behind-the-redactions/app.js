(function(){
"use strict";
var CL={soviet:"Soviet cybernetics",mt:"Machine translation",info:"Information and intelligence",psi:"Evaluating psi research"};
var COLOR={soviet:"#e3c07a",mt:"#8fb8d8",info:"#a9d18f",psi:"#d08fb0"};
var LAB={doc:"From the source",rep:"Reported",our:"Our reading",spec:"Speculation"};
var D=[],P=[],T=[],byId={},active=null,filter=null;
function h(tag,attrs){var e=document.createElement(tag);if(attrs)for(var k in attrs){if(k==="class")e.className=attrs[k];else if(k.slice(0,2)==="on")e.addEventListener(k.slice(2),attrs[k]);else e.setAttribute(k,attrs[k]);}
 for(var i=2;i<arguments.length;i++){var c=arguments[i];if(c==null)continue;if(Array.isArray(c))c.forEach(function(x){e.append(x)});else e.append(c);}return e;}
function ns(tag,attrs){var e=document.createElementNS("http://www.w3.org/2000/svg",tag);for(var k in attrs)e.setAttribute(k,attrs[k]);return e;}
function ext(u){return h("a",{href:u,rel:"noopener"},"")}
function tag(l){return h("span",{class:"tag "+l},LAB[l])}
function getJ(u){return fetch(u).then(function(r){if(!r.ok)throw new Error(u);return r.json();});}
Promise.all([getJ("data/documents.json"),getJ("data/people.json"),getJ("data/threads.json")]).then(function(r){
 D=r[0].documents;P=r[1].people;T=r[2].threads;
 D.forEach(function(d){byId[d.id]=d;d.kind="doc"});P.forEach(function(p){byId[p.id]=p;p.kind="person"});
 buildFilters();buildGraph();buildThreads();buildDocs();
 var hs=location.hash.replace("#","");if(hs&&byId[hs])select(hs);
}).catch(function(e){document.getElementById("graph").textContent="The data could not be loaded. Reload the page, or read the data files directly."});
function buildFilters(){var box=document.getElementById("filters");
 function btn(k,l){var b=h("button",{class:"chip",type:"button","aria-pressed":String(filter===k)},l);b.addEventListener("click",function(){filter=(filter===k?null:k);buildFilters();buildGraph();});return b;}
 box.textContent="";box.append(btn(null,"All themes"));Object.keys(CL).forEach(function(k){box.append(btn(k,CL[k]))});
 box.firstChild.setAttribute("aria-pressed",String(filter===null));}
function buildGraph(){var g=document.getElementById("graph");g.textContent="";
 var keys=Object.keys(CL).filter(function(k){return !filter||filter===k});
 var W=900,colW=W/keys.length,pos={},nodes=[];
 keys.forEach(function(k,ci){var items=D.filter(function(d){return d.cluster===k}).concat(P.filter(function(p){return p.cluster===k}));
  items.forEach(function(n,i){pos[n.id]={x:colW*ci+colW/2+((i%2)?colW*.2:-colW*.2),y:60+i*46};nodes.push(n);});});
 var H=Math.max.apply(null,Object.keys(pos).map(function(k){return pos[k].y}))+50;
 var svg=ns("svg",{viewBox:"0 0 "+W+" "+H,role:"group","aria-label":"People and documents grouped by theme"});
 keys.forEach(function(k,ci){var t=ns("text",{x:colW*ci+colW/2,y:20,"text-anchor":"middle",fill:COLOR[k],"font-size":13});t.textContent=CL[k];svg.append(t);});
 var eg=ns("g",{});svg.append(eg);
 nodes.forEach(function(n){var links=n.kind==="person"?n.docs.concat(n.related):[];links.forEach(function(o){if(pos[o]&&(n.kind==="person"&&(byId[o].kind==="doc"||n.id<o))){var a=pos[n.id],b=pos[o];eg.append(ns("line",{class:"edge","data-a":n.id,"data-b":o,x1:a.x,y1:a.y,x2:b.x,y2:b.y}));}});});
 nodes.forEach(function(n){var p=pos[n.id];
  var grp=ns("g",{class:"nd"+(active===n.id?" on":""),tabindex:"0",role:"button","aria-label":(n.kind==="doc"?"Document: ":"Person: ")+(n.title||n.name),transform:"translate("+p.x+","+p.y+")"});
  var shape=n.kind==="doc"?ns("rect",{class:"sh",x:-9,y:-9,width:18,height:18,stroke:COLOR[n.cluster]}):ns("circle",{class:"sh",r:11,stroke:COLOR[n.cluster]});
  var lab=(n.title||n.name);if(lab.length>34)lab=lab.slice(0,32)+"…";
  var t=ns("text",{x:0,y:26,"text-anchor":"middle"});t.textContent=lab;
  grp.append(shape,t);
  grp.addEventListener("click",function(){select(n.id)});
  grp.addEventListener("keydown",function(e){if(e.key==="Enter"||e.key===" "){e.preventDefault();select(n.id)}});
  svg.append(grp);});
 g.append(svg);
 var key=h("p",{class:"note"},"Circles are people. Squares are documents. Lines join a person to the documents that name them and to related people.");g.append(key);}
function select(id){active=id;location.replace("#"+id);buildGraph();
 document.querySelectorAll(".edge").forEach(function(e){if(e.dataset.a===id||e.dataset.b===id)e.classList.add("hi")});
 var n=byId[id],pn=document.getElementById("panel");pn.textContent="";if(!n)return;
 if(n.kind==="person")pn.append(personCard(n));else pn.append(docCard(n));}
function jump(id){return h("button",{type:"button",onclick:function(){select(id)}},byId[id]?(byId[id].title||byId[id].name):id);}
function personCard(p){var c=h("div",{class:"card"},h("h3",null,p.name),h("p",{class:"sub"},[p.role,p.years].filter(Boolean).join(" · ")));
 c.append(h("div",{class:"fact"},tag("doc"),p.fromDocument));
 if(p.outside)c.append(h("div",{class:"fact"},tag("rep"),p.outside));
 if(p.works&&p.works.length)c.append(h("div",{class:"fact"},h("b",null,"Studied and compiled: "),p.works.join("; ")));
 if(p.sources.length)c.append(h("div",{class:"srcs"},p.sources.map(function(s){var a=h("a",{href:s.url,rel:"noopener"},s.title);return a;})));
 var ln=[];p.docs.forEach(function(d){ln.push(jump(d))});p.related.forEach(function(r){if(byId[r])ln.push(jump(r))});
 if(ln.length)c.append(h("p",{class:"note"},"Connected:"),h("div",{class:"links"},ln));return c;}
function docCard(d){var c=h("div",{class:"card"},h("h3",null,d.title),h("p",{class:"sub"},[d.by,d.date,d.pages?d.pages+" pp.":null].filter(Boolean).join(" · ")));
 c.append(h("div",{class:"fact"},tag("our"),d.summary));
 if(d.released)c.append(h("p",{class:"note"},d.released));if(d.note)c.append(h("p",{class:"note"},d.note));
 if(d.url)c.append(h("div",{class:"srcs"},h("a",{href:d.url,rel:"noopener"},"Open the document")));
 var ps=P.filter(function(p){return p.docs.indexOf(d.id)>-1});
 if(ps.length)c.append(h("p",{class:"note"},"People named:"),h("div",{class:"links"},ps.map(function(p){return jump(p.id)})));return c;}
function buildThreads(){var box=document.getElementById("threadbox");box.textContent="";var cur=0,step=0;
 var tabs=h("div",{class:"tabs",role:"tablist"}),body=h("div",{});
 function draw(){tabs.textContent="";T.forEach(function(t,i){var b=h("button",{type:"button",role:"tab","aria-selected":String(i===cur)},t.title);b.addEventListener("click",function(){cur=i;step=0;draw()});tabs.append(b)});
  body.textContent="";var t=T[cur];body.append(h("p",{class:"note"},t.blurb));
  t.steps.slice(0,step+1).forEach(function(s,i){var st=h("div",{class:"step"},tag(s.label),s.text);
   if(s.ref&&byId[s.ref])st.append(" ",h("button",{type:"button",class:"btn",onclick:function(){select(s.ref);document.getElementById("map").scrollIntoView()}},"Open "+(byId[s.ref].title||byId[s.ref].name)));body.append(st);});
  if(step<t.steps.length-1)body.append(h("button",{type:"button",class:"btn",onclick:function(){step++;draw()}},"Next step ("+(step+2)+" of "+t.steps.length+")"));
  else body.append(h("p",{class:"note"},"End of thread."));}
 box.append(tabs,body);draw();}
function buildDocs(){var ul=document.getElementById("doclist");D.forEach(function(d){
 var li=h("li",{id:d.id,style:"border-left-color:"+COLOR[d.cluster]},h("b",null,d.title),h("small",null,[d.by,d.date,CL[d.cluster]].filter(Boolean).join(" · ")),h("span",null,d.summary));
 if(d.url)li.append(" ",h("a",{href:d.url,rel:"noopener"},"Source"));ul.append(li);});}
})();
