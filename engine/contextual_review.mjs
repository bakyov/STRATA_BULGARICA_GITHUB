import {readFileSync,writeFileSync,renameSync,mkdirSync} from 'node:fs';
import {resolve,dirname} from 'node:path';
import {createHash} from 'node:crypto';
import {buildIndex,reviewQueue} from '../site/analysis-context.mjs';

const root=resolve(process.argv[2]||'.');
const read=p=>{const bytes=readFileSync(resolve(root,p));return {data:JSON.parse(bytes.toString('utf8')),sha256:createHash('sha256').update(bytes).digest('hex')};};
const obs=read('site/data/observatory.json'),cfg=read('site/strategic-topics.json'),
  core=read('site/data/analyses/index.json'),mass=read('site/data/mass/index.json');
if(core.data.schema!=='strata.analyses/1'||mass.data.schema!=='strata.mass/1'||!Array.isArray(cfg.data.topics))throw Error('invalid analytical input');
const a=obs.data.analysis||{},risks=Array.isArray(a.risk_register)&&a.risk_register.length?a.risk_register:a.monitors;
if(!Array.isArray(risks)||!Array.isArray(core.data.entries)||!Array.isArray(mass.data.entries))throw Error('missing analytical input');
const index=buildIndex([...core.data.entries,...mass.data.entries],cfg.data.topics,risks);
const reviews=reviewQueue(index,risks);
const result={schema:'strata.context-review/1',source_revisions:{observatory:obs.sha256,topics:cfg.sha256,strategic:core.sha256,mass:mass.sha256},
  analysis_snapshot:mass.data.generated||null,metrics:index.metrics,review_count:reviews.length,reviews};
const out=resolve(root,'github-state/context-review.json');
mkdirSync(dirname(out),{recursive:true});writeFileSync(out+'.tmp',JSON.stringify(result,null,2)+'\n');renameSync(out+'.tmp',out);
console.log(JSON.stringify({metrics:index.metrics,review_count:reviews.length}));
