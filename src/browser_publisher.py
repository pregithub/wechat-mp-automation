"""
公众号后台浏览器发表器

个人主体账号的 freepublish API 已被回收（48001），无法通过接口发表。
本模块用 bsk（BrowserSkill）驱动用户已登录的真实 Chrome，在公众号后台
「草稿箱 -> 发表」完成发布，作为 API 发表不可用时的兜底方案。

依赖：
  - 本机已安装 bsk CLI（~/.local/bin/bsk）
  - Chrome 已安装 BrowserSkill 扩展并登录 mp.weixin.qq.com

注意：发表最后一步可能触发「微信验证」扫码。无人值守时无法自动扫码，
此时会保存二维码截图（logs/qr_publish.png）并返回 status=need_scan，
文章保留在草稿箱，待下次重试或人工扫码后发表。
"""

import os
import re
import json
import time
import shutil
import logging
import subprocess

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class BrowserPublisher:
    """通过 bsk 驱动浏览器在公众号后台发表草稿"""

    def __init__(self, config: dict):
        self.config = config or {}
        cfg = self.config.get('browser_publish', {}) or {}
        self.cfg = cfg
        self.logger = logging.getLogger('BrowserPublisher')

        self.token = str(cfg.get('token', '') or '')
        self.draft_list_url = cfg.get(
            'draft_list_url',
            'https://mp.weixin.qq.com/cgi-bin/appmsg?begin=0&count=10'
            '&type=77&action=list_card&token={token}&lang=zh_CN',
        )
        self.publish_record_url = cfg.get(
            'publish_record_url',
            'https://mp.weixin.qq.com/cgi-bin/appmsgpublish?sub=list'
            '&begin=0&count=10&token={token}&lang=zh_CN',
        )
        self.qr_wait_seconds = int(cfg.get('qr_wait_seconds', 180))
        self.action_timeout = int(cfg.get('action_timeout', 45))
        self.settle_seconds = float(cfg.get('settle_seconds', 1.5))
        self.qr_image_path = os.path.join(BASE_DIR, 'logs', 'qr_publish.png')

        self.bsk_bin = cfg.get('bsk_bin') or self._find_bsk()

    # ------------------------------------------------------------------ 基础

    @staticmethod
    def _find_bsk():
        for p in ('/opt/homebrew/bin/bsk', os.path.expanduser('~/.local/bin/bsk')):
            if os.path.exists(p):
                return p
        found = shutil.which('bsk')
        return found or 'bsk'

    def _url(self, template: str) -> str:
        return template.format(token=self.token) if self.token else template

    def _bsk(self, args, timeout=None):
        """执行 bsk 命令并解析 JSON 输出"""
        env = dict(os.environ)
        env['PATH'] = os.path.expanduser('~/.local/bin') + ':' + env.get('PATH', '')
        cmd = [self.bsk_bin] + args
        try:
            proc = subprocess.run(
                cmd, capture_output=True, text=True, env=env,
                timeout=timeout or self.action_timeout,
            )
        except subprocess.TimeoutExpired:
            return {'_error': 'timeout', '_cmd': args}
        out = proc.stdout.strip()
        if not out:
            return {'_error': 'empty', '_cmd': args, '_stderr': proc.stderr.strip()}
        try:
            return json.loads(out)
        except Exception:
            return {'_error': 'not_json', '_cmd': args, '_raw': out,
                    '_stderr': proc.stderr.strip()}

    def _session_args(self, sid, tid):
        return ['--session', sid, '--tab-id', str(tid)] if tid else ['--session', sid]

    def _sync(self, sid, tid):
        """拿新鲜 context_id + observation_id（mutating 命令必需）"""
        sync = self._bsk(['sync', '--json'] + self._session_args(sid, tid),
                         timeout=self.action_timeout)
        ctx = sync.get('context_id') or sync.get('ctx')
        obs = sync.get('observation_id') or (sync.get('observation') or {}).get('observation_id')
        return ctx, obs, sync.get('vom', '') or sync.get('text', '')

    def _snapshot(self, sid, tid):
        """只读快照，返回 aria 文本"""
        snap = self._bsk(['snapshot', '--json'] + self._session_args(sid, tid),
                         timeout=self.action_timeout)
        return snap.get('text') or snap.get('vom') or ''

    def _evaluate(self, sid, tid, expr):
        """执行 JS（mutating，自动注入 context/observation）"""
        ctx, obs, _ = self._sync(sid, tid)
        args = ['evaluate', '--json'] + self._session_args(sid, tid)
        if ctx:
            args += ['--context', ctx]
        if obs:
            args += ['--observation', obs]
        args.append(expr)
        return self._bsk(args, timeout=self.action_timeout)

    def _click_ref(self, sid, tid, ref):
        ctx, obs, _ = self._sync(sid, tid)
        args = ['click', '--json'] + self._session_args(sid, tid)
        if ctx:
            args += ['--context', ctx]
        if obs:
            args += ['--observation', obs]
        args.append(ref)
        return self._bsk(args, timeout=self.action_timeout)

    def _screenshot(self, sid, tid, out_path):
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        res = self._bsk(['screenshot', '--json', '--out', out_path]
                        + self._session_args(sid, tid),
                        timeout=self.action_timeout)
        return res.get('path', out_path)

    # ------------------------------------------------------------------ 流程

    def _open(self):
        """启动 session + owned tab，返回 (sid, tid)"""
        sess = self._bsk(['session', 'start', '--no-focus', '--json'],
                         timeout=self.action_timeout)
        sid = sess.get('session_id')
        if not sid:
            raise RuntimeError('bsk session 启动失败（确认 BrowserSkill 扩展已连接）: %s' % sess)

        tab = self._bsk(['tab', 'create', '--session', sid,
                         '--url', self._url(self.draft_list_url), '--json'],
                        timeout=self.action_timeout)
        tid = tab.get('tab_id')
        if not tid:
            self._bsk(['close', '--session', sid, '--json'], timeout=15)
            raise RuntimeError('bsk 新建 tab 失败: %s' % tab)
        time.sleep(self.settle_seconds)
        return sid, tid

    @staticmethod
    def _logged_in(text: str) -> bool:
        # 登录后后台一定渲染出「草稿箱 / 发表记录」菜单；登录页则没有
        return '草稿箱' in text or '发表记录' in text

    @staticmethod
    def _find_button(text: str, label: str):
        m = re.search(r'@(e\d+)\s+button\s+"%s"' % re.escape(label), text)
        return '@' + m.group(1) if m else None

    def _click_send_card(self, sid, tid, title):
        """hover 目标卡片（按标题匹配，缺省取最新一篇）后真实点击「发表」"""
        want = json.dumps(title or '', ensure_ascii=False)
        mark = self._evaluate(sid, tid, """
(() => {
  const want = %s;
  const cards = Array.from(document.querySelectorAll('.weui-desktop-masonry-list__item'));
  if (!cards.length) return {ok:false, reason:'no_cards'};
  let card = cards[0];
  if (want) {
    const hit = cards.find(c => (c.innerText || '').includes(want));
    if (hit) card = hit;
  }
  cards.forEach(c => c.removeAttribute('data-bsk-card'));
  card.setAttribute('data-bsk-card', '1');
  card.scrollIntoView({block:'center'});
  card.dispatchEvent(new MouseEvent('mouseover', {bubbles:true}));
  card.dispatchEvent(new MouseEvent('mouseenter', {bubbles:true}));
  return {ok:true, title:(card.innerText||'').replace(/\\s+/g,' ').slice(0,120)};
})()
""" % want)
        val = self._eval_value(mark)
        if not isinstance(val, dict) or not val.get('ok'):
            return {'ok': False, 'reason': 'mark_card', 'detail': val}

        # 真实 hover 触发按钮显隐
        ctx, obs, _ = self._sync(sid, tid)
        args = ['hover', '--json'] + self._session_args(sid, tid)
        if ctx:
            args += ['--context', ctx]
        if obs:
            args += ['--observation', obs]
        args.append('.weui-desktop-masonry-list__item[data-bsk-card="1"]')
        self._bsk(args, timeout=self.action_timeout)
        time.sleep(0.5)

        mark2 = self._evaluate(sid, tid, """
(() => {
  const card = document.querySelector('.weui-desktop-masonry-list__item[data-bsk-card="1"]');
  if (!card) return {ok:false, reason:'card_lost'};
  const btn = card.querySelector('.weui-desktop-link_send-multi');
  if (!btn) return {ok:false, reason:'no_send_btn'};
  document.querySelectorAll('[data-bsk-send]').forEach(e => e.removeAttribute('data-bsk-send'));
  btn.setAttribute('data-bsk-send', '1');
  const r = btn.getBoundingClientRect();
  return {ok:true, w:r.width, h:r.height, text:(btn.innerText||'').trim()};
})()
""")
        val2 = self._eval_value(mark2)
        if not isinstance(val2, dict) or not val2.get('ok'):
            return {'ok': False, 'reason': 'mark_send', 'detail': val2}

        ctx, obs, _ = self._sync(sid, tid)
        args = ['click', '--json'] + self._session_args(sid, tid)
        if ctx:
            args += ['--context', ctx]
        if obs:
            args += ['--observation', obs]
        args.append('[data-bsk-send="1"]')
        clicked = self._bsk(args, timeout=self.action_timeout)
        return {'ok': True, 'card': val.get('title', ''), 'click': clicked}

    @staticmethod
    def _eval_value(res):
        if isinstance(res, dict):
            if 'value' in res:
                return res['value']
            if 'result' in res:
                return res['result']
            if '_raw' in res:
                try:
                    return json.loads(res['_raw'])
                except Exception:
                    return res
        return res

    def _wait_qr(self, sid, tid, wait_seconds):
        """二维码出现后轮询，直到验证消失或超时。返回是否已消失"""
        deadline = time.time() + max(0, wait_seconds)
        while time.time() < deadline:
            time.sleep(4)
            text = self._snapshot(sid, tid)
            if '微信验证' not in text and '微信二维码' not in text:
                return True
        return False

    def _verify_published(self, sid, tid, title):
        """跳转发表记录页，核对标题是否已发表（轮询最长 ~12s 防落库延迟）"""
        self._evaluate(sid, tid, 'location.href=%s' % json.dumps(
            self._url(self.publish_record_url)))
        time.sleep(self.settle_seconds + 1.5)
        text = ''
        for _ in range(4):
            text = self._snapshot(sid, tid)
            if title and title in text:
                return True, text
            time.sleep(2)
        return False, text

    def publish_draft(self, title=None):
        """
        发表草稿箱中匹配 title 的草稿（缺省取最新一篇）。
        返回 dict：status ∈ {published, need_scan, not_logged_in, error, unknown}
        """
        result = {'status': 'error', 'title': title or ''}
        sid = None
        try:
            sid, tid = self._open()
            text = self._snapshot(sid, tid)
            if not self._logged_in(text):
                result.update(status='not_logged_in',
                              message='公众号后台未登录，请在 Chrome 登录 mp.weixin.qq.com')
                return result

            click = self._click_send_card(sid, tid, title)
            if not click.get('ok'):
                result.update(status='error', stage='click_send', detail=click)
                return result

            time.sleep(self.settle_seconds)
            text = self._snapshot(sid, tid)

            # 二次确认：已开启群发通知 -> 继续发表
            for _ in range(3):
                ref = self._find_button(text, '继续发表')
                if not ref:
                    break
                self._click_ref(sid, tid, ref)
                time.sleep(self.settle_seconds)
                text = self._snapshot(sid, tid)

            # 微信扫码验证
            if '微信验证' in text or '微信二维码' in text:
                self.logger.warning('⚠️ 发表触发微信扫码验证，保存二维码截图')
                self._screenshot(sid, tid, self.qr_image_path)
                if self._wait_qr(sid, tid, self.qr_wait_seconds):
                    self.logger.info('✅ 扫码验证通过，等待发表落库')
                    time.sleep(2)
                else:
                    result.update(status='need_scan', qr_image=self.qr_image_path,
                                  message='发表需微信扫码验证，文章保留草稿箱')
                    self.logger.warning('⏳ 等待扫码超时（%ss），返回 need_scan' % self.qr_wait_seconds)
                    return result

            published, record_text = self._verify_published(sid, tid, title)
            result.update(status='published' if published else 'unknown',
                          record=record_text[:500])
            if published:
                self.logger.info('✅ 已发表：%s', title)
            else:
                self.logger.warning('⚠️ 未在发表记录中确认到标题：%s', title)
            return result

        except Exception as e:
            self.logger.error('❌ 浏览器发表异常: %s', e)
            result.update(status='error', message=str(e))
            return result
        finally:
            if sid:
                self._bsk(['close', '--session', sid, '--json'], timeout=15)


def main():
    import argparse
    import sys
    import yaml

    sys.path.insert(0, os.path.dirname(__file__))
    ap = argparse.ArgumentParser(description='公众号后台浏览器发表（bsk）')
    ap.add_argument('--title', help='要发表的草稿标题（缺省取最新一篇）')
    ap.add_argument('--config', default=os.path.join(BASE_DIR, 'config', 'config.yaml'))
    args = ap.parse_args()

    with open(args.config, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)

    logging.basicConfig(level=logging.INFO,
                        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    result = BrowserPublisher(config).publish_draft(title=args.title)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
