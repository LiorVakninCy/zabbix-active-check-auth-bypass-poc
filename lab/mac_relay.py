"""A fixed lab-only TCP relay, restricted to the explicitly supplied Mac IP."""
import os,ipaddress,base64,datetime,json,pathlib,re,socketserver,struct,subprocess,threading

MAC_IP=os.environ.get('ATTACK_IP','')
PORT=19051
def start_relay(bind,work,root,cid):
 if not MAC_IP:raise ValueError('Set ATTACK_IP to the authorized Mac Tailscale IPv4 before serving.')
 attack=ipaddress.ip_address(MAC_IP)
 if attack.version!=4 or not (attack.is_loopback or attack in ipaddress.ip_network('100.64.0.0/10')):raise ValueError('ATTACK_IP must be a loopback or Tailscale IPv4.')
 lock=threading.Lock()
 class Relay(socketserver.BaseRequestHandler):
  def handle(self):
   if self.client_address[0]!=MAC_IP:return
   self.request.settimeout(12)
   try:
    with lock:
     state=json.loads((work/'status.json').read_text())
     if not state.get('running') or state.get('client_mode')!='mac':return
     name=state['run_id']
     if not re.fullmatch(r'live-\d{8}T\d{6}Z-[a-f0-9]{6}',name):return
     folder=root/'runs'/name;gate=folder/'await-client.json'
     if not gate.exists():return
     phase=json.loads(gate.read_text());dest=folder/(phase['label']+'-remote.json')
     if dest.exists():return
     def exact(n):
      b=b''
      while len(b)<n:
       chunk=self.request.recv(n-len(b))
       if not chunk:raise EOFError('Short request')
       b+=chunk
      return b
     header=exact(13)
     if header[:5]!=b'ZBXD\x01':return
     size=struct.unpack('<Q',header[5:])[0]
     if size>16384:return
     body=exact(size);request=json.loads(body)
     if request.get('request')!='active checks' or request.get('host')!='live-victim' or request.get('host_metadata')!=phase['metadata']:return
     wire=header+body
     p=subprocess.run(['docker','exec','-i',cid,'python3','/lab/tcp_relay.py'],input=wire,capture_output=True,timeout=15)
     if p.returncode!=0 or not p.stdout.startswith(b'ZBXD\x01'):return
     response=json.loads(p.stdout[13:])
     record={'utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'actor_ip':self.client_address[0],'actor_port':self.client_address[1],'transport':'Mac TCP over Tailscale, through a fixed loopback relay','credentials_supplied':False,'request':request,'response':response,'request_bytes_b64':base64.b64encode(wire).decode(),'response_bytes_b64':base64.b64encode(p.stdout).decode()}
     temp=dest.with_suffix('.tmp');temp.write_text(json.dumps(record)+'\n');temp.replace(dest)
     self.request.sendall(p.stdout)
   except (OSError,ValueError,EOFError,subprocess.TimeoutExpired):return
 class Server(socketserver.ThreadingTCPServer):
  allow_reuse_address=True
  daemon_threads=True
 server=Server((bind,PORT),Relay)
 threading.Thread(target=server.serve_forever,daemon=True).start()
 return server
