import sys
from fastapi.testclient import TestClient
from mycelium.next.api import create_next_app
c=TestClient(create_next_app())
sid=sys.argv[1]
CALL_FIRST=set(sys.argv[2:])  # the owner prefers to phone these customers, so rejects written reminders to them
S={'sample':sid,'owner':'Rashid','corrections':[],'splits':[]}
for step in range(16):
    w=c.post('/work',json=S).json()
    if not w['drafts']: break
    d=w['drafts'][0]; j=d['job']
    text=d['text'] or d['action']
    lines=text.split('\n')
    if j['kind'] in ('unpaid_in','paid_late') and j['who'] in CALL_FIRST:
        final=''; v='reject'
    elif j['kind'] in ('unpaid_in','paid_late') and (not lines[0].startswith('Salaam') or any(l.startswith(('Please settle','The last')) for l in lines)):
        final='\n'.join(['Salaam {},'.format(j['who'])]+[l for l in lines[1:] if not l.startswith(('Please settle','The last'))])
        v='edit'
    else: final=text; v='approve'
    S['corrections'].append(dict(job_id=j['id'],kind=j['kind'],helper=j['helper'],who=j['who'],branch=j['branch'],verdict=v,draft=text,final=final,reason=('I call them myself, they are a big account' if v=='reject' else '')))
    print(step, j['helper'], j['kind'], j['who'][:20], v, '| learned:',[l['rule'] for l in d['changed_by']])
g=c.post('/grow',json=S).json()
print('scores',[(x['helper'],x['judged'],x['approved'],x['edited']) for x in g['scores']])
print('proposals',[(p['name'],p['why']) for p in g['proposals']])
if g['proposals']:
    p=g['proposals'][0]; S['splits'].append({'parent':p['parent'],'dim':p['dim'],'value':p['value'],'name':p['name'],'kind':p['kind']})
    g2=c.post('/grow',json=S).json(); print('after split',[(x['helper'],x['judged'],x['rate_ok']) for x in g2['scores']])
    w=c.post('/work',json=S).json(); print('next',[ (d['job']['helper'],d['job']['kind']) for d in w['drafts'][:6]])
    r=[d for d in w['drafts'] if d['job']['kind'] in ('unpaid_in','paid_late')]
    if r: print(r[0]['text'])
    S['splits']=[]; g3=c.post('/grow',json=S).json(); print('undo',[(x['helper'],x['judged'],x['rate_ok']) for x in g3['scores']])
