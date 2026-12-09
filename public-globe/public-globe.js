'use strict';
const byId = id => document.getElementById(id);
let venues = [], filtered = [], limit = 40, map, mapReady = false;
const collection = (records) => ({type:'FeatureCollection',features:records.map(v => ({
  type:'Feature',geometry:{type:'Point',coordinates:[v.lon,v.lat]},properties:{id:v.id}
}))});
const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)').matches;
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
    map.addLayer({id:'pins',type:'circle',source:'venues',filter:['!', ['has','point_count']],paint:{'circle-radius':7,'circle-color':'#ff87b9','circle-stroke-color':'#111b2e','circle-stroke-width':2}});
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
function showVenue(venue) {
  const panel = byId('detail');
  const heading = document.createElement('h2');
  heading.textContent = venue.name;
  const location = document.createElement('p');
  location.textContent = venue.location;
  const website = document.createElement('a');
  website.href = venue.website;
  website.textContent = 'Club website';
  const close = document.createElement('button');
  close.textContent = 'Close details';
  close.onclick = () => { panel.hidden = true; };
  panel.replaceChildren(heading, location, website, document.createTextNode(' '), close);
  panel.hidden = false;
  if (mapReady) map.flyTo({center:[venue.lon,venue.lat],zoom:15,duration:reducedMotion ? 0 : 900});
}
function renderList() {
  byId('count').textContent = filtered.length.toLocaleString() + ' of ' + venues.length.toLocaleString() + ' venues';
  byId('results').replaceChildren(...filtered.slice(0,limit).map(v => {
    const item = document.createElement('li');
    const button = document.createElement('button');
    button.textContent = [v.name,v.location].join(' · ');
    button.onclick = () => showVenue(v);
    item.append(button);
    return item;
  }));
  byId('more').hidden = filtered.length <= limit;
}
function applyFilters() {
  const terms = byId('query').value.trim().toLowerCase().split(/\s+/);
  filtered = venues.filter(v => {
    const searchable = (v.name + ' ' + v.location).toLowerCase();
    return terms.every(term => searchable.includes(term));
  });
  limit = 40;
  renderList();
  if (mapReady) map.getSource('venues').setData(collection(filtered));
}
const feed = 'https://raw.githubusercontent.com/yulunga/hitnscore-venue-directory/main/public-globe/clubs.json';
byId('filters').onsubmit = event => { event.preventDefault(); applyFilters(); };
byId('more').onclick = () => { limit += 40; renderList(); };
byId('reset').onclick = () => mapReady && map.easeTo({center:[-25,32],zoom:1,duration:reducedMotion ? 0 : 600});

async function loadClubs() {
  const response = await fetch(feed, {cache:'no-store'});
  if (!response.ok) throw new Error('Club feed unavailable');
  const rows = await response.json();
  venues = rows.flatMap((row, index) => {
    const location = row?.location;
    if (typeof row?.name !== 'string' || typeof location?.label !== 'string' ||
        !Number.isFinite(location.lat) || Math.abs(location.lat) > 90 ||
        !Number.isFinite(location.lon) || Math.abs(location.lon) > 180 ||
        typeof row.website !== 'string' || !/^https?:\/\//i.test(row.website)) return [];
    return [{id:String(index), name:row.name, location:location.label,
      lat:location.lat, lon:location.lon, website:row.website}];
  });
  byId('coverage').textContent = venues.length.toLocaleString() + ' club listings';
  applyFilters();
}

loadClubs().catch(() => { byId('coverage').textContent = 'Club listings are temporarily unavailable.'; });
