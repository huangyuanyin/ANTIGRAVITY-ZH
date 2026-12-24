#!/usr/bin/python3 -I
"""Launch Google's unchanged macOS app with its bundled Simplified Chinese UI."""
import base64
import collections
import select
import time
from urllib.parse import urlsplit
import io
import json
import mmap
import os
from pathlib import Path
import re
import struct
import subprocess as sp
import sys
import tempfile
import zipfile

REQ = 'anchor apple generic and identifier "com.google.antigravity" and certificate leaf[subject.OU] = "EQHXZ8M8AV"'
CODESIGN = "/usr/bin/codesign"

def check(ok, msg):
    if not ok:
        raise ValueError(msg)

def run(*cmd):
    result = sp.run(cmd, stdout=sp.PIPE, stderr=sp.PIPE, text=True)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip() or str(cmd[0]))
    return result.stdout

def original():
    for parent in (Path("/Applications"), Path.home() / "Applications",
                   Path("/Volumes/Antigravity"), *sorted(Path("/Volumes").glob("Antigravity *"))):
        app = parent / "Antigravity.app"
        if (app / "Contents/Resources/bin/language_server").is_file():
            run(CODESIGN, "--verify", "--strict", "-R=" + REQ, app)
            return app
    return None

def official_zip(server):
    # Find the central directory that actually indexes the Chinese catalog.
    with server.open("rb") as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as data:
        anchor = 0
        while anchor >= 0:
            anchor = data.find(b"i18n/zh-CN.json", anchor + 1)
            if anchor < 0:
                break
            if data[anchor-46:anchor-42] != b"PK\x01\x02":
                continue
            end = data.find(b"PK\x05\x06", anchor)
            if end < 0:
                continue
            size, offset, comment = struct.unpack_from("<IIH", data, end + 12)
            start = end - size - offset
            if 0 < start < anchor and data[start:start+4] == b"PK\x03\x04":
                return io.BytesIO(data[start:end+22+comment])
    raise ValueError("没有找到内嵌的简体中文资源包，请检查客户端版本。")

# 2.41 passes the gate inline. 2.43 shares its promise with a later
# listener. Only change the two boot options, never the shared promise.
_IDENTIFIER = rb'[a-zA-Z_$][\w$]*'
_LOCALE = re.compile(
    rb'\bappConfigLocale\s*:\s*(window\s*\.\s*__APP_CONFIG__\s*\??\.\s*locale'
    rb'(?:\s*(?:\|\||\?\?)\s*(?:void\s+0|undefined))?)\s*(?=[,}])')
_ENABLED = re.compile(
    rb'(?:^|,)\s*enabled\s*:\s*(?P<value>(?P<name>' + _IDENTIFIER + rb')'
    rb'(?P<inline>\s*\(\s*[\w$]+\s*,\s*\(\s*\)\s*=>\s*[\w$]+\.then\('
    rb'[\w$]+\s*=>\s*[\w$]+\.storageService\)\s*\))?)\s*(?=[,}]|$)')


def verify_language_gate(js, start, gate):
    name = gate['name']
    if not gate['inline']:
        # Resolve only a nearby, unambiguous assignment. The same short
        # variable names are reused in unrelated scopes throughout main.js.
        prefix = js[max(0, start - 512):start]
        assignments = re.findall(rb'(?<![\w$.])' + re.escape(name) +
                                 rb'\s*=\s*(' + _IDENTIFIER + rb')\s*\(', prefix)
        check(len(assignments) == 1, "无法确认语言开关的来源。")
        name = assignments[0]
    definition = re.compile(rb'\basync\s+function\s+' + re.escape(name) + rb'\s*\(')
    matches = list(definition.finditer(js))
    check(len(matches) == 1, "无法唯一识别语言开关函数。")
    body = js[matches[0].end():matches[0].end() + 1024]
    # Stop at the end of this function. Do not accept a flag found in
    # subsequent code. Unknown syntax before the marker fails closed.
    depth = 0
    for token in re.finditer(rb"""[{}]|["']enable-i18n["']|\bfunction\b""", body):
        if token[0] == b'{':
            depth += 1
        elif token[0] == b'}':
            depth -= 1
            if depth <= 0:
                break
        elif token[0] == b'function':
            break
        elif depth:
            return
    raise ValueError("语言开关结构有变。")


def translate_script(js):
    candidates = []
    for locale in _LOCALE.finditer(js):
        # Only a flat options object passed to a function, not the separate
        # locale lookup in Settings or the navigator defaults.
        start = js.rfind(b'{', max(0, locale.start() - 1024), locale.start())
        end = js.find(b'}', locale.end(), locale.end() + 1024)
        if start < 0 or end < 0 or not js[max(0, start - 16):start].rstrip().endswith(b'('):
            continue
        options = js[start + 1:end]
        if b'{' in options or b'}' in options or b'storageService' not in options:
            continue
        if not re.search(rb'(?:^|,)\s*enabled\s*:', options):
            continue
        candidates.append((start, options, locale))

    check(len(candidates) == 1, "无法唯一识别界面语言开关。")
    start, options, locale = candidates[0]
    check(options.count(b'appConfigLocale') == 1 and
          len(re.findall(rb'(?:^|,)\s*enabled\s*:', options)) == 1, "语言配置含有重复字段。")
    gate = _ENABLED.search(options)
    check(gate, "未能识别语言开关参数。")
    verify_language_gate(js, start, gate)

    # Apply right-to-left so field order and unrelated new options don't matter.
    begin, end = gate.span('value')
    edits = [(start + 1 + begin, start + 1 + end, b'true'), (*locale.span(1), b'"zh-CN"')]
    for left, right, value in sorted(edits, reverse=True):
        js = js[:left] + value + js[right:]
    return js


