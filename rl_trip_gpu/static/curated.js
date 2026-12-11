(() => {
const select=document.getElementById('curated-guide'),list=document.getElementById('curated-list');
select.onchange=async()=>{list.replaceChildren();if(!select.value)return;try{const response=await fetch('/api/curated');if(!response.ok)throw Error('Guide unavailable');const all=await response.json(),guide=all[select.value];
const note=document.createElement('p');note.textContent=guide.note||'Choose one nearby cluster. Travel times, queues and opening hours can limit coverage.';list.append(note);
const groups=guide.regions||[...new Set(guide.places.map(p=>p.area))];
for(const area of groups){const button=document.createElement('button');button.type='button';button.className='secondary';button.textContent='Plan '+area;button.onclick=()=>{document.querySelector('[name=destination]').value=area;document.querySelector('[name=destination]').dispatchEvent(new Event('input',{bubbles:true}));document.querySelector('[name=destination]').scrollIntoView({behavior:'smooth'});};list.append(button);}
for(const p of guide.places||[]){const item=document.createElement('p');item.textContent=p.name+' — '+p.area+(p.price_status?.startsWith('Official published')?' · ₹'+p.fee+' / person':'')+' ';const a=document.createElement('a');a.textContent='Official reference';a.href=p.source;a.target='_blank';a.rel='noopener';item.append(a);list.append(item);}
const a=document.createElement('a');a.href=guide.source;a.textContent='Official destination guide';a.target='_blank';a.rel='noopener';list.append(a);
}catch(e){list.textContent=e.message;}};
})();