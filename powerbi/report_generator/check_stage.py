import json,glob,sys,jsonschema,re,os
S,T,M=sys.argv[1],sys.argv[2],sys.argv[3]
vs=json.load(open(T+'/visualContainer_2.7.0.json')); ps=json.load(open(T+'/page_2.1.0.json'))
cols={}; meas=set()
for f in glob.glob(M+'/*.tmdl'):
    tb=os.path.basename(f)[:-5]; txt=open(f,encoding='utf-8').read()
    cols[tb]=set(re.findall(r"^\tcolumn '?([^'\n]+?)'?\s*(?:=.*)?$",txt,re.M))
    if tb=='_Measures': meas=set(re.findall(r"^\tmeasure '?([^'=\n]+?)'?\s*=",txt,re.M))
pm=set(sys.argv[4].split('|')) if len(sys.argv)>4 and sys.argv[4] else set()
pc=set(tuple(x.split('.')) for x in sys.argv[5].split('|')) if len(sys.argv)>5 and sys.argv[5] else set()
bad=[];n=0
def walk(o):
    if isinstance(o,dict):
        if 'Measure' in o and isinstance(o['Measure'],dict):
            m=o['Measure']; nm=m['Property']
            if m['Expression']['SourceRef'].get('Entity')=='_Measures' and nm not in meas and nm not in pm: bad.append(nm)
        if 'Column' in o and isinstance(o['Column'],dict) and 'Expression' in o['Column']:
            c=o['Column']; e=c['Expression']['SourceRef']
            if 'Entity' in e and c['Property'] not in cols.get(e['Entity'],set()) and (e['Entity'],c['Property']) not in pc: bad.append((e['Entity'],c['Property']))
        for v in o.values(): walk(v)
    elif isinstance(o,list):
        for v in o: walk(v)
for f in glob.glob(S+'/stage/pages/*/visuals/*/visual.json'):
    d=json.load(open(f)); jsonschema.validate(d,vs); walk(d); n+=1
for f in glob.glob(S+'/stage/pages/*/page.json'): jsonschema.validate(json.load(open(f)),ps)
print('valid visuals',n,'| unknown refs',sorted(set(map(str,bad))))
base=S+'/stage/pages'
for pg in sorted(os.listdir(base)):
    if pg=='pages.json': continue
    page=json.load(open(f'{base}/{pg}/page.json')); W,H=page['width'],page['height']; vis=[]
    for f in glob.glob(f'{base}/{pg}/visuals/*/visual.json'):
        d=json.load(open(f)); p=d['position']; vis.append((d['name'],p['x'],p['y'],p['width'],p['height'],d))
    issues=[]
    for nme,x,y,w,h,d in vis:
        if x<0 or y<0 or x+w>W or y+h>H: issues.append(f'out of canvas {nme}')
        cw=d['visual'].get('objects',{}).get('columnWidth')
        if cw:
            tot=sum(float(c['properties']['value']['expr']['Literal']['Value'].rstrip('D')) for c in cw)
            if tot>w-40: issues.append(f'table {nme} columns {tot:.0f} > frame {w}')
    for i in range(len(vis)):
        for j in range(i+1,len(vis)):
            a,b=vis[i],vis[j]
            if min(a[1]+a[3],b[1]+b[3])-max(a[1],b[1])>0 and min(a[2]+a[4],b[2]+b[4])-max(a[2],b[2])>0: issues.append(f'overlap {a[0]} {b[0]}')
    print(' ',page['displayName'],len(vis),'visuals', issues or 'layout OK')
