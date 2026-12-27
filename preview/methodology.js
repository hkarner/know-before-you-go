import {formatTime} from './core.js';
const node=document.querySelector('#provenance');
try{
 const r=await fetch('./dataset/manifest.json',{cache:'no-store',credentials:'omit'});if(!r.ok)throw Error();
 const m=await r.json();
 const rows=[['Recent BeachWatch',m.direct?.retrieved_at],['Historical BeachWatch',m.historical?.retrieved_at],['Supplementary Safe to Swim',m.fib?.retrieved_at],['CEDEN research archive',m.ceden?.retrieved_at],['Historical advisory archive',m.advisories?.retrieved_at]];
 const dl=document.createElement('dl');for(const [name,time] of rows){const dt=document.createElement('dt'),dd=document.createElement('dd');dt.textContent=name;dd.textContent=formatTime(time);dl.append(dt,dd)}node.replaceChildren(dl);
}catch{node.textContent='Published retrieval timestamps unavailable. Check official data sources.'}
