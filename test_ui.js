// Dependency-free JavaScript regression: a small DOM/fetch double executes the
// actual page script and save handler. This is not a real-browser test.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

class Element {
  constructor(tag) { this.tagName = tag; this.children = []; this.checked = false; this.value = ''; }
  append(...children) {this.children.push(...children);}
  replaceChildren(...children) {this.children = children;}
  querySelectorAll(selector) {
    const result = [];
    for (const child of this.children) {
      if (!(child instanceof Element)) continue;
      if (selector === 'input' && child.tagName === 'input') result.push(child);
      if (selector === 'input[type="checkbox"]' && child.tagName === 'input' && child.type === 'checkbox') result.push(child);
      result.push(...child.querySelectorAll(selector));
    }
    return result;
  }
}

async function exercise(selected) {
  const elements = new Map();
  const get = id => { if (!elements.has(id)) elements.set(id,new Element('div')); return elements.get(id); };
  const all = [
    {title:'Send venue checklist', evidence:'Send venue checklist.', owner:null, due:null, priority:'normal'},
    {title:'Test projector', evidence:'Test projector.', owner:null, due:null, priority:'normal'}
  ];
  get('note').value = all.map(t => t.evidence).join(' ');
  let sent = null;
  const ctx = vm.createContext({
    document:{getElementById:get,createElement:(tag)=>new Element(tag),createTextNode:(text)=>text},
    fetch: async (route, options={}) => {
      let data;
      if (route === '/extract') data = {summary:'Two actions', tasks: structuredClone(all)};
      else if(route === '/save'){sent = JSON.parse(options.body).tasks; data={ok:true};}
      else if(route === '/tasks') data=[];
      else throw Error('Unexpected route '+route);
      return {ok:true,json:async()=>data};
    }
  });
  vm.runInContext(fs.readFileSync(process.argv[2] || 'index.html','utf8').match(/<script>([\s\S]*?)<\/script>/)[1],ctx);
  if (selected.length===2) {
    const result=vm.runInContext(`[
      nextPlanningDate([],[],new Date(2026,11,31,23,59)),
      nextPlanningDate([{due:'2027-01-01'},{planned:'2027-01-02'},{planned:'2027-01-03',done:true}],[],new Date(2026,11,31)),
      nextPlanningDate([],[{planned:'2027-01-01',selected:true},{planned:'2027-01-02',selected:false}],new Date(2026,11,31)),
      nextPlanningDate([],[],new Date(2028,1,28))
    ]`,ctx);
    assert.deepEqual(Array.from(result),['2027-01-01','2027-01-03','2027-01-02','2028-02-29']);
    console.log('4/4 planning-date scenarios passed (local day, busy dates, rejected draft, leap day).');
  }
  await get('analyse').onclick();
  const boxes=get('proposals').querySelectorAll('input[type="checkbox"]');
  assert.equal(boxes.length,2);
  boxes.forEach((box,i)=>{box.checked=selected.includes(i);box.onchange();});
  await get('save').onclick();
  assert.deepEqual(sent?.map(t=>t.title) ?? null, selected.length ? selected.map(i=>all[i].title) : null);
}

(async()=>{
  await exercise([0,1]);
  await exercise([1]);
  await exercise([0]);
  await exercise([]);
  console.log('4/4 selection scenarios passed (actual script; lightweight DOM/fetch double).');
})().catch(e=>{console.error(e);process.exitCode=1;});
