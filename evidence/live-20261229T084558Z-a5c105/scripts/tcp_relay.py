#!/usr/bin/env python3
"""Forward one bounded lab request to the actual local Zabbix trapper."""
import socket,sys
wire=sys.stdin.buffer.read(16398)
assert len(wire)<=16397 and wire.startswith(b'ZBXD\x01')
with socket.create_connection(('127.0.0.1',10051),timeout=10) as s:
 s.sendall(wire);reply=b''
 while True:
  b=s.recv(65536)
  if not b:break
  reply+=b
  assert len(reply)<4*1024*1024
sys.stdout.buffer.write(reply)
