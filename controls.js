let historyStack=[],githubOK=false,profileOK=false,stale=false;
const picked=new Set();
$('skipRest').onclick=()=>{
 const pending=drafts.filter(d=>d.state==='Pending');
 if(!pending.length||!confirm('Skip all '+pending.length+' pending items, including hidden suggestions? Approved items stay approved.'))return;
 remember();
 for(const d of pending)d.state='Skipped';
 refreshAll()
};
$('merge').onclick=mergeSections;
function clearImport(){
 $('snapshot').value='';$('importMsg').textContent='';$('importer').open=false
}
addRecovery('fresh','compareFresh');
addRecovery('after','audit');
function clearVerification(){
 for(const key of ['fresh','after']){
  $(key).value=$(key+'Part').value='';$(key+'Progress').textContent='';$(key+'Recovery').open=false
 }
 $('compareFresh').disabled=$('audit').disabled=false;
 githubOK=profileOK=false;
 for(const id of ['freshMsg','auditMsg'])$(id).textContent='';
 $('manual').checked=false;$('manual').disabled=stale;$('confirm').disabled=true
}
function clearPrivate(){
 resetProgress();stale=false;historyStack=[];picked.clear();clearImport();clearVerification();
 clearTimeout(expiry);clearTimeout(warningTimer);$('warning').hidden=true;
 $('statusLine').textContent=''
}
$('extend').onclick=activity;
$('import').onclick=()=>{
 try{
  const raw=$('snapshot').value,p=parseSnapshot(raw),f=$('profile').elements;
  const parsed=JSON.parse(raw);
  expectedCounts=parsed.counts;associationCounts=parsed.associations||null;
  for(const [k,v] of Object.entries(p)){f[k].value=v;f[k].setCustomValidity('')}
  f.background.value='';$('complete').checked=false;
  checkProgress();$('snapshot').value='';$('importMsg').textContent='Counts match. Check the fields and select the opening words to protect.'
 }catch(e){$('importMsg').textContent=e.message}
};
function remember(editing=null){
 if(editing&&historyStack.at(-1)?.editing===editing)return;
 historyStack.push({editing,items:drafts.map(({state,text,only,links})=>({state,text,only,links:links.slice()}))});
 if(historyStack.length>40)historyStack.shift()
}
function refreshAll(){
 picked.clear();
 for(const d of drafts)d.redraw=null;
 refreshChoices();render()
}
$('undo').onclick=()=>{
 const prev=historyStack.pop();
 if(!prev)return;
 drafts.forEach((d,i)=>Object.assign(d,prev.items[i]));
 refreshAll()
};
function resetApprovals(all){
 const list=drafts.filter(d=>d.state==='Approved'&&(all||picked.has(d)));
 if(!list.length||!confirm('Reset '+list.length+' approval(s)? Your edited text stays. Projects that depend on a reset skill return to review.'))return;
 remember();
 for(const d of list)d.state='Pending';
 $('decision').selectedIndex=0;$('scope').value='All';$('filter').selectedIndex=0;
 refreshAll()
}
$('resetSome').onclick=()=>resetApprovals(false);
$('resetAll').onclick=()=>resetApprovals(true);
function visibleDraft(d){
 const q=$('scope').value;
 return (!$('filter').selectedIndex||d.original.section===$('filter').value)&&
 (!$('decision').selectedIndex||d.state===$('decision').value)&&
 (q==='All'||q==='Unchanged'&&unchangedGroup(d)||q===d.category||q==='Recommended'&&d.category==='Ready to review'||q==='Links'&&d.links.length>0)
}
const unchangedGroup=d=>['Already optimized','No action needed'].includes(d.category);
function updateSummary(){
 const totals={};
 for(const {category} of drafts)totals[category]=(totals[category]||0)+1;
 const n=q=>totals[q]||0;
 const ready=n('Ready to review'),news=n('New information'),optional=n('Optional'),locked=n('Protected');
 const groups=[['Recommended','Recommended',ready],['Optional','Optional',optional],
  ['New information','Source notes',news],['Unchanged','Unchanged',n('Already optimized')+n('No action needed')],
  ['Protected','Protected',locked],['All','All drafts',drafts.length]];
 const dashboard=$('dashboard');
 dashboard.replaceChildren();
 for(const [key,label,count] of groups){
  if(!count&&key==='Protected')continue;
  const button=el('button',label);
  button.prepend(el('b',count));button.dataset.queue=key;
  button.setAttribute('aria-pressed',String($('scope').value===key));
  button.onclick=()=>{
   $('decision').selectedIndex=$('filter').selectedIndex=0;
   $('scope').value=key;render();
   dashboard.querySelector('[aria-pressed=true]').focus({preventScroll:true})
  };
  dashboard.append(button)
 }
 $('statusLine').textContent=ready||news||optional||locked?
  ready+' ready to review. Source notes flag possible differences without proposing a rewrite.':
  'Your profile is up to date for the sources checked.'
}
function completion(n){
 const done=!n.Pending&&!n.Approved;
 $('finish').hidden=!done;
 $('check').hidden=done;
 if(!done){$('outcome').textContent=$('localResult').textContent='';return}
 const summary=repos.length+' repositories scanned · '+drafts.length+' drafts · '+n.Skipped+' skipped · '+n.Protected+' protected · 0 approved. No publication required.';
 if($('outcome').textContent!==summary)$('localResult').textContent='';
 $('outcome').textContent=summary
}
$('localCheck').onclick=()=>{
 const closed=drafts.every(d=>d.state===(d.original.locked?'Protected':'Skipped'));
 const approvals=selected();
 const clean=closed&&!approvals.length&&!differences(source,expectedProfile(source,approvals)).length;
 $('localResult').textContent=clean?
  'Local check passed. No pending decisions or changes to the imported profile. No live profile check was performed.':
  'Check the review decisions and imported sections before closing.'
};
function filterUpdate(){if($('decision').selectedIndex)render()}
$('scope').onchange=render;
$('decision').onchange=()=>{if($('decision').selectedIndex)$('scope').value='All';render()};
function showDiff(node,d){
 const c=d.original;
 node.replaceChildren();
 if(d.only){node.textContent='Description stays unchanged.';return}
 const prior=c.section==='Projects'?projectText(c.before):c.before;
 if(!prior){node.textContent='New entry';return}
 const a=compact(prior).split(' '),b=compact(d.text).split(' ');
 let i=0,j=0;
 while(i<a.length&&a[i]===b[i])i++;
 while(j<a.length-i&&j<b.length-i&&a[a.length-j-1]===b[b.length-j-1])j++;
 if(i===a.length&&i===b.length){node.textContent='No wording changes.';return}
 node.append('Changed passage · ',el('del',a.slice(i,a.length-j).join(' ')),' ',el('ins',b.slice(i,b.length-j).join(' ')))
}
function gate(){
 $('manual').disabled=stale||!!$('fresh').value.trim();
 $('confirm').disabled=!githubOK||!!$('freshPart').value.trim()||!($('manual').disabled?profileOK:$('manual').checked)
}
$('manual').onchange=gate;
$('fresh').oninput=()=>{
 profileOK=false;$('manual').checked=false;$('freshMsg').textContent='';gate()
};
$('compareFresh').onclick=()=>{
 profileOK=false;stale=true;
 try{
  const latest=parseSnapshot($('fresh').value),changes=differences(source,latest);
  stale=!!changes.length;profileOK=!stale;
  $('freshMsg').textContent=profileOK?'All four sections match.':'Changed sections · '+changes.join(', ')+'. '+describeChanges(source,latest).join(' · ')+'. Return to review and update inputs.'
 }catch(e){$('freshMsg').textContent=e.message}
 gate()
};
$('after').oninput=()=>{$('auditMsg').textContent=''};
$('audit').onclick=()=>{
 try{
  const actual=parseSnapshot($('after').value);
  $('auditMsg').textContent=auditReport(source,expectedProfile(source,selected()),actual)
 }catch(e){$('auditMsg').textContent=e.message}
};
