#!/bin/sh
# Joins the parts into one file, the same way the preview was built.
# Order matters: data, then app1-3, app5, app6, then app4 (which boots the page).
cd "$(dirname "$0")"
cat data1.js data2.js data3.js data4.js app1.js app2.js app3.js app5.js app6.js app4.js > all.js
python3 - <<'P'
s=open('shell.html').read(); css=open('styles.css').read(); js=open('all.js').read()
s=s.replace('/*CSS*/',css).replace('/*JS*/',js.replace('</script','<\\/script'))
open('index.html','w').write(s); print('index.html', len(s), 'bytes')
P
