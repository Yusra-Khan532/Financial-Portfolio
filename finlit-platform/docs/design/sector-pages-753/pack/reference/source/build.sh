#!/bin/sh
cd "$(dirname "$0")"
python3 - <<'P'
import json
d=[open(f'data{i}.json').read().strip() for i in (1,2,3,4)]
for i,x in enumerate(d): json.loads(x)
js=''.join(f'const D{i+1}={x};\n' for i,x in enumerate(d))
d5=json.loads(open('data5a.json').read())+json.loads(open('data5b.json').read())
js+='const D5='+json.dumps(d5,ensure_ascii=False,separators=(',',':'))+';\n'
d6=json.loads(open('data6a.json').read())+json.loads(open('data6b.json').read())+json.loads(open('data6c.json').read())
js+='const D6='+json.dumps(d6,ensure_ascii=False,separators=(',',':'))+';\n'
js+='const D7='+open('data7.json').read().strip()+';\n'
js+=open('app1.js').read()+'\n'+open('app2.js').read()+'\n'+open('app3.js').read()+'\n'+open('app4.js').read()
open('all.js','w').write(js)
s=open('shell.html').read(); css=open('style.css').read()
s=s.replace('/*CSS*/',css).replace('/*JS*/',js.replace('</script','<\\/script'))
open('index.html','w').write(s); print(len(s))
P
