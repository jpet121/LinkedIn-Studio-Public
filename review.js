// Pure comparison rules. No profile data is persisted.
const sections=['about','projects','featured','skills'];
const compact=s=>s.trim().replace(/\s+/g,' ');
const skillKey=s=>compact(s.toLowerCase().replace(/-/g,' ')).replace(/ \(programming language\)$/,'');
const equivalents=new Map([
 ['captions','caption extraction'],['human workflow','workflow design'],['hcm','oracle hcm'],
 ['documentation','technical writing'],['github profile','github'],['code quality','clean code'],
 ['build quality','software testing'],['codex context','codex'],['codex instructions','codex'],
 ['nlp','natural language processing (nlp)'],['ai','artificial intelligence (ai)']
]);
const weak=new Set('review|evidence|events|implementation|developer tools|approval|handoff|decision making|optimization|cleanup|audit|delivery|planning|design|testing|validation|verification'.split('|'));
function equivalent(name,skills){
 const key=skillKey(name),meaning=equivalents.get(key)||key;
 return skills.find(s=>(equivalents.get(skillKey(s))||skillKey(s))===meaning)
}
function linkNames(block){return linesOf(block).filter(x=>/^Skill:/.test(x)).map(x=>x.slice(6).trim())}
function associationGaps(p){
 if(!p.associations)return [];
 if(!Array.isArray(p.associations)||p.associations.length!==p.projects.length)throw Error('Supply one expected link count per project, in order.');
 return p.projects.flatMap((b,i)=>{
  const count=linkNames(b).length;
  return count===p.associations[i]?[]:[linesOf(b)[0]+' ('+count+' of '+p.associations[i]+')']
 })
}
const hasText=s=>typeof s==='string'&&s.trim()&&s.trim()!=='-';
function checkList(k,a,count){
  if(!Array.isArray(a)||a.length!==count||a.some(x=>!hasText(x)||/\n[ \t]*\n/.test(x)||x.includes('\r')||k==='skills'&&x.includes('\n'))||
     new Set(a.map(x=>k==='skills'?skillKey(x):x.trim())).size!==a.length)
   throw Error('Check '+k+' for missing, duplicate or split entries and verify the count.')
}
function checkLinks(projects,skills,count){
 const known=new Set(skills.map(skillKey)),urls=new Set();
 let links=0;
 for(const block of projects){
  const used=new Set();
  for(const line of block.split('\n')){
   if(/^skill\s*:/i.test(line.trim())){
    const key=skillKey(line.slice(line.indexOf(':')+1));
    if(!/^Skill: \S/.test(line)||!known.has(key)||used.has(key))throw Error('Check each Skill: line against your profile skills. Remove duplicate links.')
    used.add(key);links++
   }
   if(/^https:\/\/github\.com\/[a-z0-9-]+\/[\w.-]+\/?$/i.test(line)){
    const key=line.toLowerCase().replace(/\/$/,'');
    if(urls.has(key))throw Error('A project URL occurs twice. Check both entries.')
    urls.add(key)
   }
  }
 }
 if(links!==count)throw Error('The project skill link count does not match.')
}
function parseSnapshot(raw){
 let p;
 try{p=JSON.parse(raw)}catch{throw Error('Paste one complete JSON object.')}
 if(p&&Object.hasOwn(p,'associations')){
  const counts=p.associations;
  if(!Array.isArray(counts)||!counts.every(n=>Number.isSafeInteger(n)&&n>=0)||!Array.isArray(p.projects)||!p.projects.every(x=>typeof x==='string'))throw Error('Check link counts.');
  const gaps=associationGaps(p);
  if(gaps.length)throw Error('Check links for '+gaps.join(', '));
  delete p.associations
 }
 const keys=(o,list)=>o&&typeof o==='object'&&!Array.isArray(o)&&Object.keys(o).sort().join(',')===list;
 if(!keys(p,'about,counts,featured,projects,skills')||!hasText(p.about)||!keys(p.counts,'featured,links,projects,skills'))
  throw Error('Include About, Projects, Featured, Skills and all four counts. Leave out unrelated fields.')
 for(const k of ['projects','featured','skills'])checkList(k,p[k],p.counts[k]);
 checkLinks(p.projects,p.skills,p.counts.links);
 return Object.fromEntries(sections.map(k=>[k,k==='about'?p.about:p[k].join(k==='skills'?'\n':'\n\n')||'-']))
}
function linesOf(s){return s.trim()==='-'?[]:s.trim().split(/\r?\n/).map(x=>x.trim()).filter(Boolean)}
function blocksOf(s){return s.trim()==='-'?[]:s.trim().split(/\r?\n[ \t]*\r?\n/).map(x=>x.trim())}
const metadata=x=>/^Skill:|^(?:https?:\/\/)?(?:www\.)?github\.com\//i.test(x.trim());
function projectText(s){
 const a=linesOf(s).filter(x=>!metadata(x));
 return a.slice(a.length>1?1:0).join('\n')
}
// Compare fresh snapshots without saving profile history. Only defer a rewrite
// when the source vocabulary is covered and LinkedIn adds context.
const filler=new Set('a an the of for with to and in by your you what it into that this before use'.split(' '));
const variants=new Map(Object.entries({
 check:'verify',committing:'commit',commitments:'commit',guides:'documentation',
 find:'identify',consumes:'consumption',change:'modifying',proposals:'proposal',
 repositories:'repository',files:'file',turns:'convert',turn:'convert',converts:'convert'
}));
function concepts(text){
 return new Set((text.toLowerCase().match(/[\p{L}\p{N}+#%]+/gu)||[])
  .filter(x=>!filler.has(x)).map(x=>variants.get(x)||x))
}
function wording(c){
 if(c.locked||!c.before||!['About','Projects'].includes(c.section))return;
 const about=c.section==='About';
 const current=about?c.before:projectText(c.before);
 if(!current||compact(current)===compact(c.after))return;
 const old=concepts(current),source=concepts(c.after);
 const shared=[...source].filter(x=>old.has(x)).length;
 const extra=old.size-shared;
 if(shared<5||shared/source.size<0.5||extra<1)return;
 if(about){
  const examples=c.sources||[];
  if(!examples.length||!examples.every(url=>compact(current.toLowerCase()).includes(url.split('/').pop().replace(/-/g,' ').toLowerCase())))return
 }
 // Keep changed numbers, qualifications and unfamiliar terms in active review.
 const sensitive=s=>s.toLowerCase().match(/\d+(?:[.,]\d+)*%?|\b(?:no|not|never|without|only|except|requires?|can|cannot|may|must|up to|at least)\b/g)?.join(' ');
 const covered=shared===source.size&&sensitive(current)===sensitive(c.after);
 return {current,covered}
}
function classify(d,profile,repo){
 const c=d.original;
 if(c.locked)return ['Protected','Ambiguous or unsupported source. Check it manually.']
 if(c.section==='Skills'){
  const match=equivalent(c.title,linesOf(profile.skills));
  if(match)return ['Later','Similar existing skill · '+match]
  if(weak.has(skillKey(c.title)))return ['Later','Broad repository tag. Check whether a more specific skill fits.']
  const evidence=skillKey(repo?.description||'').includes(skillKey(c.title));
  if(!evidence)return ['Later','Language or topic only. Confirm personal experience first.']
  return ['Review','Named in the repository description. Confirm you can demonstrate it.']
 }
 const match=wording(c);
 if(match){
  if(!match.covered)return ['Review','LinkedIn has details worth keeping. Check the source for changes before editing.']
  if(d.links.length)return ['Links','Keep the more detailed LinkedIn description. Review the skill links.']
  return ['Later','LinkedIn already covers the source terms and adds detail.']
 }
 if(c.section==='Projects'){
  if(!c.before)return ['Review','No matching project link. Check for a renamed entry before adding it.']
  if(compact(projectText(c.before))===compact(c.after)){
   if(d.links.length)return ['Links','Description matches. Only the suggested skill links need review.']
   return ['Later','Description matches and no new links are suggested.']
  }
  return ['Review','Repository wording differs. Keep useful details from your current description.']
 }
 if(compact(c.before)===compact(c.after))return ['Later','The wording already matches.']
 return ['Review',c.section==='About'?'Check the examples and the protected opening.':'This project is missing from Featured.']
}
function differences(a,b){
 return audit(a,b)
}
function expectedProfile(source,approved){
 const out={...source},projects=blocksOf(source.projects),skills=linesOf(source.skills),featured=blocksOf(source.featured);
 for(const d of approved){
  const c=d.original,t=d.text.trim();
  if(c.section==='About')out.about=t;
  if(c.section==='Skills')skills.push(t);
  if(c.section==='Featured')featured.push([c.title,t,c.url].join('\n'));
  if(c.section!=='Projects')continue;
  const i=projects.indexOf(c.before.trim());
  if(c.before&&i<0)throw Error('Check the original project block for '+c.title)
  let block=c.before.trim();
  if(!block)block=[c.title,t,c.url].join('\n');
  else if(!d.only){
   const lines=block.split('\n');
   const title=metadata(lines[0])?[]:[lines[0]];
   const keep=lines.filter(metadata);
   if(!keep.some(x=>!/^Skill:/i.test(x)))throw Error('Put the repository URL on its own line for '+c.title)
   block=[...title,t,...keep].join('\n')
  }
  block+=d.links.map(s=>'\nSkill: '+s).join('');
  if(i<0)projects.push(block);else projects[i]=block
 }
 return {...out,projects:projects.join('\n\n')||'-',featured:featured.join('\n\n')||'-',skills:skills.join('\n')||'-'}
}
function audit(expected,actual){
 const issues=[];
 const sorted=a=>JSON.stringify(a.slice().sort());
 if(compact(expected.about)!==compact(actual.about))issues.push('About');
 if(sorted(linesOf(expected.skills))!==sorted(linesOf(actual.skills)))issues.push('Skills');
 if(sorted(blocksOf(expected.projects).map(compact))!==sorted(blocksOf(actual.projects).map(compact)))issues.push('Projects or linked skills');
 if(JSON.stringify(blocksOf(expected.featured).map(compact))!==JSON.stringify(blocksOf(actual.featured).map(compact)))issues.push('Featured');
 return issues
}
