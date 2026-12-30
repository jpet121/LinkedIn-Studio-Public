// A suggestion is separate from a source difference. Preserve the original
// cards for verification and never infer proficiency from language metadata.
const languageTerms=new Set(['rust','go','python','javascript','typescript','java','c','c++','c#','ruby','powershell','shell','php','kotlin','swift','sql','scala','dart','html','css','r']);
function signal(name,repo){
 const key=skillKey(name),text=skillKey(repo?.description||'');
 const words=key.replace(/[.*+?^${}()|[\]\\]/g,'\\$&');
 const mention=new RegExp('(?:^|[^a-z0-9+#])'+words+'(?![a-z0-9+#])').test(text);
 const tag=(repo?.topics||[]).some(t=>skillKey(t)===key);
 const language=languageTerms.has(key)||skillKey(repo?.language||'')===key;
 if(language){
  const built=new RegExp('(?:written|implemented|developed|built|programmed) (?:in|using|with) '+words+'(?![a-z0-9+#])').test(text);
  if(!built||/\b(helper|tests? only|not|without|never|except)\b/.test(text))
   return [0,'Language evidence alone does not establish implementation. Check the core code.']
 }
 if(!mention)return [0,tag?'Topic only. Check the repository before adding this skill.':'No explicit supporting description.']
 if(/\b(not|never|without|unsupported|except|planned)\b/.test(text))return [0,'Check qualifications in the description.']
 return [tag?2:1,tag?'Named in the description and topics.':'Named in the description.']
}
function proposedLinks(c,repo){
 if(!c.skills?.limit)return [];
 const chosen=[];
 const options=c.skills.choices.map(name=>({name,score:signal(name,repo)[0]}))
  .filter(x=>x.score&&!weak.has(skillKey(x.name))&&!formats.has(skillKey(x.name))).sort((a,b)=>b.score-a.score);
 for(const {name} of options){
  if(!equivalent(name,[...c.skills.linked,...chosen]))chosen.push(name);
  if(chosen.length===c.skills.limit)break
 }
 return chosen
}
function sortDraft(d,values,repo){
 const c=d.original;
 if(c.locked){d.category='Protected';d.why='No automatic changes.';return d}
 if(c.section==='Featured'&&values.featured.trim()!=='-'){
  d.category='Optional';
  d.why='You already have a Featured selection. Would this add a different example of your work?';
  return d
 }
 if(c.section==='Skills'){
  const key=skillKey(d.text),match=equivalent(d.text,linesOf(values.skills));
  d.rank=0;
  d.category='No action needed';
  if(match){d.why='Already covered by '+match+'.';return d}
  if(formats.has(key)){d.why='A file format alone does not establish a separate skill.';return d}
  if(weak.has(key)){d.why='This repository tag is too broad to recommend.';return d}
  const [score,reason]=signal(d.text,repo);
  if(!score){d.why=reason;return d}
  const [rank,value]=skillValue(d.text,values,score);
  d.rank=rank;
  d.category=rank<3?'Optional':'Ready to review';
  d.why=reason+' '+value;
  return d
 }
 const unchanged=c.before&&compact(c.section==='Projects'?projectText(c.before):c.before)===compact(d.text);
 // Recognize wording from earlier Studio drafts.
 const editorial=s=>compact(s).replaceAll(' that let you ','. You can ');
 const news=d.keep&&editorial(c.after)!==editorial(d.keep)&&factDelta(d.keep,c.after,c.title);
 if(unchanged){
  d.category=d.links.length?'Ready to review':news?'New information':'Keep wording';
  if(news){
   d.why=news
  }else if(d.links.length)d.why='Keep LinkedIn wording. Check the suggested links.'
  else d.why='Keep the current wording. No change proposed.'
 }else{
  d.category='Ready to review';
  d.why=c.section==='About'?'Check the examples below your introduction.':
   c.section==='Featured'?'Consider this project for your empty Featured section.':
   c.before?'Review the project description.':'No matching LinkedIn project.'
 }
 return d
}
function wholeSnapshot(values){
 const p={about:values.about,skills:linesOf(values.skills),projects:blocksOf(values.projects),featured:blocksOf(values.featured)};
 p.counts={skills:p.skills.length,projects:p.projects.length,featured:p.featured.length,links:p.projects.join('\n').split('\n').filter(x=>/^Skill:/.test(x)).length};
 return p
}
function describeChanges(before,after){
 const messages=[];
 function delta(a,b,label){
  for(const x of a)if(!b.includes(x))messages.push(label+' removed · '+x);
  for(const x of b)if(!a.includes(x))messages.push(label+' added · '+x)
 }
 function changed(label,x,y){
  if(compact(x)===compact(y))return;
  const left=compact(x).split(' '),right=compact(y).split(' ');
  let i=0;
  while(i<left.length&&left[i]===right[i])i++;
  messages.push(label+' changed · '+(left.slice(i,i+10).join(' ')||'∅')+' → '+(right.slice(i,i+10).join(' ')||'∅'))
 }
 changed('About',before.about,after.about);
 delta(linesOf(before.skills),linesOf(after.skills),'Skill');
 for(const section of ['projects','featured']){
  const key=b=>linesOf(b).find(x=>/^https?:\/\/github\.com\//i.test(x))||linesOf(b)[0];
  const a=blocksOf(before[section]),b=blocksOf(after[section]);
  const rest=b.slice();
  for(const old of a){
   let i=rest.findIndex(x=>compact(x)===compact(old));
   if(i<0)i=rest.findIndex(x=>key(x)===key(old));
   const title=(section==='projects'?'Project':'Featured')+' · '+linesOf(old)[0];
   if(i<0){messages.push(title+' removed');continue}
   const next=rest.splice(i,1)[0];
   if(section==='featured'){changed(title,old,next);continue}
   const text=x=>linesOf(x).filter(v=>!/^Skill:/.test(v)).join(' ');
   changed(title,text(old),text(next));
   const from=linkNames(old),to=linkNames(next);
   delta(from,to,title+' · skill');
   if(JSON.stringify(from)!==JSON.stringify(to)&&JSON.stringify([...from].sort())===JSON.stringify([...to].sort()))messages.push(title+' · skill order changed')
  }
  for(const added of rest)messages.push(section+' added · '+linesOf(added)[0]);
  if(section==='featured'&&a.length===b.length&&a.some((x,i)=>key(x)!==key(b[i]))&&audit(before,after).includes('Featured'))messages.push('Featured positions changed')
 }
 return messages
}
function auditReport(source,expected,actual){
 const counts=[source,expected,actual].map(v=>wholeSnapshot(v).counts);
 const errors=audit(expected,actual);
 const report=[errors.length?'Check these differences · '+errors.join(', '):'All four supplied sections match the expected changes.',
 'Before → expected → observed'];
 for(const k of ['projects','skills','links','featured'])report.push(k+' · '+counts.map(c=>c[k]).join(' → '));
 report.push('About · '+(compact(expected.about)===compact(actual.about)?'matches expected':'check wording'));
 report.push('Observed changes',...describeChanges(source,actual));
 if(errors.length)report.push('Unexpected or missing changes',...describeChanges(expected,actual));
 else report.push('No unexpected changes.');
 return report.join('\n')
}

// Partial imports are explicit. Keep accepted fields in the visible form.
// Never fill missing sections with "-" or treat placeholders as complete.
let expectedCounts={},associationCounts=null;
function resetProgress(){
 expectedCounts={};associationCounts=null;$('progress').replaceChildren()
}
function checkProgress(){
 const form=$('profile').elements;
 const values=Object.fromEntries(sections.map(k=>[k,form[k].value]));
 const p=wholeSnapshot(values),problems=[];
 const missing=sections.some(k=>!values[k].trim());
 const summary=sections.map(k=>{
  if(!values[k].trim())return names[k]+' · missing'
  if(k==='about')return 'About · '+values.about.length+' characters';
  return names[k]+' · '+p.counts[k]
 });
 summary.push('links · '+p.counts.links);
 for(const [key,n] of Object.entries(expectedCounts)){
  if(p.counts[key]!==n)problems.push(key+' · expected '+n+', found '+p.counts[key])
 }
 try{
  if(associationCounts){
   const gaps=associationGaps({...p,associations:associationCounts});
   if(gaps.length)problems.push('Check links for '+gaps.join(', '))
  }
  if(!missing)parseSnapshot(JSON.stringify(p))
 }catch(e){problems.push(e.message)}
 $('progress').textContent=[summary.join('  ·  '),...problems].join('\n');
 $('submit').disabled=missing||problems.length>0;
 return !$('submit').disabled
}
// Allow incomplete totals here. The progress display blocks comparison
// until the actual counts and the imported skill list agree.
function sectionText(key,items,counts){
 if(key==='about'){
  if(!hasText(items))throw Error('Missing text.');
  return items
 }
 if(!Array.isArray(items)||!Number.isInteger(counts[key])||key==='projects'&&!Number.isInteger(counts.links))
  throw Error('Include the list and its expected counts.');
 checkList(key,items,items.length);
 if(key==='projects'){
  const links=items.flatMap(linkNames);
  checkLinks(items,[...new Set(links)],links.length)
 }
 return items.join(key==='skills'?'\n':'\n\n')||'-'
}
function mergeSections(){
 const input=$('snapshot'),form=$('profile').elements;
 try{
  const data=readFragment(input.value),counts=data.counts||{};
  const good=[],bad=[];
  for(const k of sections){
   if(!Object.hasOwn(data,k))continue;
   try{
    const v=sectionText(k,data[k],counts);
    if(form[k].value&&form[k].value!==v&&!confirm('Replace the current '+k+' field?'))continue;
    form[k].value=v;form[k].setCustomValidity('');
    if(k==='about')syncOpening(form);
    if(k!=='about')expectedCounts[k]=counts[k];
    if(k==='projects'){expectedCounts.links=counts.links;associationCounts=data.associations||null}
    good.push(k)
   }catch(e){bad.push(k+' · '+e.message)}
  }
  $('complete').checked=false;checkProgress();
  $('importMsg').textContent=(good.length?'Loaded '+good.join(', ')+'. ':'')+bad.join(' ');
  if(!bad.length)input.value=''
 }catch(e){$('importMsg').textContent=e instanceof SyntaxError?'Paste valid JSON.':e.message}
}

function readFragment(raw){
  const data=JSON.parse(raw);
  if(!data||Object.keys(data).some(k=>![...sections,'counts','associations'].includes(k))||
    !sections.some(k=>Object.hasOwn(data,k)))throw Error('Include at least one profile section.');
  const counts=data.counts||{};
  if(typeof counts!=='object'||Array.isArray(counts)||Object.keys(counts).some(k=>!['projects','links','skills','featured'].includes(k)||!Number.isSafeInteger(counts[k])||counts[k]<0))
   throw Error('Use nonnegative counts for projects, skills, links and featured.');
  if(Object.hasOwn(data,'associations')&&(!Array.isArray(data.associations)||!data.associations.every(n=>Number.isSafeInteger(n)&&n>=0)||!Array.isArray(data.projects)))throw Error('Include projects with their expected link counts.');
  return data
}
// At verification time, only combine freshly supplied fragments within the
// current check. Never seed the check with the original or expected snapshot.
function combineFresh(current,raw){
 const base=current.trim()?readFragment(current):{counts:{}};
 const patch=readFragment(raw);
 const out={...base,counts:{...base.counts}};
 for(const key of sections){
  if(!Object.hasOwn(patch,key))continue;
  if(key!=='about'){
   if(!Array.isArray(patch[key])||patch.counts?.[key]!==patch[key].length)
    throw Error('Check the '+key+' list and count.');
   out.counts[key]=patch.counts[key]
  }
  if(key==='projects'){
   delete out.associations;
   if(!patch.projects.every(x=>typeof x==='string'))throw Error('Check project entries.');
   if(patch.associations){
    out.associations=patch.associations;
    const gaps=associationGaps(patch);
    if(gaps.length)throw Error('Check links for '+gaps.join(', '))
   }
   if(patch.projects.flatMap(linkNames).length!==patch.counts.links)throw Error('Check the link total.');
   out.counts.links=patch.counts.links
  }
  out[key]=patch[key]
 }
 const missing=sections.filter(k=>!Object.hasOwn(out,k));
 if(!missing.length)parseSnapshot(JSON.stringify(out));
 return {out,missing}
}
function addRecovery(id,checkId){
 const panel=el('details',''),summary=el('summary','Recover a missing section');
 const note=el('p','Use only fresh data from this check. Paste a section with its counts. It replaces that section in the JSON above.');
 const box=el('textarea',''),merge=el('button','Merge fresh sections'),status=el('p','');
 box.id=id+'Part';panel.id=id+'Recovery';status.id=id+'Progress';
 box.autocomplete='off';box.spellcheck=false;box.setAttribute('aria-label','Fresh sections for '+id);
 status.setAttribute('role','status');
 panel.append(summary,note,box,merge,status);$(checkId).before(panel);
 box.oninput=()=>{
  if(id==='fresh'){stale=true;profileOK=false;$('manual').checked=false;gate()}
  $(checkId).disabled=!!box.value.trim();
  $(id==='fresh'?'freshMsg':'auditMsg').textContent='';
  status.textContent=box.value.trim()?'Merge or clear the fragment before checking.':''
 };
 merge.onclick=()=>{
  try{
   const {out,missing}=combineFresh($(id).value,box.value);
   $(id).value=JSON.stringify(out);box.value='';box.oninput();$(id).oninput();
   status.textContent=missing.length?'Still needed · '+missing.join(', '):'All four sections present. Run the comparison.'
  }catch(e){status.textContent=e instanceof SyntaxError?'Check the JSON in both fields.':e.message}
 }
}

// Normalize equivalent expressions only for prioritization. Preserve the original draft.
function meaning(s){
 return s.toLowerCase()
  .replace(/\boffice files\b/g,'office documents')
  .replace(/\b(?:document conversion|converting documents)\b/g,'convert documents')
  .replace(/\b(?:catch|detect|spot) missing\b/g,'identify missing')
  .replace(/\b(?:draft|prepare|propose) updates\b/g,'prepare updates')
  .replace(/\bgithub projects\b/g,'github repositories')
  .replace(/\b(?:save|export) (?:to |as )?csv\b/g,'export csv')
  .replace(/\b(?:supports|supporting)\b/g,'support')
}
function factDelta(before,after,title=''){
 const constraints=s=>s.toLowerCase().replace(/https?:\/\/\S+/g,'').match(/\b\d+(?:[.,]\d+)*%?|\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|hundred|thousand|up to|at least|more than|less than|under(?= \d)|over(?= \d)|no|not|never|without|only|except|requires?|can|cannot|may|must|planned|unsupported|deprecated|offline|local|remote|public|private)\b/g)||[];
 // Bind values to their units so swapped limits remain visible.
 const amounts=s=>s.toLowerCase().match(/\b\d+(?:[.,]\d+)*%?\s*(?:ms|seconds?|minutes?|hours?|days?|kb|mb|gb|pages?|files?|users?|projects?|pins?|requests?|tokens?)\b/g)?.join('|');
 const oldUnits=amounts(before),newUnits=amounts(after);
 if(oldUnits!==newUnits)return 'Check quantities and units · '+(oldUnits||'none')+' → '+(newUnits||'none');
 const a=constraints(before),b=constraints(after);
 if(a.join('|')!==b.join('|'))return 'Check the scope of the GitHub description. “'+after+'”';
 const known=concepts(meaning(before+' '+title)),next=concepts(meaning(after));
 const added=[...next].filter(x=>!known.has(x));
 if(added.length){
  const sentence=after.split(/(?<=[.!?])\s+/).find(line=>concepts(meaning(line)).has(added[0]));
  return 'GitHub also says “'+(sentence||after)+'”'
 }
 // Reordered roles can reverse a conversion even with identical vocabulary.
 const direction=s=>meaning(s).match(/\b(?:from|to|into|versus|instead of)\s+(?:pdfs?|csv|json|xml|html|markdown|xlsx?|docx?|png|jpeg|sql|yaml|text|office)\b/g)?.map(x=>x.replace(/^into /,'to ')).join('|');
 if(direction(before)!==direction(after))return 'Check direction or scope in the source'
}
const relatedSkills=new Map([
 ['document conversion',['Markdown','Batch Processing','PDF','Document Processing']],
 ['web development',['JavaScript','HTML','CSS']],
 ['data processing',['Data Analysis','Batch Processing','ETL']],
 ['scripting',['Python','PowerShell','JavaScript','Shell']]
]);
function skillValue(name,profile,score){
 const skills=linesOf(profile.skills);
 const related=(relatedSkills.get(skillKey(name))||[]).filter(x=>equivalent(x,skills));
 if(related.length>=2)return [1,'Adds a narrower label alongside '+related.join(' and ')+'.'];
 if(score===1)return [2,'Single source of evidence. Check how this extends your existing skills.'];
 return [3,'Adds a separately supported skill to your profile.']
}
