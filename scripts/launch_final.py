"""Start the unified local product, without changing another running process."""
import argparse,json,os,site,socket,sys,threading,time,urllib.request,webbrowser
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
# Append dependencies after stdlib: never let an obsolete user typing.py shadow it.
user_site=site.getusersitepackages()
if user_site not in sys.path:sys.path.append(user_site)
os.environ.update(OMP_NUM_THREADS='2',MKL_NUM_THREADS='2',OTEL_SDK_DISABLED='true',DO_NOT_TRACK='1',
                  POWERSHELL_TELEMETRY_OPTOUT='1',DOTNET_CLI_TELEMETRY_OPTOUT='1')
os.environ.setdefault('DECLIC_OMR_ROOT',str(ROOT/'runtime/producers/omr-original'))
def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--port',type=int,default=8000)
    parser.add_argument('--check',action='store_true');parser.add_argument('--open',action='store_true');args=parser.parse_args()
    if not 1<=args.port<=65515:parser.error('Port must be between1 and65515')
    port=None
    for candidate in range(args.port,args.port+21):
        with socket.socket() as s:
            try:s.bind(('127.0.0.1',candidate));port=candidate;break
            except OSError:pass
    if port is None:raise RuntimeError('No free local port; no process stopped')
    import torch,uvicorn
    torch.set_num_threads(2)
    server=uvicorn.Server(uvicorn.Config('axis7.server:app',host='127.0.0.1',port=port,log_level='warning'))
    url=f'http://127.0.0.1:{port}';result={'status':'starting','url':url,'product_reference':'913cde8'}
    def ready():
        deadline=time.monotonic()+90
        while time.monotonic()<deadline:
            if server.started:
                try:
                    with urllib.request.urlopen(url+'/api/science/overview',timeout=30) as r:science=json.load(r)
                    with urllib.request.urlopen(url+'/api/readiness',timeout=30) as r:readiness=json.load(r)
                    with urllib.request.urlopen(url+'/api/learn/learners',timeout=10) as r:learners=json.load(r)
                    result.update(status='ready',coordination=science['coordination']['status'],historical_o08_ready=readiness['ready'],profiles=len(learners['learners']))
                    print(json.dumps(result,ensure_ascii=False),flush=True)
                    if args.open and not args.check:webbrowser.open(url+'/web/aujourdhui.html')
                    if args.check:server.should_exit=True
                    return
                except Exception as exc:result['last_error']=str(exc)
            time.sleep(.2)
        result['status']='failed';print(json.dumps(result),flush=True);server.should_exit=True
    watcher=threading.Thread(target=ready,daemon=True);watcher.start()
    try:server.run()
    finally:watcher.join(timeout=2)
    return 0 if result['status']=='ready' else 1
if __name__=='__main__':raise SystemExit(main())
