'use strict';
const byId = id => document.getElementById(id);
const sports = {squash:'Squash',tennis:'Tennis',badminton:'Badminton',table_tennis:'Table tennis',padel:'Padel',pickleball:'Pickleball'};
const statuses = {active:'Confirmed active',review:'Needs checking',closed:'Closed or moved',unverified:'Unverified'};
let venues = [], filtered = [], limit = 40, map, mapReady = false, loadVersion = 0, pulseTimer;
const collection = (records) => ({type:'FeatureCollection',features:records.map(v => ({
  type:'Feature',geometry:{type:'Point',coordinates:[v.lon,v.lat]},properties:{id:v.id,status:v.status}
}))});
const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)').matches;
for (const [key, label] of Object.entries(sports)) byId('sport').add(new Option(label,key));
for (const [key, label] of Object.entries(statuses)) byId('status').add(new Option(label,key));
function mapFailed() { byId('map-error').hidden = false; }
try {
  map = new maplibregl.Map({container:'map',style:'https://demotiles.maplibre.org/style.json',center:[-25,32],zoom:1,projection:{type:'globe'}});
  map.addControl(new maplibregl.NavigationControl(),'bottom-right');
  map.on('error', () => { if (!mapReady) mapFailed(); });
  map.on('load', () => {
    map.setProjection({type:'globe'});
    map.addSource('venues',{type:'geojson',data:collection(filtered),cluster:true,clusterRadius:45,clusterMaxZoom:13});
    map.addLayer({id:'clusters',type:'circle',source:'venues',filter:['has','point_count'],paint:{'circle-color':'#263d5d','circle-radius':17,'circle-stroke-color':'#89c9ff','circle-stroke-width':1}});
    map.addLayer({id:'counts',type:'symbol',source:'venues',filter:['has','point_count'],layout:{'text-field':['get','point_count_abbreviated'],'text-size':12},paint:{'text-color':'#fff'}});
    map.addLayer({id:'pins',type:'circle',source:'venues',filter:['!', ['has','point_count']],paint:{'circle-radius':7,'circle-color':['match',['get','status'],'active','#55d899','review','#ffbf69','closed','#ff717e','#dce5f5'],'circle-stroke-color':'#111b2e','circle-stroke-width':2}});
    map.addSource('activity',{type:'geojson',data:collection([])});
    map.addLayer({id:'activity',type:'circle',source:'activity',paint:{'circle-radius':18,'circle-color':'#67c9ff','circle-opacity':0.32,'circle-stroke-color':'#67c9ff','circle-stroke-width':2}});
    map.on('click','pins',e => {
      const venue = filtered.find(v => v.id === e.features[0].properties.id);
      if (venue) showVenue(venue);
    });
    map.on('click','clusters',async e => {
      const feature = e.features[0];
      const zoom = await map.getSource('venues').getClusterExpansionZoom(feature.properties.cluster_id);
      map.easeTo({center:feature.geometry.coordinates,zoom,duration:reducedMotion ? 0 : 500});
    });
    mapReady = true;
    byId('map-error').hidden = true;
  });
} catch { mapFailed(); }
function pulse(records) {
  if (!mapReady || !records.length) return;
  clearTimeout(pulseTimer);
  map.getSource('activity').setData(collection(records));
  pulseTimer = setTimeout(() => map.getSource('activity').setData(collection([])), 1000);
}
function showVenue(venue) {
  const panel = byId('detail');
  const heading = document.createElement('h2');
  heading.textContent = venue.name;
  const address = document.createElement('p');
  address.textContent = venue.address || [venue.locality,venue.country].filter(Boolean).join(', ') || 'Street address unavailable';
  const verification = document.createElement('p');
  verification.textContent = [statuses[venue.status],venue.checked && 'Checked ' + venue.checked,venue.approximate && 'Approximate pin'].filter(Boolean).join(' · ');
  const directions = document.createElement('a');
  directions.href = 'https://www.google.com/maps/dir/?api=1&destination=' + encodeURIComponent(venue.address || venue.lat + ',' + venue.lon);
  directions.textContent = 'Directions';
  const close = document.createElement('button');
  close.textContent = 'Close details';
  close.onclick = () => { panel.hidden = true; };
  panel.replaceChildren(heading, address, verification, directions, document.createTextNode(' '), close);
  if (venue.address && navigator.clipboard) {
    const copy = document.createElement('button');
    copy.textContent = 'Copy address';
    copy.onclick = async () => {
      try { await navigator.clipboard.writeText(venue.address); copy.textContent = 'Address copied'; }
      catch { copy.textContent = 'Select the address to copy it'; }
    };
    panel.append(' ',copy);
  }
  for (const [label, value] of [['Source',venue.source],['Website',venue.website]]) {
    if (!/^https?:\/\//i.test(value || '')) continue;
    const link = document.createElement('a');
    link.href = value;
    link.textContent = label;
    panel.append(' · ',link);
  }
  if (/^https:\/\//i.test(venue.photo || '') && venue.photoCredit) {
    const image = document.createElement('img');
    image.src = venue.photo;
    image.alt = venue.name;
    const credit = document.createElement('p');
    credit.textContent = venue.photoCredit;
    panel.append(document.createElement('hr'), image, credit);
  }
  panel.hidden = false;
  if (mapReady) map.flyTo({center:[venue.lon,venue.lat],zoom:15,duration:reducedMotion ? 0 : 900});
  pulse([venue]);
}
function renderList() {
  byId('count').textContent = filtered.length.toLocaleString() + ' of ' + venues.length.toLocaleString() + ' venues';
  byId('results').replaceChildren(...filtered.slice(0,limit).map(v => {
    const item = document.createElement('li');
    const button = document.createElement('button');
    button.textContent = [v.name,v.locality,v.sports.map(s => sports[s]).join(', '),statuses[v.status]].filter(Boolean).join(' · ');
    button.onclick = () => showVenue(v);
    item.append(button);
    return item;
  }));
  byId('more').hidden = filtered.length <= limit;
}
function applyFilters() {
  const terms = byId('query').value.trim().toLowerCase().split(/\s+/);
  const sport = byId('sport').value;
  const status = byId('status').value;
  filtered = venues.filter(v => {
    const searchable = [v.name,v.address,v.locality,v.country].join(' ').toLowerCase();
    return (!sport || v.sports.includes(sport)) && (!status || v.status === status) && terms.every(term => searchable.includes(term));
  });
  limit = 40;
  renderList();
  if (mapReady) map.getSource('venues').setData(collection(filtered));
}
async function getJSON(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error('HTTP ' + response.status);
  return response.json();
}
async function loadSelectedRegion() {
  const version = ++loadVersion;
  const selector = byId('region');
  byId('coverage').textContent = 'Loading ' + selector.selectedOptions[0].textContent + '…';
  try {
    const data = await getJSON(selector.value);
    if (version !== loadVersion) return;
    venues = [...new Map(data.venues.map(venue => [venue.id,venue])).values()];
    byId('coverage').textContent = data.label + ' · ' + venues.length.toLocaleString() + ' venues';
  } catch {
    if (version !== loadVersion) return;
    venues = [];
    byId('coverage').textContent = 'This dataset could not be loaded.';
  }
  byId('detail').hidden = true;
  applyFilters();
}
byId('filters').onsubmit = event => { event.preventDefault(); applyFilters(); if (byId('query').value.trim()) pulse(filtered.slice(0,12)); };
for (const id of ['sport','status']) byId(id).onchange = applyFilters;
byId('region').onchange = loadSelectedRegion;
byId('more').onclick = () => { limit += 40; renderList(); };
byId('reset').onclick = () => mapReady && map.easeTo({center:[-25,32],zoom:1,duration:reducedMotion ? 0 : 600});
setInterval(() => {
  if (byId('demo').checked && filtered.length) pulse([filtered[Math.floor(Math.random() * filtered.length)]]);
},2500);
getJSON('./data/manifest.json').then(manifest => {
  for (const dataset of manifest.datasets) byId('region').add(new Option(dataset.label,'./data/' + dataset.file));
  return loadSelectedRegion();
}).catch(() => { byId('coverage').textContent = 'The dataset index could not be loaded.'; });
