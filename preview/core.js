// Pure functions shared by the UI and its fixture checks.
export const norm=s=>String(s??'').toLowerCase().replace(/[^a-z0-9]+/g,' ').trim();
export const indicators={enterococcus:'Enterococcus',e_coli:'E. coli',fecal_coliform:'Fecal coliform',total_coliform:'Total coliform'};
const distance=(a,b)=>{const m=Array.from({length:a.length+1},(_,i)=>i);for(let j=1;j<=b.length;j++){let prev=m[0];m[0]=j;for(let i=1;i<=a.length;i++){const old=m[i];m[i]=Math.min(m[i]+1,m[i-1]+1,prev+(a[i-1]===b[j-1]?0:1));prev=old}}return m[a.length]};
export function searchStations(stations,query,limit=16){
 const q=norm(query).replace('ocean beach sf','ocean beach san francisco'),qt=q.split(' ').filter(Boolean),generic=new Set(['beach','state','park','ca','california','the','main','ocean']),specific=qt.filter(t=>!generic.has(t));
 if(!q)return [];
 return stations.flatMap(s=>{const names=[norm(s.name),norm(s.beach_name)],location=norm([s.city,s.county].join(' ')),nameTokens=new Set(names.join(' ').split(' ')),all=new Set([...nameTokens,...location.split(' ')]),hasBeach=qt.some(t=>['beach','state','park'].includes(t));let score=0,kind='';
 if(q===String(s.id)||names.includes(q)){score=100;kind='Exact name or ID'}
 else if(specific.length&&names.some(n=>n.includes(q))){score=97;kind='Beach name'}
 else if(qt.every(t=>all.has(t))||(hasBeach&&qt.filter(t=>t!=='beach').every(t=>all.has(t))&&['main','ocean'].some(t=>nameTokens.has(t)))){
  if(hasBeach&&!qt.some(t=>['beach','main','ocean'].includes(t)&&nameTokens.has(t)))return [];
  if(hasBeach&&specific.length&&!specific.some(t=>nameTokens.has(t))&&!(q.includes('ocean beach')&&names.some(n=>n.includes('ocean beach')))&&!(q.includes('main beach')&&nameTokens.has('main')))return [];
  score=specific.some(t=>nameTokens.has(t))||(hasBeach&&['main','ocean'].some(t=>nameTokens.has(t)))?90:75;kind=score===90?'Name and location':'Location match';
 }
 else if(!hasBeach&&specific.length&&location.includes(q)){score=75;kind='Location match'}
 else{const candidates=[...nameTokens].filter(t=>!generic.has(t)&&t.length>=4);if(!specific.length||qt.some(t=>['main','ocean'].includes(t))&&!qt.some(t=>nameTokens.has(t)&&['main','ocean'].includes(t)))return [];
 if(!specific.every(t=>t.length>=4&&candidates.some(c=>distance(t,c)<=Math.max(1,Math.floor(t.length*.16)))))return [];score=45;kind='Spelling suggestion'}
 return score?[{s,score,kind}]:[]}).sort((a,b)=>b.score-a.score||String(a.s.beach_name).localeCompare(String(b.s.beach_name))||String(a.s.id).localeCompare(String(b.s.id))).slice(0,limit);
}
export function nearbyStations(stations,lat,lon,limit=12){
 if(!Number.isFinite(lat)||!Number.isFinite(lon))return[];
 const rad=x=>x*Math.PI/180;
 return stations.filter(s=>Number.isFinite(s.latitude)&&Number.isFinite(s.longitude)).map(s=>{const dlat=rad(s.latitude-lat),dlon=rad(s.longitude-lon),a=Math.sin(dlat/2)**2+Math.cos(rad(lat))*Math.cos(rad(s.latitude))*Math.sin(dlon/2)**2;return {s,distance:6371*2*Math.asin(Math.sqrt(Math.min(1,a))),kind:'Nearby monitoring station'}}).sort((a,b)=>a.distance-b.distance).filter(r=>r.distance<=80).slice(0,limit);
}
export function formatTime(value){if(!value||!Number.isFinite(Date.parse(value)))return 'Unavailable';return new Intl.DateTimeFormat('en-US',{dateStyle:'medium',timeStyle:'short',timeZone:'America/Los_Angeles'}).format(new Date(value))+' PT'}
export function formatDate(value){if(!value||!/^\d{4}-\d{2}-\d{2}$/.test(value))return 'No accepted data';return new Intl.DateTimeFormat('en-US',{dateStyle:'medium',timeZone:'UTC'}).format(new Date(value+'T00:00:00Z'))}
export function ageDays(value,today=new Date()){if(!value||!/^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(value))return null;const p=new Intl.DateTimeFormat('en-CA',{timeZone:'America/Los_Angeles',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(today);const get=t=>p.find(x=>x.type===t).value;return Math.max(0,Math.floor((Date.parse(get('year')+'-'+get('month')+'-'+get('day')+'T00:00:00Z')-Date.parse(value+'T00:00:00Z'))/86400000))}
export function rowObjects(rows,columns){return rows.map(r=>Object.fromEntries(columns.map((k,i)=>[k,r[i]])))}
export function comparable(rows,ind,unit,method,start,end){return rows.filter(r=>r.indicator===ind&&r.unit===unit&&r.method===method&&(!start||r.sample_date>=start)&&(!end||r.sample_date<=end))}
export function latestPull(manifest){const values=[manifest.historical?.retrieved_at,manifest.ceden?.retrieved_at,manifest.advisories?.retrieved_at];return values.every(x=>x&&Number.isFinite(Date.parse(x)))?values.sort((a,b)=>Date.parse(a)-Date.parse(b)).at(-1):null}
export function updates(previous,current){if(!previous)return [];const out=[];if(current.history_latest&&(!previous.history_latest||current.history_latest>previous.history_latest))out.push('Newer BeachWatch sampling date available');if(current.ceden_latest&&(!previous.ceden_latest||current.ceden_latest>previous.ceden_latest))out.push('Newer separately reported CEDEN observation');return out}
