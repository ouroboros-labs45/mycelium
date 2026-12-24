import base64,random,sys,numpy as np,cv2
from playwright.sync_api import sync_playwright
b=lambda f:base64.b64encode(open('node_modules/'+f,'rb').read()).decode()
css=''
for sub,rng in(('latin-ext','U+20A0-20CF'),('latin','U+0000-00FF,U+2000-206F')):
    css+=f"@font-face{{font-family:Arch;src:url(data:font/woff2;base64,{b('@fontsource-variable/archivo/files/archivo-'+sub+'-standard-normal.woff2')}) format('woff2');font-weight:100 900;font-stretch:62% 125%;unicode-range:{rng}}}\n"
open('fonts.css','w').write(css)
random.seed(4);n=44
j=[random.random()*9 for _ in range(n+1)]
t1='0 0,100% 0,'+','.join(f'{100-100*i/n:.1f}% calc(100% - {j[i]:.1f}px)' for i in range(n+1))
t2=','.join(f'{100*i/n:.1f}% {9-j[n-i]:.1f}px' for i in range(n+1))+',100% 100%,0 100%'
# crumpled paper shading
rs=np.random.RandomState(3);S=420;hm=np.zeros((S,S),np.float32)
for s,a in((6,1.),(14,.5),(40,.12),(S,.035)):
    g=rs.rand(s,s).astype(np.float32);g=np.tile(g,(3,3));g=cv2.resize(g,(S*3,S*3),interpolation=cv2.INTER_CUBIC)[S:2*S,S:2*S];hm+=(np.abs(g-.5) if s<41 else g)*a
gx=np.roll(hm,1,1)-np.roll(hm,-1,1);gy=np.roll(hm,1,0)-np.roll(hm,-1,0)
im=np.clip(238+(gx+gy)*430,170,255).astype(np.uint8)
cv2.imwrite('paper.jpg',im,[1,80])
css2=open('p3.html').read().replace('/*FONTS*/',css).replace('/*TEAR*/',t1).replace('/*TEAR2*/',t2).replace('/*NOISE*/','data:image/jpeg;base64,'+base64.b64encode(open('paper.jpg','rb').read()).decode())
open('index.html','w').write(css2)
with sync_playwright() as p:
    br=p.chromium.launch(executable_path='/usr/bin/google-chrome')
    for n_,w,h in(('d',1440,900),('m',390,844)):
        pg=br.new_page(viewport={'width':w,'height':h});e=[];pg.on('pageerror',lambda x:e.append(str(x)))
        pg.goto('file:///home/claude/fp/index.html');pg.wait_for_timeout(600);pg.screenshot(path=n_+'_full.jpg',type='jpeg',quality=88,full_page=True)
        pg.click('#y');pg.wait_for_timeout(1400);pg.screenshot(path=n_+'_done.jpg',type='jpeg');print(n_,e,pg.evaluate('document.documentElement.scrollWidth-innerWidth'))
    br.close()
