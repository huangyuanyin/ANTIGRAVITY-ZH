#!/usr/bin/python3 -I
from pathlib import Path
import tempfile, zipfile, os, subprocess as sp, sys, plistlib, time, runpy
base=Path(__file__).resolve().parent
label="local.antigravity.zhcn.autostart"
uid=f"gui/{os.getuid()}"
target=f"{uid}/{label}"
plist=Path.home()/'Library/LaunchAgents'/(label+'.plist')
log=Path.home()/'Library/Logs'/(label+'.log')
ctl='/bin/launchctl'
runtime=Path.home()/'Library/Application Support/Antigravity-ZH-Helper'
def active():
    return sp.run([ctl,'print',target],capture_output=True).returncode==0
def stop():
    if active():
        sp.run([ctl,'bootout',target],check=True)
        for _ in range(50):
            if not active(): break
            time.sleep(.1)
    if active(): raise ValueError('助手尚未停止。')
def setup(remove):
    if plist.is_symlink(): raise ValueError('自启配置路径是链接，操作已停止。')
    if plist.exists() and plistlib.loads(plist.read_bytes()).get('Label')!=label:
        raise ValueError('发现同名的其他配置，操作已停止。')
    if sp.run(['/usr/bin/pgrep','-x','Antigravity'],stdout=sp.DEVNULL).returncode!=1:
        raise ValueError('请先保存工作并按 ⌘Q 完全退出 Antigravity。')
    if runtime.is_symlink(): raise ValueError('安装路径异常。')
    if remove:
        stop()
        if plist.exists(): plist.unlink()
        for file in ['Watcher','Session.pyz']:
            (runtime/file).unlink(missing_ok=True)
        if runtime.is_dir() and not any(runtime.iterdir()): runtime.rmdir()
        log.unlink(missing_ok=True)
        print('已停止中文助手并移除登录自启。下次直接打开原版将使用默认语言。')
        return
    app=Path('/Applications/Antigravity.app')
    script = base / 'launcher.py'
    ns=runpy.run_path(str(script))
    if ns['original']()!=app: raise ValueError('请把 Antigravity.app 拖到「应用程序」。')
    ns['translations'](app/'Contents/Resources')
    spec=dict(Label=label,ProgramArguments=[str(runtime/'Watcher'),str(runtime/'Session.pyz')],RunAtLoad=True,
              LimitLoadToSessionType='Aqua',ProcessType='Interactive',StandardErrorPath=str(log))
    plist.parent.mkdir(exist_ok=True,parents=True)
    log.parent.mkdir(exist_ok=True,parents=True)
    if log.is_symlink(): raise ValueError('日志路径异常。')
    runtime.mkdir(exist_ok=True, parents=True, mode=0o700)
    # Build from source before stopping any working installation.
    with tempfile.TemporaryDirectory(dir=runtime) as work:
        program = Path(work) / 'Watcher'
        session = Path(work) / 'Session.pyz'
        sp.run(['/usr/bin/clang', '-fobjc-arc', '-framework', 'AppKit',
                base / 'Watcher.m', '-o', program], check=True)
        with zipfile.ZipFile(session, 'w') as archive:
            archive.write(script, '__main__.py')
        stop()
        program.replace(runtime / 'Watcher')
        session.replace(runtime / 'Session.pyz')
    log.write_text('')
    log.chmod(0o600)
    plist.write_bytes(plistlib.dumps(spec))
    plist.chmod(0o600)
    try:
        sp.run([ctl,'bootstrap',uid,plist],check=True)
        for _ in range(50):
            time.sleep(.2)
            if ' Ready' in log.read_text() and active():
                print('已启用简体中文和登录自启。直接从「应用程序」打开 Antigravity 即可。')
                return
        raise RuntimeError('未收到助手的启动确认，请检查系统设置中的登录项。')
    except Exception:
        stop()
        plist.unlink(missing_ok=True)
        raise
if __name__=='__main__':
    try: setup(sys.argv[1:] == ['remove'])
    except Exception as exc:
        print('操作未完成：',exc)
        if sys.stdin.isatty(): input('按回车键关闭…')
        sys.exit(1)
