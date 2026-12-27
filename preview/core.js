import {candidateRows} from './surf-candidates.js';
// Pure functions shared by the UI and its fixture checks.
export const norm=s=>String(s??'').toLowerCase().replace(/['’]/g,'').replace(/[^a-z0-9]+/g,' ').trim();
export const indicators={enterococcus:'Enterococcus',e_coli:'E. coli',fecal_coliform:'Fecal coliform',total_coliform:'Total coliform'};
const distance=(a,b)=>{const m=Array.from({length:a.length+1},(_,i)=>i);for(let j=1;j<=b.length;j++){let prev=m[0];m[0]=j;for(let i=1;i<=a.length;i++){const old=m[i];m[i]=Math.min(m[i]+1,m[i-1]+1,prev+(a[i-1]===b[j-1]?0:1));prev=old}}return m[a.length]};
export function searchStations(stations,query,limit=Infinity){
 const raw=norm(query);const aliases=relatedSurfSpots(query);if(aliases.length){const seen=new Set();return aliases.flatMap(spot=>surfStationRows(stations,spot)).filter(r=>!seen.has(r.s.id)&&seen.add(r.s.id)).slice(0,limit)}
 const q=raw.replace('ocean beach sf','ocean beach san francisco'),qt=q.split(' ').filter(Boolean),generic=new Set(['beach','state','park','ca','california','the','main','ocean']),specific=qt.filter(t=>!generic.has(t));
 if(!q)return [];
 return stations.flatMap(s=>{const names=[norm(s.name),norm(s.beach_name)],location=norm([s.city,s.county].join(' ')),nameTokens=new Set(names.join(' ').split(' ')),all=new Set([...nameTokens,...location.split(' ')]),hasBeach=qt.some(t=>['beach','state','park'].includes(t));let score=0,kind='';
 if(q===String(s.id)||names.includes(q)){score=100;kind='Exact name or ID'}
 else if(names.some(n=>n.includes(q))){score=97;kind='Beach name'}
 else if(qt.every(t=>all.has(t))||(hasBeach&&qt.filter(t=>t!=='beach').every(t=>all.has(t))&&['main','ocean'].some(t=>nameTokens.has(t)))){
  if(hasBeach&&!qt.some(t=>['beach','main','ocean'].includes(t)&&nameTokens.has(t)))return [];
  if(hasBeach&&specific.length&&!specific.some(t=>nameTokens.has(t))&&!(q.includes('ocean beach')&&names.some(n=>n.includes('ocean beach')))&&!(q.includes('main beach')&&nameTokens.has('main')))return [];
  score=specific.some(t=>nameTokens.has(t))||(hasBeach&&['main','ocean'].some(t=>nameTokens.has(t)))?90:75;kind=score===90?'Name and location':'Location match';
 }
 else if(!hasBeach&&specific.length&&location.includes(q)){score=75;kind='Location match'}
 else{const candidates=[...nameTokens].filter(t=>!generic.has(t)&&t.length>=4);if(!specific.length||qt.some(t=>['main','ocean'].includes(t))&&!qt.some(t=>nameTokens.has(t)&&['main','ocean'].includes(t)))return [];
 if(!specific.every(t=>t.length>=4&&candidates.some(c=>distance(t,c)<=Math.max(1,Math.floor(t.length*.16)))))return [];score=45;kind='Spelling suggestion'}
 return score?[{s,score,kind}]:[]}).sort((a,b)=>b.score-a.score||String(a.s.beach_name).localeCompare(String(b.s.beach_name))||(newestSample(b.s)?.date||'').localeCompare(newestSample(a.s)?.date||'')||String(a.s.id).localeCompare(String(b.s.id))).slice(0,limit);
}
// A separately curated surf-name layer, not station identities or safety claims.
export const surfSpots=[
 {id:'mavericks',title:'Mavericks · Half Moon Bay / Pillar Point',names:['Mavericks','Mavs','Maverick’s','Mavericks Beach','Mavericks Half Moon Bay','Mavericks Pillar Point'],description:'Mavericks is an offshore reef break by Pillar Point. Station Pillar Point #8 is documented near Mavericks Beach onshore; the other listed stations monitor Pillar Point Harbor. None establishes conditions at the offshore break.',areas:[{beach:'Pillar Point Harbor',county:'San Mateo'}],preferred:'Pillar Point #8',sources:[['California Fish & Wildlife · Mavericks reef','https://wildlife.ca.gov/Conservation/Marine/MPAs/Montara-Pillar-Point/1000'],['Harbor District · shoreline station map','https://www.smharbor.com/files/3ad31cf0c/2022_08_17_Item_8_Att_1_Pillar%2BPoint%2BHarbor%2BBeaches%2BStormwater%2BRunoff%2BImplementation%2BPlan.pdf#page=12'],['San Mateo County · current advisories','https://smchealth.org/beach-and-creek-updates/']]},
 {id:'avenues-redondo',title:'The Avenues · Redondo / Torrance',names:['The Avenues','Avenues','The Avenues Redondo','Avenues Redondo','Redondo Avenues','The Avenues Torrance','Avenues Torrance','The Avenues South Bay','Torrance Beach The Avenues'],description:'The surf nickname The Avenues refers to the Avenue beach accesses in South Redondo Beach toward Torrance. These are related beach monitoring areas, not verified measurements at an individual avenue or surf break.',areas:[{beach:'Redondo Beach',county:'Los Angeles'},{beach:'Torrance Beach',county:'Los Angeles'}],sources:[['LA County Beaches · Redondo Beach','https://beaches.lacounty.gov/redondo-beach/'],['Dive N’ Surf · local surf names','https://scarlet-buttercup-5wrx.squarespace.com/you-1'],['LA County Public Health · current advisories','https://publichealth.lacounty.gov/phcommon/public/eh/water_quality/beach_grades.cfm/']]},
 {id:'avenues-sf',title:'The Avenues · San Francisco (Ocean Beach)',names:['The Avenues','Avenues','The Avenues SF','Avenues SF','The Avenues San Francisco','Avenues San Francisco','SF Avenues'],description:'The Avenues also refers to the Sunset District neighborhood near Ocean Beach. These are San Francisco Ocean Beach monitoring stations, not a specific surf break or street access.',areas:[{beach:'Ocean Beach',county:'San Francisco'}],sources:[['San Francisco Travel · Sunset District','https://www.sftravel.com/neighborhoods/sunset-district'],['SFPUC · beach water quality map','https://webapps.sfpuc.org/sapps/beachesandbay.html']]},
 {id:'trestles',title:'Trestles · San Onofre',names:['Trestles','Lower Trestles','Upper Trestles','Lowers','Uppers'],description:'Trestles is a surf area associated with San Onofre State Beach. The directory contains related monitoring locations, not a verified station at every break.',areas:[{beach:'San Onofre State Beach',county:'San Diego'}],sources:[['California State Parks · San Onofre','https://www.parks.ca.gov/?page_id=647']]},
 {id:'san-onofre-breaks',title:'Old Man’s / Dogpatch · San Onofre',names:['Old Man’s','Old Mans','Dogpatch','Dog Patch','Old Mans San Onofre','Dogpatch San Onofre'],description:'Old Man’s and Dogpatch are surf areas at San Onofre State Beach. These are broader official beach monitoring stations, not a measurement at a named surf break.',areas:[{beach:'San Onofre State Beach',county:'San Diego'}],sources:[['California State Parks · San Onofre','https://www.parks.ca.gov/?page_id=647']]},
 {id:'huntington-pier',title:'Huntington Beach Pier',names:['Huntington Beach Pier','Huntington Pier','HB Pier'],description:'Huntington Beach Pier is in Huntington City Beach. The stations listed monitor the broader city beach; verify the individual station location.',areas:[{beach:'Huntington City Beach',county:'Orange'}],sources:[['Visit Huntington Beach · Huntington City Beach','https://www.surfcityusa.com/things-to-do/beaches/huntington-city-beach/']]},
 {"id":"linda-mar","title":"Linda Mar · Pacifica","names":["Linda Mar","Linda Mar Beach","Lindy"],"description":"This recognized surf area is associated with Pacifica State Beach. Listed stations monitor the related shoreline area, not necessarily the individual surf break.","areas":[{"beach":"Pacifica State Beach","county":"San Mateo"}],"sources":[["City of Pacifica · Pacifica State Beach","https://www.cityofpacifica.org/departments/parks-beaches-recreation/parks-and-beaches-locations-maps-safety-guides/pacifica-state-beach"]]},
 {"id":"hmb-jetty","title":"The Jetty · Half Moon Bay","names":["Half Moon Bay Jetty","The Jetty Half Moon Bay","HMB Jetty","Surfers Beach Jetty"],"description":"This recognized surf area is associated with Surfers Beach. Listed stations monitor the related shoreline area, not necessarily the individual surf break.","areas":[{"beach":"Surfers Beach","county":"San Mateo"}],"sources":[["Visit Half Moon Bay · Surfers’ Beach","https://www.visithalfmoonbay.org/places/surfers-beach/"]]},
 {"id":"steamer","title":"Steamer Lane · Santa Cruz","names":["Steamer Lane","Steamers Lane","The Lane Santa Cruz","The Lane"],"description":"This recognized surf area is associated with Lighthouse Beach. Listed stations monitor the related shoreline area, not necessarily the individual surf break.","areas":[{"beach":"Lighthouse Beach","county":"Santa Cruz"}],"sources":[["Visit Santa Cruz County · Lighthouse Point","https://www.santacruz.org/listings/lighthouse-point/"]]},
 {"id":"hendrys","title":"Hendry’s Beach · Santa Barbara","names":["Hendry's","Hendry’s Beach","Hendrys Beach"],"description":"This recognized surf area is associated with Arroyo Burro. Listed stations monitor the related shoreline area, not necessarily the individual surf break.","areas":[{"beach":"Arroyo Burro","county":"Santa Barbara"}],"sources":[["Santa Barbara County · Arroyo Burro","https://www.countyofsb.org/cd-parks-arroyo-burro-beach"]]},
 {"id":"el-porto","title":"El Porto · Manhattan Beach","names":["El Porto","El Porto Beach","Porto"],"description":"This recognized surf area is associated with Manhattan Beach. Listed stations monitor the related shoreline area, not necessarily the individual surf break.","areas":[{"beach":"Manhattan Beach","county":"Los Angeles"}],"sources":[["LA County Beaches · Manhattan Beach","https://beaches.lacounty.gov/manhattan-beach/"]]},
 {"id":"malibu-first","title":"Malibu / Surfrider · Malibu","names":["Malibu First Point","First Point Malibu","First Point Surfrider","Malibu Surfrider","First Point","Surfrider","The Bu"],"description":"This recognized surf area is associated with Surfrider Beach / Malibu Lagoon State Beach. Listed stations monitor the related shoreline area, not necessarily the individual surf break.","areas":[{"beach":"Surfrider Beach","county":"Los Angeles"},{"beach":"Malibu Lagoon State Beach","county":"Los Angeles"}],"sources":[["California State Parks · Malibu Pier","https://parks.ca.gov/?page_id=25617"]]},
 {"id":"wedge","title":"The Wedge · Newport Beach","names":["The Wedge","Newport Wedge","Wedge Newport Beach","Wedge"],"description":"This recognized surf area is associated with Newport Beach. Listed stations monitor the related shoreline area, not necessarily the individual surf break.","areas":[{"beach":"Newport Beach","county":"Orange"}],"sources":[["Visit Newport Beach · The Wedge","https://visitnewportbeach.com/beaches-and-parks/the-wedge/"]]},
 {"id":"blackies","title":"Blackies · Newport Beach","names":["Blackies","Blackie's","Blackies Newport Beach"],"description":"This recognized surf area is associated with Newport Beach. Listed stations monitor the related shoreline area, not necessarily the individual surf break.","areas":[{"beach":"Newport Beach","county":"Orange"}],"sources":[["Surfline · Blackies spot guide","https://www.surfline.com/surf-report/blackies/584204204e65fad6a7709115/spot-guide"]]},
 {"id":"cardiff-reef","title":"Cardiff Reef · Cardiff State Beach","names":["Cardiff Reef","Cardiff Reef Beach"],"description":"This recognized surf area is associated with Cardiff State Beach. Listed stations monitor the related shoreline area, not necessarily the individual surf break.","areas":[{"beach":"Cardiff State Beach","county":"San Diego"}],"sources":[["California State Parks · Cardiff State Beach","https://parks.ca.gov/?page_id=656"]]},
 {id:'burnout',title:'Burnout · South Redondo / Torrance',names:['Burnout','Burnout Redondo','Burnout Beach'],description:'A locally recognized beach break near the Avenues. These are related Redondo/Torrance monitoring areas, not a dedicated station at the break.',areas:[{beach:'Redondo Beach',county:'Los Angeles'},{beach:'Torrance Beach',county:'Los Angeles'}],sources:[['Dive N’ Surf · local surf names','https://scarlet-buttercup-5wrx.squarespace.com/you-1'],['LA County Beaches · Redondo Beach','https://beaches.lacounty.gov/redondo-beach/']]},
 {id:'coal-oil',title:'Sands / Devereux · Coal Oil Point',names:['Sands','Sands Beach','Sands UCSB','Devereux','Devereux Beach','Devereux UCSB'],description:'Sands and Devereux are known surf areas around UCSB West Campus and Coal Oil Point. The broader related monitoring location is Coal Oil Point; a sample does not measure each break.',areas:[{beach:'Coal Oil Point',county:'Santa Barbara'}],sources:[['UCSB · Isla Vista beaches and surf breaks','https://evpla.as.ucsb.edu/beach-maps/'],['UCSB · Coal Oil Point Reserve','https://copr.nrs.ucsb.edu/about/']]},
 {id:'campus-point',title:'Campus Point · UCSB',names:['Campus Point','Campus Point UCSB'],description:'The Campus Point surf break is adjacent to UCSB. Goleta Beach and Isla Vista Beach are related monitored shorelines, not a verified station at the break itself.',areas:[{beach:'Goleta Beach',county:'Santa Barbara'},{beach:'Isla Vista Beach',county:'Santa Barbara'}],sources:[['UCSB · Isla Vista beaches and surf breaks','https://evpla.as.ucsb.edu/beach-maps/']]}

];
// The CSV inventory is deliberately not promoted to the source-verified alias map.
export const candidateSpots=candidateRows.map(([name,aliases,place,city,county,latitude,longitude,source],i)=>({
 id:'candidate-'+i,title:name+' · '+(city||county),names:[name,...aliases],candidate:true,latitude,longitude,county,areas:[],sources:[],
 description:'Unverified surf-name suggestion from the contributed list. '+(place?'Reported area: '+place+'. ':'')+(Number.isFinite(latitude)&&Number.isFinite(longitude)?'Approximate position only; nearby official stations may not represent this break.':'No verified position or monitoring station mapping yet. Search by official beach name or county instead.')
}));
export const surfSuggestions=[...new Set([...surfSpots,...candidateSpots].flatMap(spot=>spot.names))];
export function lookupSurfSpots(stations,query){
 const curated=relatedSurfSpots(query);if(curated.length)return curated;
 const q=norm(query);if(!q)return[];
 // Prefer directly named official monitoring locations to unverified aliases.
 if(stations.some(s=>[s.name,s.beach_name].some(x=>norm(x)===q)))return[];
 return candidateSpots.filter(s=>s.names.some(n=>norm(n)===q));
}
export function candidateStationRows(stations,spot){
 if(!spot.candidate||!Number.isFinite(spot.latitude)||!Number.isFinite(spot.longitude))return[];
 const counties=spot.county.split('/').map(s=>norm(s.replace(/\s+line$/i,'')));
 return nearbyStations(stations.filter(s=>counties.includes(norm(s.county))),spot.latitude,spot.longitude,Infinity)
 .filter(r=>r.distance<=5).map(r=>({...r,kind:'Near approximate surf area · verify actual station'}));
}
export function zipCode(query){const m=String(query??'').trim().match(/^(\d{5})(?:-\d{4})?$/);return m?m[1]:null}
export function zipStationRows(stations,centers,query){
 const zip=zipCode(query),point=zip&&centers?.[zip];
 if(!Array.isArray(point)||point.length!==2||!point.every(Number.isFinite))return null;
 return nearbyStations(stations,point[0],point[1],Infinity).map(r=>({...r,kind:'Distance from approximate ZIP area'}));
}
export function relatedSurfSpots(query){const q=norm(query);return q?surfSpots.filter(spot=>spot.names.some(name=>norm(name)===q)):[]}
export function surfStationRows(stations,spot){return stations.filter(s=>spot.areas.some(a=>norm(a.beach)===norm(s.beach_name)&&norm(a.county)===norm(s.county))).map(s=>{const preferred=spot.preferred&&norm(spot.preferred)===norm(s.name);return {s,score:preferred?100:80,kind:preferred?'Documented shoreline station near Mavericks Beach · not offshore break':'Related beach area · verify station'}}).sort((a,b)=>b.score-a.score||(newestSample(b.s)?.date||'').localeCompare(newestSample(a.s)?.date||'')||(b.s.history_count||0)-(a.s.history_count||0)||String(a.s.id).localeCompare(String(b.s.id)))}
export const regions={'North Coast':['Humboldt','Mendocino','Sonoma'],'San Francisco Bay Area':['Marin','San Francisco','San Mateo','East Bay Parks District'],'Central Coast':['Santa Cruz','Monterey','San Luis Obispo','Santa Barbara'],'Southern California':['Ventura','Los Angeles','Long Beach City','Orange','San Diego']};
export function areaLabel(area){return !area?'Monitoring area not listed':['Long Beach City','East Bay Parks District'].includes(area)?area:area+' County'}
export function filterStations(stations,{region='',area='',status='',source=''}={}){return stations.filter(s=>(!region||regions[region]?.includes(s.county))&&(!area||s.county===area)&&(!status||s.status===status)&&(!source||(source==='beachwatch'?(s.history_count||0)>0:source==='ceden'?(s.ceden_reported_count||0)>0:source==='direct'?(s.direct_reported_count||0)>0:source==='fib'?(s.fib_reported_count||0)>0:source==='none'?!(s.history_count||s.fib_reported_count||s.direct_reported_count):true)))}
export function beachGroups(stations){const groups=new Map();for(const s of stations){const key=s.beach_id?'beach:'+s.beach_id:'station:'+s.id;let g=groups.get(key);if(!g){g={key,name:s.beach_name||s.name||'Unnamed monitoring location',stations:[],areas:new Set(),cities:new Set()};groups.set(key,g)}g.stations.push(s);if(s.county)g.areas.add(s.county);if(s.city)g.cities.add(s.city)}return [...groups.values()].map(g=>({...g,areas:[...g.areas].sort(),cities:[...g.cities].sort(),active:g.stations.filter(s=>s.status==='Active').length,ceden:g.stations.filter(s=>s.ceden_reported_count>0).length,fib:g.stations.filter(s=>s.fib_reported_count>0).length,direct:g.stations.filter(s=>s.direct_reported_count>0).length})).sort((a,b)=>a.name.localeCompare(b.name)||a.key.localeCompare(b.key))}
export function pageSlice(rows,shown,size=18){return {items:rows.slice(0,shown),remaining:Math.max(0,rows.length-shown),next:Math.min(rows.length,shown+size)}}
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
export function latestPull(manifest){const values=[manifest.historical?.retrieved_at,manifest.ceden?.retrieved_at,manifest.advisories?.retrieved_at,...(manifest.schema_version>=3?[manifest.fib?.retrieved_at]:[]),...(manifest.schema_version>=4?[manifest.direct?.retrieved_at]:[])];return values.every(x=>x&&Number.isFinite(Date.parse(x)))?values.sort((a,b)=>Date.parse(a)-Date.parse(b)).at(-1):null}
export function updates(previous,current){if(!previous)return [];const out=[];if(current.direct_latest&&(!previous.direct_latest||current.direct_latest>previous.direct_latest))out.push('Newer BeachWatch recent sampling date available');if(current.fib_latest&&(!previous.fib_latest||current.fib_latest>previous.fib_latest))out.push('Newer Safe to Swim sampling date available');if(current.history_latest&&(!previous.history_latest||current.history_latest>previous.history_latest))out.push('Newer BeachWatch sampling date available');return out}

// The latest available sample date is not current conditions. Keep source identity.
export function newestSample(s){return [{key:'direct',date:s.direct_latest,label:'BeachWatch recent'},{key:'fib',date:s.fib_latest,label:'Safe to Swim'},{key:'beachwatch',date:s.history_latest,label:'BeachWatch archive'}].filter(x=>x.date).sort((a,b)=>b.date.localeCompare(a.date))[0]||null}

// Only compare reported marine Enterococcus, using method/unit pairs verified
// against the approved ambient-water microbiology methods (40 CFR 136.3).
// This is a sample comparison, never a clearance or regulatory compliance determination.
export const SAMPLE_LIMIT=104;
export const RATING_LABELS={within:'Within health limit',recent:'Recently high bacteria',high:'High bacteria',stale:'Test results outdated',unknown:'Not enough data'};
const approvedPairs=new Set(['MPN/100 mL|Enterolert','MPN/100 mL|SM 9230 D','CFU/100 mL|EPA 1600','CFU/100 mL|SM 9230 C']);
export function compareSample(r){
 if(!approvedPairs.has(r.unit+'|'+r.method)||typeof r.value!=='number'||!Number.isFinite(r.value)||r.value<0)return null;
 const v=r.value,q=r.qualifier;
 if(q==='=')return v>SAMPLE_LIMIT?'high':'within';
 if((q==='<'||q==='<=')&&v<=SAMPLE_LIMIT)return 'within';
 if((q==='>'&&v>=SAMPLE_LIMIT)||(q==='>='&&v>SAMPLE_LIMIT))return 'high';
 return null; // qualifier crosses limit, presence-only, unsupported result
}
const ratingDate=(str,today)=>{if(typeof str!=='string'||!/^\d{4}-\d{2}-\d{2}$/.test(str)||!Number.isFinite(Date.parse(str)))return null;const d=new Intl.DateTimeFormat('en-CA',{timeZone:'America/Los_Angeles',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(today);const get=t=>d.find(x=>x.type===t).value;const days=(Date.parse(get('year')+'-'+get('month')+'-'+get('day'))-Date.parse(str))/86400000;return days>=0?days:null};
export function sampleRating(station,rows=station.direct_summary_rows??[],today=new Date()){
 const marine=['Open Coast','Sound, Bay, or Inlet'].includes(station.water_body_type);
 const result=(key,date=null,r=null,why='',recentDate=null)=>({key,label:RATING_LABELS[key],date,age:ratingDate(date,today),row:r,reason:why,recentDate});
 if(!marine)return result('unknown',null,null,'This comparison is only for monitored coastal marine areas.');
 const clean=rows.map(x=>Array.isArray(x)?{sample_date:x[0],value:x[1],qualifier:x[2],unit:x[3],method:x[4]}:x).filter(x=>x&&ratingDate(x.sample_date,today)!==null).sort((a,b)=>b.sample_date.localeCompare(a.sample_date));
 if(!clean.length){const date=station.direct_latest||station.history_latest||null;const age=ratingDate(date,today);return age!==null&&age>14?result('stale',date,null,'No recent comparable Enterococcus test available.'):result('unknown',date,null,'No comparable recent BeachWatch Enterococcus test available.')}
 const date=clean[0].sample_date,days=ratingDate(date,today),latest=clean.filter(x=>x.sample_date===date),classified=latest.map(row=>({row,status:compareSample(row)}));
 const high=classified.find(x=>x.status==='high'),allWithin=classified.every(x=>x.status==='within'),first=high?.row||classified.find(x=>x.status==='within')?.row||null;
 if(days>14)return result('stale',date,first,high?'The last reported test was high; it is now outdated.':'The last test is more than 14 days old.');
 if(high)return result('high',date,high.row,'A reported Enterococcus result on the latest test day was above the single-sample limit.');
 if(!allWithin)return result('unknown',date,null,'The latest test includes an unquantified, unsupported or inconclusive result.');
 // No averaging; only an earlier reported exceedance in the same method/unit
 // series during the 30 calendar days before today, distinct from latest day.
 const earlier=clean.find(x=>x.sample_date<date&&ratingDate(x.sample_date,today)<=30&&compareSample(x)==='high'&&latest.some(l=>l.method===x.method&&l.unit===x.unit));
 if(earlier)return result('recent',date,first,'Latest comparable test was within the limit, but a comparable result was high in the past 30 days.',earlier.sample_date);
 return result('within',date,first,'Reported Enterococcus results on the latest test day were at or below the single-sample limit.');
}
// Reported advisory with no end date is an unresolved report, NOT confirmed active.
// No record ever establishes clearance. Old or failed checks remain visibly unknown.
export function advisoryReports(station,data,today=new Date()){
 const area=data?.areas?.[station.county];const checked=area?.checked_at||null;
 const hours=checked?(today-Date.parse(checked))/3600000:Infinity;
 const reports=(data?.events??[]).filter(e=>!e.end_date&&e.county===station.county&&((e.station_id&&String(e.station_id)===String(station.id))||e.beach&&norm(e.beach)===norm(station.beach_name)||e.scope==='county')).sort((a,b)=>({'Closure':0,'Posting':1,'Rain':2}[a.type]??3)-({'Closure':0,'Posting':1,'Rain':2}[b.type]??3)||b.start_date.localeCompare(a.start_date));
 const exact=reports.filter(e=>String(e.station_id)===String(station.id)||e.scope==='county');
 return {reports:[...exact,...reports.filter(e=>!exact.includes(e))],exact,checked,stale:!area?.ok||!Number.isFinite(hours)||hours<0||hours>48};
}
