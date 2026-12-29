#!/usr/bin/env python3
"""Capture the actual X11 framebuffer for the private live viewer."""
import io,subprocess,sys
try:
 from PIL import ImageGrab
 out=io.BytesIO();ImageGrab.grab(xdisplay=':99').save(out,format='JPEG',quality=82)
 sys.stdout.buffer.write(out.getvalue())
except Exception:
 p=subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-f','x11grab','-video_size','1920x1080','-i',':99','-frames:v','1','-f','image2pipe','-c:v','mjpeg','pipe:1'],capture_output=True,check=True)
 sys.stdout.buffer.write(p.stdout)
