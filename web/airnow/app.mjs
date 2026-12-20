import {describe, lookup, stops, langley} from './model.mjs';
const el=id=>document.getElementById(id);
const zip=el('an-zip'), status=el('an-status'), area=el('an-area'), open=el('an-open');
async function read(filename) {
  const response=await fetch('../data/'+filename,{credentials:'omit',cache:'no-cache'});
  if (!response.ok) throw Error();
  return response.json();
}

function show({areas, note, warning}) {
  status.textContent=note;
  status.classList.toggle('alert',warning);
  if (!areas) {
    area.textContent='Directory unavailable';
    return;
  }
  const paint=()=>{
    const result=lookup(areas,zip.value);
    for (const button of el('an-stops').children)
      button.setAttribute('aria-pressed',String(button.value===zip.value));
    el('an-neighbours').open=false;
    el('an-neighbours').hidden=!result;
    open.hidden=!result;
    if (!result) {
      open.removeAttribute('href');
      area.textContent= /^\d{5}$/.test(zip.value)?'No Washington match':'Enter five digits';
      el('an-size').textContent='Use AirNow directly for other ZIP codes.';
      el('an-codes').textContent='';
      return;
    }
    area.textContent=result.name;
    el('an-size').textContent=zip.value+' · '+result.codes.length+' ZIP '+(result.codes.length===1?'code':'codes')+' in this reporting area';
    el('an-codes').textContent=result.codes.join(' · ');
    open.href=result.href;
  };
  zip.disabled=false;
  zip.value=stops[0][1];
  zip.addEventListener('input',paint);
  for (const [label,code] of stops) {
    const button=document.createElement('button');
    button.type='button';
    button.value=code;
    button.textContent=label;
    button.addEventListener('click',()=>{zip.value=code;paint();});
    el('an-stops').append(button);
  }
  paint();
}

read('airnow.json').then(doc=>show(describe(doc))).catch(()=>show({
  warning:true,note:'Could not verify the saved directory. Open AirNow directly.'
}));
read('pairs.json').then(doc=>{el('bc-example').textContent=langley(doc);})
  .catch(()=>{el('bc-example').textContent='Saved measurement unavailable.';});