def translations(resources):
    with zipfile.ZipFile(official_zip(resources / "bin/language_server")) as source:
        zh = json.loads(source.read("i18n/zh-CN.json"))
        en = json.loads(source.read("i18n/en.json"))
        check(zh and zh.keys() == en.keys(), "中英文语言包的键不匹配。")
        js = source.read("main.js")
        return js, translate_script(js)

class Session:
    def __init__(self, app, home=None, prepared=None):
        self.test = home is not None
        self.original_js, self.translated = prepared or translations(app/'Contents/Resources')
        command = [app/'Contents/MacOS/Antigravity', '--remote-debugging-pipe']
        env = os.environ.copy()
        if home:
            command.append('--user-data-dir='+str(home/'profile'))
            env = dict(HOME=str(home), CFFIXED_USER_HOME=str(home), TMPDIR=str(home),
                       PATH='/usr/bin:/bin', LANG='en_US.UTF-8')
        # Chromium uses inherited descriptors 3 and 4. No TCP listener.
        reader, self.writer = os.pipe()
        self.reader, writer = os.pipe()
        def setup():
            os.dup2(reader, 3, inheritable=True)
            os.dup2(writer, 4, inheritable=True)
        self.child = sp.Popen(command, env=env, cwd=home or Path.home(),
                              pass_fds=tuple(set((3,4,reader,writer))), preexec_fn=setup,
                              stdin=sp.DEVNULL, stdout=sp.DEVNULL, stderr=sp.DEVNULL,
                              start_new_session=True)
        os.close(reader)
        os.close(writer)
        self.next_id = 0
        self.pending = {}
        self.buffer = bytearray()
        self.events = collections.deque()
        self.applied = set()
        self.confirmed = False
        self.send('Target.setAutoAttach', dict(autoAttach=True,waitForDebuggerOnStart=True,
                    flatten=True,filter=[{'type':'page'},{'type':'webview'}]))

    def send(self, method, params=None, session=None, context=None):
        self.next_id += 1
        msg = dict(id=self.next_id, method=method, params=params or {})
        if session:
            msg['sessionId'] = session
        self.pending[self.next_id] = (method,session,context)
        raw = memoryview(json.dumps(msg,separators=(',',':')).encode()+b'\0')
        while raw:
            raw = raw[os.write(self.writer,raw):]

    def read(self, timeout):
        if not self.events:
            if not select.select([self.reader],[],[],timeout)[0]:
                return None
            raw=os.read(self.reader,262144)
            if not raw:
                raise EOFError
            parts=raw.split(b'\0')
            self.buffer.extend(parts[0])
            if len(parts)==1:
                return None
            self.events.append(json.loads(self.buffer))
            self.buffer=bytearray(parts[-1])
            self.events.extend(json.loads(item) for item in parts[1:-1] if item)
        return self.events.popleft()

    def resume(self, sid, rid):
        self.send('Fetch.continueRequest',dict(requestId=rid),sid)

    def event(self, msg):
        method=msg.get('method')
        p=msg.get('params',{})
        sid=msg.get('sessionId')
        if method=='Target.attachedToTarget':
            sid=p['sessionId']

            self.send('Fetch.enable',dict(patterns=[dict(urlPattern='http://127.0.0.1:*/main.js*',
                        resourceType='Script',requestStage='Response')]),sid)
            self.send('Runtime.runIfWaitingForDebugger',session=sid)
        elif method=='Target.detachedFromTarget':
            self.applied.discard(p['sessionId'])
        elif method=='Fetch.requestPaused':
            url=urlsplit(p['request']['url'])
            rid=p['requestId']

            if (url.hostname=='127.0.0.1' and url.path=='/main.js' and
                p.get('responseStatusCode')==200 and p['request']['method']=='GET'):
                self.send('Fetch.getResponseBody',dict(requestId=rid),sid,(rid,p['responseHeaders']))
            else:
                self.resume(sid,rid)
        elif 'id' in msg:
            name,sid,ctx=self.pending.pop(msg['id'],(None,None,None))
            result=msg.get('result',{})
            if 'error' in msg and name=='Target.setAutoAttach':
                raise ValueError('当前版本不支持此启动方式，请直接打开原版。')
            if name=='Fetch.getResponseBody':
                rid,headers=ctx
                body=result.get('body','')
                raw=base64.b64decode(body) if result.get('base64Encoded') else body.encode()
                # Exact match to the signed, installed version. Never patch third-party resources.
                if raw != self.original_js:
                    self.resume(sid,rid)
                    if self.test: print('mismatch',len(raw),len(self.original_js))
                    return
                keep=[h for h in headers if h['name'].lower() not in
                      ('content-encoding','content-length','transfer-encoding','etag','cache-control','last-modified')]
                keep.append(dict(name='Cache-Control',value='no-store'))
                self.send('Fetch.fulfillRequest',dict(requestId=rid,responseCode=200,
                          responseHeaders=keep,body=base64.b64encode(self.translated).decode()),sid,rid)
            elif name=='Fetch.fulfillRequest':
                if 'error' in msg:
                    self.resume(sid,ctx)
                else:
                    self.applied.add(sid)
                    if not self.confirmed and not self.test:
                        report("OK 已为 Google 原版加载简体中文，可以关闭终端窗口。")
                        self.confirmed = True
            elif name=='Runtime.evaluate' and self.test:
                state=result.get('result',{}).get('value',{})
                if state.get('lang')=='zh-CN' and state.get('translated'):
                    self.confirmed = True
                    print('TEST',state,flush=True)
                    return True

    def serve(self):
        start=time.monotonic()
        tick=start+1
        while self.child.poll() is None:
            now=time.monotonic()
            if now>=tick:
                tick=now+1
                if self.test:
                    if now-start>26:
                        raise TimeoutError('没有确认中文界面')
                    for sid in list(self.applied):
                        self.send('Runtime.evaluate',dict(expression="""({
                            lang:document.documentElement.lang,
                            translated:/[\u4e00-\u9fff]/.test(document.body.innerText),
                            settings:window.chrome?.i18n?.getMessage?.("2096247590136943930")
                        })""",returnByValue=True),sid)
            try:
                msg=self.read(0.5)
            except (EOFError,BrokenPipeError):
                break
            if msg and self.event(msg):
                return

        if not self.confirmed:
            raise ValueError("原版未加载中文。请确认已用 ⌘Q 退出所有 Antigravity 窗口，再重试。")

    def close(self):
        if self.test and self.child.poll() is None:
            try:
                self.send('Browser.close')
                self.child.wait(timeout=5)
            except (BrokenPipeError,sp.TimeoutExpired):
                if self.child.poll() is None:
                    self.child.terminate()
                    self.child.wait(timeout=6)
        os.close(self.reader)
        os.close(self.writer)

