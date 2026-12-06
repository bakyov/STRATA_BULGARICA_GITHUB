"""Coverage audit, independent of permission for external full-text processing."""
from collections import Counter, defaultdict

def coverage(records, approved, host):
    categories=defaultdict(Counter)
    entities=defaultdict(Counter)
    hosts=defaultdict(Counter)
    totals=Counter()
    for r in records.values():
        if not r.get('current'): continue
        meta=r['meta']
        domain=host(meta['url'])
        status=('analysed' if r.get('state')=='analysed' and domain in approved
                else 'skipped_navigation' if r.get('state')=='skipped' and domain in approved and (r.get('skip_reason') or r.get('error'))=='navigation_page'
                # Screened without a full-text request (out of scope, not relevant, retry limit) or left in the metadata index.
                else 'screened_out' if r.get('state')=='skipped' and domain in approved
                else 'aged_out' if r.get('state')=='indexed' and domain in approved
                else 'eligible_pending' if domain in approved else 'permission_pending')
        totals[status]+=1
        for key in set(meta.get('categories') or ['unclassified']):
            categories[key][status]+=1
        for key in set(meta.get('entities') or ['unclassified']):
            entities[key][status]+=1
        hosts[domain][status]+=1
    return {'schema':'strata.coverage/1','totals':dict(totals),
            'categories':{k:dict(v) for k,v in sorted(categories.items())},
            'entities':{k:dict(v) for k,v in sorted(entities.items())},
            'hosts':{k:dict(v) for k,v in sorted(hosts.items())}}
