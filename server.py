"""Optional local music metadata search. Only the music site's public records are requested."""
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlsplit,parse_qs,urlencode
from urllib.request import Request,urlopen
import datetime,json,re,mimetypes,webbrowser
from functools import lru_cache
ROOT=Path(__file__).parent
@lru_cache(maxsize=100)
def lookup(q):
    direct=re.search(r'album\?id=(\d+)',q)
    resource='v1/album/'+direct[1] if direct else 'search/get/web?'+urlencode(dict(s=q,type=10,offset=0,limit=24))
    req=Request('https://music.163.com/api/'+resource,headers={'User-Agent':'Mozilla/5.0','Referer':'https://music.163.com/'})
    with urlopen(req,timeout=9) as f:
        data=json.load(f)
    if data.get('code')!=200: raise ValueError('unavailable')
    rows=[data['album']] if direct else data.get('result',{}).get('albums',[])
    result=[]
    for a in rows:
        album=dict(title=a['name'],artist=a['artist']['name'],albumUrl='https://music.163.com/#/album?id='+str(a['id']),releaseDate='',tracks=[])
        if a.get('publishTime'):
            album['releaseDate']=str(datetime.datetime.fromtimestamp(a['publishTime']/1000,datetime.timezone(datetime.timedelta(hours=8))).date())
        if direct:
            album['tracks']=[dict(title=t['name'],id=str(t['id']),by=' / '.join(v['name'] for v in t['ar']),ms=t['dt']) for t in data['songs']]
        result.append(album)
    return result
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        u=urlsplit(self.path)
        if self.headers.get('Host') not in ('127.0.0.1:8769','localhost:8769'):return self.send_error(403)
        if u.path=='/lookup':
            q=parse_qs(u.query).get('q',[''])[0].strip()
            if not 0<len(q)<=350:return self.send_error(400)
            try: body=json.dumps(lookup(q),ensure_ascii=False).encode()
            except Exception:return self.send_error(502)
            mime='application/json'
        else:
            name=u.path[1:] or 'music.html'
            if name not in ['app.js','catalog.js','albums.js','styles.css','music.html']:return self.send_error(404)
            body=(ROOT/name).read_bytes()
            mime={'js':'text/javascript','html':'text/html','css':'text/css'}[name.split('.')[-1]]
        self.send_response(200)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)
if __name__=='__main__':
    with ThreadingHTTPServer(('127.0.0.1',8769),Handler) as srv:
        print('http://127.0.0.1:8769/',flush=True)
        srv.serve_forever()