def report(message):
    try:
        os.write(1,(message+'\n').encode())
    except BrokenPipeError:
        pass

def helper(testing):
    app=original()
    check(app,'请先把原版 Antigravity.app 拖到「应用程序」，或打开 Antigravity.dmg。')
    if testing:
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent) as tmp:
            client=Session(app,Path(tmp))
            try:
                client.serve()
            finally:
                client.close()
        return
    active=sp.run(['/usr/bin/pgrep','-x','Antigravity'],stdout=sp.DEVNULL)
    check(active.returncode==1,'请保存工作，用 ⌘Q 完全退出 Antigravity 后再双击本脚本。')
    client=Session(app)
    try:
        client.serve()
    finally:
        client.close()

def watched(test_path):
    app=original()
    check(app==Path('/Applications/Antigravity.app'),'需要正式安装原版。')
    prepared=translations(app/'Contents/Resources')
    home=Path(test_path) if test_path else None
    if home:
        check(home.is_dir() and (home/'.simulation').is_file(), 'Invalid test profile')
    report("READY")
    if not select.select([0],[],[],12)[0] or sys.stdin.readline().strip()!='GO':
        return
    if sp.run(['/usr/bin/pgrep','-x','Antigravity'],stdout=sp.DEVNULL).returncode!=1:
        return
    client=Session(app,home,prepared)
    try:
        client.serve()
    finally:
        client.close()

def launch():
    # Keep the private pipe alive independently of Terminal, only while the app runs.
    print('正在检查 Google 签名和原版内置中文资源…',flush=True)
    child=sp.Popen([sys.executable,'-I','-B',str(Path(__file__).resolve()),'--helper'],
                   stdin=sp.DEVNULL,stdout=sp.PIPE,stderr=sp.DEVNULL,start_new_session=True)
    with child.stdout as output:
        if not select.select([output],[],[],35)[0]:
            print('暂未确认中文加载。如果原版正在等待登录，请完成登录后查看界面。')
            return
        line=output.readline().decode().strip()
        check(line.startswith('OK '),line or '启动失败，请检查原版安装位置。')
        print(line[3:])

if __name__=='__main__':
    try:
        if len(sys.argv)==3 and sys.argv[1]=='--watch-session':
            watched(sys.argv[2])
        elif sys.argv[1:]==['--helper']:
            helper(False)
        elif sys.argv[1:]==['--test']:
            helper(True)
        else:
            launch()
    except Exception as exc:
        report(str(exc))
        if not sys.argv[1:] and sys.stdin.isatty():
            input('按回车键关闭…')
        sys.exit(1)
