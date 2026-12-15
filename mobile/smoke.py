import subprocess as sp, time,re,xml.etree.ElementTree as ET
def adb(*args):
 return sp.check_output(['adb','shell',*args],text=True,timeout=15)
def wait(label):
 for i in range(22):
  try:
   adb('uiautomator','dump','/sdcard/view.xml')
   tree=ET.fromstring(adb('cat','/sdcard/view.xml'))
   for el in tree.iter():
    if label in el.get('text','') or label in el.get('content-desc',''):
     print('PASS',label,flush=True)
     x,y,r,b=map(int,re.findall(r'\d+',el.get('bounds')))
     return str((x+r)//2),str((y+b)//2)
  except (ET.ParseError,sp.SubprocessError):pass
  time.sleep(1)
 print(adb('logcat','-d','-b','crash')[-1800:])
 raise RuntimeError(label)
wait('Project desk')
adb('input','tap',*wait('Online'))
wait('Private access code')
adb('input','keyevent','4')
wait('Project desk')
