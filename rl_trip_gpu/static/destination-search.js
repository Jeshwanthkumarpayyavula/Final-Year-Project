(() => {
const input=document.querySelector('[name=destination]'),box=document.getElementById('destination-directory');let timer,version=0;
function choose(name){input.value=name;input.dispatchEvent(new Event('input',{bubbles:true}));}
input.addEventListener('input',()=>{clearTimeout(timer);version++;const seq=version;box.replaceChildren();if(!input.value.trim())return;timer=setTimeout(async()=>{try{const r=await fetch('/api/attractions/search?q='+encodeURIComponent(input.value.trim()));if(!r.ok)throw Error('Directory unavailable');const data=await r.json();if(seq!==version)return;
const title=document.createElement('p');box.append(title);
if(data.kind==='destination'){
const picker=document.createElement('details');picker.className='attraction-picker';
const summary=document.createElement('summary');summary.textContent='Choose attractions ('+data.attractions.length+')';picker.append(summary);
title.textContent='Select up to 16 attractions in '+data.name+', '+data.state+'. Leave all unchecked for an automatic itinerary. The planner can suggest extra stops for longer trips.';picker.append(title);box.append(picker);
const count=document.createElement('p');count.className='hint';count.textContent='0 selected';picker.append(count);const list=document.createElement('div');list.className='directory-options';
for(const name of data.attractions){const label=document.createElement('label'),check=document.createElement('input');check.type='checkbox';check.name='selected_attraction';check.value=name;check.onchange=()=>{const chosen=list.querySelectorAll('input:checked').length;if(chosen>16){check.checked=false;count.textContent='Maximum 16 — deselect one before adding another.';}else count.textContent=chosen+' selected';};label.append(check,document.createTextNode(name));list.append(label);}picker.append(list);
}else{const options=data.destinations||data.suggestions||[];title.textContent=data.kind==='state'?'Choose a destination in '+data.name:options.length?'Matching destinations':'No workbook match. Existing curated/live lookup remains available.';for(const name of options){const b=document.createElement('button');b.type='button';b.className='secondary small';b.textContent=name;b.onclick=()=>choose(name);box.append(b);}}
}catch(e){if(seq===version)box.textContent=e.message;}},250);});
input.dispatchEvent(new Event('input'));
})();
