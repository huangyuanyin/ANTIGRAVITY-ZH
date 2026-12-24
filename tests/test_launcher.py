"""Synthetic language boot examples. No client, credentials or network required."""
from pathlib import Path
import runpy
import unittest

translate = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'src' / 'launcher.py'))['translate_script']
GATE = b'async function flag$(provider){return provider.read("enable-i18n")}'
LOCALE = b'appConfigLocale:window.__APP_CONFIG__?.locale||void 0'
OPTIONS = b'enabled:ready,storageService:getStore(),' + LOCALE + b',autoSwitchMode:"post_tos"'
START = GATE + b'var ready=flag$(provider),ui=init({'
END = b'});listen({bootEnabledPromise:ready});'


class LauncherTest(unittest.TestCase):
    def test_inline(self):
        js = GATE + b'init({enabled:flag$(x,()=>p.then(s=>s.storageService)),' + LOCALE + b'})'
        self.assertEqual(translate(js), GATE + b'init({enabled:true,appConfigLocale:"zh-CN"})')

    def test_shared_promise(self):
        prefix = b'lookup({' + LOCALE + b'},locales);' + START
        expected = b'enabled:true,storageService:getStore(),appConfigLocale:"zh-CN",autoSwitchMode:"post_tos"'
        self.assertEqual(translate(prefix + OPTIONS + END), prefix + expected + END)

    def test_reordered_and_renamed(self):
        prefix = GATE + b'let $z = flag$(provider, opts); start( { '
        fields = b'appConfigLocale: window.__APP_CONFIG__?.locale ?? undefined,\nextra:1,storageService: s, enabled : $z'
        expected = b'appConfigLocale: "zh-CN",\nextra:1,storageService: s, enabled : true'
        self.assertEqual(translate(prefix + fields + b' })'), prefix + expected + b' })')

    def test_reject_unknown_or_ambiguous(self):
        js = START + OPTIONS + END
        for sample in (
            js + b'init({' + OPTIONS + b'})',
            js.replace(b'enable-i18n', b'unrelated'),
            js.replace(b'flag$(provider),', b'other(provider),'),
            js.replace(b'enabled:ready', b'enabled:ready,enabled:false'),
            js.replace(b'enabled:ready', b'enabled:unknown()'),
            js.replace(b'window.', b'unknown.'),
            js.replace(b'storageService', b'otherField'),
            js.replace(b'var ready=', b'var ready=other(),ready='),
            js.replace(b'var ready=', b'var missing='),
            js.replace(LOCALE, LOCALE + b',' + LOCALE),
            js.replace(GATE, b'async function flag$(x){return false} const unrelated="enable-i18n";'),
            GATE + js,
            b'lookup({' + LOCALE + b'})',
        ):
            with self.subTest(sample=sample), self.assertRaises(ValueError):
                translate(sample)


if __name__ == '__main__':
    unittest.main()
