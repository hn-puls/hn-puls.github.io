#!/usr/bin/env python3
"""index.html / tv.html 의 인라인 스크립트를 dukpy 로 실제 실행하는 시험 틀.

화면을 그리는 함수는 DOM 없이 문자열을 돌려준다. 그래서 document·window 를 최소한으로
흉내 내고, 스크립트를 그대로 읽어 함수를 부른 뒤 돌려받은 HTML·모델을 확인한다.

    import webtest as W
    w = W.Web('index.html')
    w.login('관리자')          # 로그인 기록(ds.auth.v1) 심기 — isAdmin/roleNow 가 본다
    w.val('pastAdmHtml()')      # 값을 JSON 으로 받는다
    w.html('pastAdmHtml()')     # HTML 문자열
"""
import json
import os
import re

import dukpy

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

STUB = r"""
var __LS = {};
var __ELS = {};
function __el(id) {
  if (!__ELS[id]) __ELS[id] = { id: id, innerHTML: '', textContent: '', value: '', hidden: false, style: {},
    classList: { add: function () {}, remove: function () {}, toggle: function () {}, contains: function () { return false; } },
    setAttribute: function () {}, getAttribute: function () { return null; }, removeAttribute: function () {},
    appendChild: function () {}, addEventListener: function () {}, focus: function () {}, blur: function () {},
    querySelector: function () { return null; }, querySelectorAll: function () { return []; },
    getBoundingClientRect: function () { return { top: 0, left: 0, width: 0, height: 0 }; },
    scrollIntoView: function () {}, closest: function () { return null; } };
  return __ELS[id];
}
var document = {
  readyState: 'loading', hidden: false, title: 'hn-puls',
  addEventListener: function () {}, removeEventListener: function () {},
  getElementById: function (id) { return __el(id); },
  querySelector: function () { return null; }, querySelectorAll: function () { return []; },
  createElement: function () { return __el('__new' + Math.floor(Math.random() * 1e6)); },
  body: __el('__body'), documentElement: __el('__html'), head: __el('__head'),
  cookie: '', activeElement: null
};
var navigator = { userAgent: 'Mozilla/5.0 (Linux; Android 13) Chrome/120', language: 'ko-KR', platform: 'Linux' };
var location = { href: 'https://hn-puls.github.io/', host: 'hn-puls.github.io', hash: '', search: '', pathname: '/',
  replace: function () {}, reload: function () {} };
var localStorage = {
  getItem: function (k) { return __LS[k] == null ? null : __LS[k]; },
  setItem: function (k, v) { __LS[k] = String(v); },
  removeItem: function (k) { delete __LS[k]; }, clear: function () { __LS = {}; }
};
var window = {
  localStorage: localStorage, location: location, navigator: navigator, document: document,
  addEventListener: function () {}, removeEventListener: function () {},
  matchMedia: function () { return { matches: false, addEventListener: function () {}, addListener: function () {} }; },
  scrollTo: function () {}, scrollY: 0, innerWidth: 390, innerHeight: 844, devicePixelRatio: 2,
  setTimeout: function () { return 0; }, setInterval: function () { return 0; },
  clearTimeout: function () {}, clearInterval: function () {}, getComputedStyle: function () { return {}; },
  requestAnimationFrame: function () { return 0; }, crypto: null, alert: function () {}, confirm: function () { return false; },
  __NOWMIN: null
};
var setTimeout = function () { return 0; };
var clearTimeout = function () {};
var setInterval = function () { return 0; };
var clearInterval = function () {};
var requestAnimationFrame = function () { return 0; };
var getComputedStyle = function () { return {}; };
function HTMLElement() {}
var Audio = function () {
  this.play = function () { return null; };
  this.pause = function () {};
  this.addEventListener = function () {};
  this.load = function () {};
};
var XMLHttpRequest = function () {
  this.open = function () {}; this.send = function () {}; this.setRequestHeader = function () {};
  this.abort = function () {}; this.addEventListener = function () {};
};
var alert = function () {};
var confirm = function () { return false; };
__el('pAdmin'); __el('pBus'); __el('pRes'); __el('pTel'); __el('pCal');
"""


def scripts_of(path):
    s = open(path, encoding='utf-8').read()
    return re.findall(r'<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>', s, re.S)


class Web:
    def __init__(self, name='index.html'):
        self.interp = dukpy.JSInterpreter()
        src = '\n'.join(scripts_of(os.path.join(ROOT, name)))
        self.interp.evaljs(STUB + '\n' + src + '\n; "loaded"')

    def raw(self, js):
        return self.interp.evaljs(js)

    def val(self, js):
        return json.loads(self.interp.evaljs('JSON.stringify((function(){ return (%s); })())' % js))

    def html(self, js):
        return self.interp.evaljs('String((function(){ return (%s); })())' % js)

    def set(self, js):
        self.interp.evaljs(js + '; "ok"')

    def login(self, nick='관리자', ro=False, ver=0):
        rec = {'v': 5, 'hash': 'h', 'nick': nick, 'auth': ('c' if nick == '관리자' else 'a') * 64, 'ver': ver, 'ro': ro}
        self.set('__LS["ds.auth.v1"] = %s' % json.dumps(json.dumps(rec, ensure_ascii=False), ensure_ascii=False))


OKS = [0]
FAILS = []


def check(label, cond, extra=''):
    if cond:
        OKS[0] += 1
    else:
        FAILS.append(label)
        print('FAIL  ' + label + (('  ' + str(extra)[:240]) if extra else ''))


def report():
    print('\n결과: %d 통과 / %d 실패' % (OKS[0], len(FAILS)))
    return 0 if not FAILS else 1
