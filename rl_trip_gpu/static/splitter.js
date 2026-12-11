/* Integer paise throughout: no floating-point settlement drift. */
function splitExpenses(names, expenses) {
  names=names.map(n=>n.trim());
  if(!names.length || names.some(n=>!n) || new Set(names.map(n=>n.toLowerCase())).size!==names.length) throw Error('Enter unique traveller names, one per line.');
  if(!expenses.length) throw Error('Add at least one expense.');
  const paid=names.map(()=>0); let total=0;
  const ledger=expenses.map(e=>{
    const payer=names.findIndex(n=>n.toLowerCase()===e.payer.trim().toLowerCase());
    if(payer<0) throw Error('Every payer must match a traveller name.');
    if(!e.description.trim()) throw Error('Describe what each expense was for.');
    const parts=e.amount.trim().split('+');
    if(parts.some(p=>!/^\d+(\.\d{1,2})?$/.test(p.trim()))) throw Error('Use positive rupee amounts with up to two decimals, optionally joined by +.');
    const amount=parts.reduce((sum,p)=>{const [whole,fraction='']=p.trim().split('.');return sum+Number(whole)*100+Number(fraction.padEnd(2,'0'));},0);
    if(!Number.isSafeInteger(amount)||amount<=0||!Number.isSafeInteger(total+amount)) throw Error('Expense amount is invalid or too large.');
    paid[payer]+=amount;total+=amount;
    return {payer:names[payer],description:e.description.trim(),amount};
  });
  const base=Math.floor(total/names.length), remainder=total%names.length;
  const people=names.map((name,i)=>({name,paid:paid[i],share:base+(i<remainder?1:0),balance:paid[i]-base-(i<remainder?1:0)}));
  const debtors=people.filter(p=>p.balance<0).map(p=>({...p,left:-p.balance})).sort((a,b)=>b.left-a.left);
  const creditors=people.filter(p=>p.balance>0).map(p=>({...p,left:p.balance})).sort((a,b)=>b.left-a.left);
  const settlements=[];let i=0,j=0;
  while(i<debtors.length && j<creditors.length){const amount=Math.min(debtors[i].left,creditors[j].left);settlements.push({from:debtors[i].name,to:creditors[j].name,amount});debtors[i].left-=amount;creditors[j].left-=amount;if(!debtors[i].left)i++;if(!creditors[j].left)j++;}
  return {total,people,settlements,ledger,remainder};
}
if(typeof module!=='undefined') module.exports={splitExpenses};
if(typeof document!=='undefined') {
  const el=id=>document.getElementById(id), cash=p=>new Intl.NumberFormat('en-IN',{style:'currency',currency:'INR',minimumFractionDigits:2,maximumFractionDigits:2}).format(p/100);
  let result=null;
  function invalidate(){result=null;el('splitoutput').hidden=true;el('spliterror').textContent='';el('splitfeedback').textContent='';}
  function addRow(){const row=document.createElement('div');row.className='expense-row';for(const [field,title,placeholder] of [['payer','Who paid?','Traveller name'],['description','What / where?','Petrol, dinner, tickets…'],['amount','Amount (₹)','50+25+120']]){const label=document.createElement('label');label.textContent=title;const input=document.createElement('input');input.dataset.field=field;input.placeholder=placeholder;if(field==='amount')input.inputMode='text';input.addEventListener('input',invalidate);label.append(input);row.append(label);}const remove=document.createElement('button');remove.type='button';remove.className='secondary';remove.textContent='Remove';remove.onclick=()=>{row.remove();invalidate();};row.append(remove);el('expense-rows').append(row);invalidate();}
  el('splitnames').addEventListener('input',invalidate);el('add-expense').onclick=addRow;addRow();
  el('calculate-split').onclick=()=>{invalidate();try{const names=el('splitnames').value.split('\n').map(n=>n.trim()).filter(Boolean);const expenses=[...el('expense-rows').children].map(row=>Object.fromEntries([...row.querySelectorAll('input')].map(input=>[input.dataset.field,input.value])));result=splitExpenses(names,expenses);el('splittotal').textContent='Total trip expenditure: '+cash(result.total);el('splitrounding').textContent=result.remainder?'A few shares differ by ₹0.01. Extra paise are assigned in traveller entry order so everything balances exactly.':'Each person’s share: '+cash(result.people[0].share);el('splitpeople').replaceChildren();for(const p of result.people){const row=document.createElement('tr');for(const value of [p.name,cash(p.paid),cash(p.share),p.balance>0?'Receives '+cash(p.balance):p.balance<0?'Pays '+cash(-p.balance):'Settled']){const cell=document.createElement('td');cell.textContent=value;row.append(cell);}el('splitpeople').append(row);}el('settlements').replaceChildren();for(const s of result.settlements){const li=document.createElement('li');li.textContent=`${s.from} → ${s.to}: ${cash(s.amount)}`;el('settlements').append(li);}if(!result.settlements.length)el('settlements').textContent='Everyone is already settled.';el('splitoutput').hidden=false;}catch(e){el('spliterror').textContent=e.message;}};
  el('download-split').onclick=()=>{if(!result)return;const text=['TRIP EXPENSES',...result.ledger.map(e=>`${e.payer} | ${e.description} | ${cash(e.amount)}`),'',`Total: ${cash(result.total)}`,'Person | Paid | Fair share | Difference',...result.people.map(p=>`${p.name} | ${cash(p.paid)} | ${cash(p.share)} | ${p.balance>=0?'Receives':'Pays'} ${cash(Math.abs(p.balance))}`),'','SETTLEMENT',...result.settlements.map(s=>`${s.from} → ${s.to}: ${cash(s.amount)}`)].join('\n');const url=URL.createObjectURL(new Blob([text],{type:'text/plain;charset=utf-8'}));const a=document.createElement('a');a.href=url;a.download='trip-expense-split.txt';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
  el('use-split-total').onclick=()=>{if(!result)return;if(el('plan').hidden){el('splitfeedback').textContent='Build your trip first, then use this total in its feedback form.';return;}el('feedback-details').open=true;el('actual').value=(result.total/100).toFixed(2);el('splitfeedback').textContent='Total copied to actual group spend. Check that all trip costs are included, then submit your rating and feedback above.';el('actual').scrollIntoView({behavior:'smooth',block:'center'});};
}
